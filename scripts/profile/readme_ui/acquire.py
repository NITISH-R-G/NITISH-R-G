"""Optional explicit asset preparation. SVG validation is offline. Downloads require explicit opt-in."""

from __future__ import annotations
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPSConnection
from io import BytesIO
from ipaddress import ip_address
import json
from pathlib import Path
import re
import socket
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

LIMIT = 12 * 1024 * 1024


def validate_url(url):
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.port not in (443, None)
        or parts.query
        or parts.fragment
        or "\\" in url
        or re.search(r"[\x00-\x20]", url)
        or not re.fullmatch("[a-zA-Z0-9.-]+", parts.hostname)
    ):
        raise ValueError(
            "Expected a public HTTPS URL without credentials, query or fragment"
        )
    return parts


class _Logos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if (
            tag == "img"
            and "logo"
            in " ".join(a.get(k) or "" for k in ["alt", "class", "src"]).lower()
        ):
            self.urls.append(a.get("src"))
        if tag == "link" and "icon" in (a.get("rel") or "").lower():
            self.urls.append(a.get("href"))


def logo_candidates(site, html):
    """Parse a supplied official homepage. Review returned candidates before importing."""
    validate_url(site)
    parser = _Logos()
    parser.feed(html)
    result = []
    for raw in parser.urls:
        if not raw:
            continue
        address = urljoin(site, raw)
        try:
            validate_url(address)
        except ValueError:
            continue
        if address not in result:
            result.append(address)
    return result


def _download(url):
    parts = validate_url(url)
    addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(
        not ip_address(a[4][0]).is_global or ip_address(a[4][0]).is_multicast
        for a in addresses
    ):
        raise ValueError("Refusing a non-public destination")
    # Pin the checked address while retaining the original TLS hostname and certificate check.
    connection = HTTPSConnection(parts.hostname, timeout=15)
    try:
        raw = socket.create_connection(addresses[0][4][:2], timeout=15)
        import ssl

        with raw:
            connection.sock = ssl.create_default_context().wrap_socket(
                raw, server_hostname=parts.hostname
            )
            connection.request("GET", parts.path or "/", headers={"Accept": "image/*"})
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError(f"HTTP {response.status}. Redirects are not followed")
            return response.read(LIMIT + 1)
    finally:
        connection.close()


def inspect_image(data):
    if not 0 < len(data) <= LIMIT:
        raise ValueError("Invalid asset size")
    if data.lstrip().startswith(b"<svg"):
        # Strict subset for path-based marks. No CSS, scripts, URL references or XML entities.
        if b"<!" in data or b"<?" in data:
            raise ValueError("Unsupported XML")
        doc = ET.fromstring(data)
        if doc.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError("Expected SVG")
        for elem in doc.iter():
            if elem.tag.split("}")[-1] not in (
                "svg",
                "title",
                "path",
                "g",
                "circle",
                "rect",
                "polygon",
                "desc",
            ):
                raise ValueError("Unsupported SVG element")
            for k, v in elem.attrib.items():
                if k not in (
                    "fill",
                    "role",
                    "viewBox",
                    "width",
                    "height",
                    "d",
                    "transform",
                    "stroke",
                    "x",
                    "y",
                    "rx",
                    "ry",
                    "cx",
                    "cy",
                    "r",
                    "points",
                    "fill-rule",
                    "opacity",
                ) or (
                    k in ("stroke", "fill")
                    and not re.fullmatch("#[a-fA-F0-9]{3,8}|[A-Za-z]+", v)
                ):
                    raise ValueError("Unsupported SVG attribute")
        return dict(format="svg", frames=1, alpha=None, viewBox=doc.get("viewBox"))
    from PIL import Image

    with Image.open(BytesIO(data), formats=["JPEG", "WEBP", "PNG", "GIF"]) as im:
        if im.width * im.height > 24000000:
            raise ValueError("Image exceeds pixel budget")
        frames = getattr(im, "n_frames", 1)
        if im.width * im.height * frames > 150000000:
            raise ValueError("Animation exceeds pixel budget")
        alpha = False
        for frame in range(frames):
            im.seek(frame)
            alpha |= im.convert("RGBA").getchannel("A").getextrema()[0] < 255
        return dict(
            format=im.format.lower(), size=list(im.size), frames=frames, alpha=alpha
        )


def optimize(data, *, encoder="cwebp"):
    """Optional lossless encoding with the WebP CLI. Never flatten an animation."""
    info = inspect_image(data)
    if info["frames"] != 1 or info["format"] != "png":
        return data
    with TemporaryDirectory() as directory:
        path = Path(directory) / "image.png"
        path.write_bytes(data)
        output = path.with_suffix(".webp")
        subprocess.run(
            [encoder, "-quiet", "-lossless", "-exact", str(path), "-o", str(output)],
            check=True,
            timeout=60,
        )
        result = output.read_bytes()
        if len(result) >= len(data):
            return data
        from PIL import Image

        with Image.open(BytesIO(data)) as source, Image.open(
            BytesIO(result)
        ) as encoded:
            if (
                source.size != encoded.size
                or source.convert("RGBA").tobytes() != encoded.convert("RGBA").tobytes()
            ):
                raise ValueError("Lossless verification failed")
        return result


class AssetStore:
    """Content-addressed cache with a reviewable JSON manifest. No network by default."""

    def __init__(self, root, *, online=False):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.online = online
        self.file = self.root / "manifest.json"
        self.records = (
            json.loads(self.file.read_text(encoding="utf8"))
            if self.file.exists()
            else {}
        )

    def add(
        self,
        key,
        *,
        source,
        credit,
        permissions,
        local=None,
        transform="Original bytes",
        refresh=False,
    ):
        if not re.fullmatch("[a-z0-9-]+", key) or not credit or not permissions:
            raise ValueError("Missing key or attribution")
        if not source.startswith("supplied:"):
            validate_url(source)
        if local is not None:
            if Path(local).stat().st_size > LIMIT:
                raise ValueError("File too large")
            data = Path(local).read_bytes()
        else:
            validate_url(source)
            if not refresh:
                for item in self.records.values():
                    if item["source"] == source and item["transform"] == transform:
                        data = self._cached(item)
                        if data is not None:
                            break
                else:
                    data = None
            else:
                data = None
            if data is None:
                if not self.online:
                    raise PermissionError("Offline cache miss")
                data = _download(source)
        info = inspect_image(data)
        digest = sha256(data).hexdigest()
        name = digest[:24] + "." + info["format"]
        dest = self.root / name
        if dest.is_symlink():
            raise ValueError("Invalid cache destination")
        if dest.exists() and dest.read_bytes() != data:
            raise ValueError("Cache conflict")
        if not dest.exists():
            dest.write_bytes(data)
        self.records[key] = dict(
            source=source,
            credit=credit,
            permissions=permissions,
            transform=transform,
            path=name,
            sha256=digest,
            bytes=len(data),
            **info,
        )
        self.file.write_text(
            json.dumps(self.records, ensure_ascii=False, sort_keys=True, indent=2)
            + "\n",
            encoding="utf8",
            newline="\n",
        )
        return dest

    def _cached(self, item):
        if not re.fullmatch("[0-9a-f]{24}\\.(png|jpeg|webp|gif|svg)", item["path"]):
            raise ValueError("Invalid cache path")
        path = self.root / item["path"]
        if not path.is_file() or path.is_symlink():
            return None
        data = path.read_bytes()
        if sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Cached asset changed")
        return data
