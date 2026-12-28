"""Provider state is operational. Never feed diagnostics into published artwork."""

import re
from http.client import HTTPException

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
import json, os, random, time
from .refresh import save, Unavailable

FRESH = "fresh"
CACHED = "cached"
STALE = "stale_valid"
DOWN = "temporarily_unavailable"
INVALID = "invalid_response"
UNSUPPORTED = "permanently_unsupported"


class IntegrityError(RuntimeError):
    """Local trust or output validation failed. Abort promotion."""


def now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def write(path, value):
    save(
        path,
        (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode(),
    )


@contextmanager
def exclusive(file):
    """OS advisory lock, released even if the owning process crashes."""
    path = Path(file)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise IntegrityError("Another refresh owns the lock") from exc
        yield


class Monitor:
    def __init__(self, cache, *, clock=now, sleep=time.sleep, jitter=random.random):
        self.cache = Path(cache)
        self.clock, self.sleep, self.jitter = clock, sleep, jitter
        self.state = {}
        if self.cache.is_file():
            try:
                raw = json.loads(self.cache.read_bytes())
                for k, v in raw.items():
                    stamp = v.get("success")
                    if not all(
                        isinstance(x, str)
                        and re.fullmatch("20[0-9]{2}-(0[1-9]|1[0-2])", x)
                        for x in v.get("editions", [])
                    ):
                        raise ValueError
                    if stamp and datetime.fromisoformat(stamp).tzinfo is None:
                        raise ValueError
                    self.state[k] = dict(
                        editions=v.get("editions", []),
                        success=stamp,
                        failures=int(v["failures"]),
                        until=float(v["until"]),
                    )
            except (ValueError, TypeError, KeyError, AttributeError):
                self.state = {}
        self.report = dict(
            started=clock().isoformat(),
            providers={},
            regenerated=[],
            cached=[],
            validation="pending",
            status="running",
        )

    def call(
        self,
        name,
        fetch,
        *,
        fallback=None,
        offline=False,
        attempts=3,
        hours=0,
        threshold=2,
        cooldown=6,
        previous=None,
    ):
        if not 1 <= attempts <= 5 or threshold < 1 or cooldown < 0 or hours < 0:
            raise IntegrityError("Invalid policy")
        t = self.clock()
        s = self.state.setdefault(name, dict(success=previous, failures=0, until=0))
        last = s.get("success")
        age = (t - datetime.fromisoformat(last)).total_seconds() if last else None
        item = self.report["providers"][name] = dict(
            last_success=last, age_seconds=age, errors=[], attempts=0, recovered=False
        )

        def finish(status, value):
            item["availability"] = status
            item["data"] = (
                STALE if status in (DOWN, INVALID) and fallback is not None else status
            )
            if status == UNSUPPORTED and fallback is not None:
                item["data"] = CACHED
            item["failures"] = len(item["errors"])
            if status in (DOWN, INVALID):
                print(
                    f"::warning::{name} {status}. Keeping validated data where available."
                )
            return value

        if fetch is None:
            return finish(UNSUPPORTED, fallback)
        if offline or (
            fallback is not None and age is not None and 0 <= age < hours * 3600
        ):
            return finish(CACHED if fallback is not None else DOWN, fallback)
        if s["until"] > t.timestamp():
            item["circuit"] = "open"
            return finish(DOWN, fallback)
        wait = 0
        for i in range(attempts):
            item["attempts"] += 1
            wait = 2 ** (i + 1) + self.jitter()
            try:
                result = fetch()
                if result is None:
                    raise ValueError("empty")
            except HTTPError as exc:
                status = DOWN
                item["errors"].append(f"http_{exc.code}")
                if exc.code not in (408, 429, 500, 502, 503, 504):
                    break
                if exc.code == 429:
                    from email.utils import parsedate_to_datetime

                    raw = exc.headers.get("Retry-After", "60")
                    try:
                        delay = (
                            int(raw)
                            if raw.isdigit()
                            else parsedate_to_datetime(raw).timestamp() - t.timestamp()
                        )
                    except (TypeError, ValueError, OverflowError):
                        delay = 60
                    wait = max(wait, delay)
            except (
                TimeoutError,
                URLError,
                Unavailable,
                ConnectionError,
                HTTPException,
            ) as exc:
                status = DOWN
                item["errors"].append(type(exc).__name__)
            except (
                ValueError,
                KeyError,
                TypeError,
                IndexError,
                AttributeError,
                OverflowError,
            ):
                status = INVALID
                item["errors"].append("schema")
                break
            else:
                stamp = self.clock().isoformat()
                item.update(
                    last_success=stamp,
                    age_seconds=0,
                    recovered=bool(i or s["failures"]),
                )
                s.update(failures=0, success=stamp, until=0)
                return finish(FRESH, result)
            if i + 1 < attempts and wait <= 90:
                self.sleep(wait)
            else:
                break
        s["failures"] += 1
        if s["failures"] >= threshold or wait > 90:
            s["until"] = t.timestamp() + max(cooldown * 3600, wait)
            item["retry_after"] = s["until"]
        return finish(status, fallback)

    def persist(self, path):
        self.report["ended"] = self.clock().isoformat()
        write(self.cache, self.state)
        write(path, self.report)
