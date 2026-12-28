# Profile release candidate 1

Audited 28 December 2026. The profile ZIP overlays the root of the profile repository. The independent readme-ui source archive stays local. The profile uses a vendored runtime with its license and notices. Do not copy either archive, the audit folder or preview HTML into the repository.

## Release evidence

The [coverage matrix](AUTOMATION.md), [provider limits](HACKERRANK.md), [asset provenance](PROVENANCE.md) and [rendering notes](RENDERING.md) accompany this release.

* All six distinct actions in profile-assets resolved to the documented full commits through the official GitHub tag API. Their action metadata declares Node 24. The project's Node 22.24.0 and Python 3.12.16 distributions were matched to [Node](https://github.com/actions/node-versions/blob/main/versions-manifest.json) and [Python](https://github.com/actions/python-versions/blob/main/versions-manifest.json) manifests and checked against release digests. The five hash-locked Python wheels installed and passed pip check. All 70 npm lock entries matched registry metadata, including platform-specific optional packages. Linux installed the applicable subset with scripts disabled.
* A fresh Ubuntu Base 24.04.5 x64 userspace ran under WSL in an isolated filesystem with clean environment and unprivileged build user. Dependency installation had network access. Generation from validated snapshots had no network, host drives, login or local dependency caches. The first pass changed 278 files. The second changed zero. Typography passed. This exercises Linux rendering independently of Windows. GitHub's runner image, hosted token, artifact service and write permissions still require the preflight below.
* Actionlint passed. Nine profile refresh tests, three workflow tests and 283 default library tests passed. Three separate visual tests were deselected in that library run. A disposable Linux input mutation changed 14 output groups, including the STL, and left portrait bytes intact. The local preview exercised 138 images and 46 disclosures at 390 and 1100 pixels, dark and light, with 40 reduced-motion image choices. The preview embeds live-badge samples and provides a download in place of GitHub's native model viewer.
* The local GraphQL calendar reported 5,395, including a separately reported restricted aggregate of 219. Anonymous GitHub HTML reported 5,399 in the same 366 dates, with 26 differing cells. The cause is unconfirmed. Never merge the two series. These are dated audit observations, not future expected totals.

## Security and privacy

Only public repository data and aggregate activity are intended for display. The published calendar, model and history reveal activity dates and intensity, including contributions made visible by account settings. Approve this disclosure before merging. No personal token, mailbox, browser session or private repository names are required. The profile contains public identity, photographs and third-party marks. Retain attribution, use the supplied marks in context and do not redistribute them as library examples.

Review changes to scripts, workflow or dependencies as privileged code. Collection uses a read-only job. A separate write job applies a limited patch, checks the paths and refuses concurrent input changes. Provider cache and health artifacts must be safe for repository readers. Never add raw responses, mail or credentials. Restricted totals may become unavailable with a different viewer. The dated snapshot remains on failure. Check provider availability and last success in the artifact even when the workflow is green.

## Publication after approval

1. Verify SHA256SUMS.txt from the local release directory. Fetch the latest main into a clean checkout, record its SHA and create a release branch from that revision. The audited main was f25f98b46d87070d3dbe473568c3aa277339a782. Review intervening changes. Extract only the profile ZIP there. Review the staged diff and keep unrelated files and the seven inactive legacy workflows untouched.
2. On Ubuntu 24.04 x64 with the pinned runtimes, run the commands below. Confirm no generated drift. Check the branch diff for accidental credentials, any unapproved activity disclosure and unexpected paths. Confirm Actions permits the pinned actions, artifacts and contents writes to main. A ruleset requiring PRs can block automated writes.
3. After approval, push that release branch, review its README on GitHub and squash-merge the profile PR to main. Record the squash SHA. Schedule activation follows merge. Allow time before 05:17 UTC for the next step. No library release is involved.
4. Immediately run Actions → profile-assets → Run workflow on main with report_only checked. Open refresh-health-1 for the first attempt. Require a successful build, skipped update, fresh GitHub data, repository viewer and a plausible restricted_aggregate or a disclosed unavailable count. Check the snapshot date, provider warnings and validation results. If unexpected, disable the workflow before the next schedule and investigate permissions or visibility. Do not substitute a personal credential automatically.
5. Clear report_only on a second dispatch or wait for 05:17 UTC (10:47 IST) daily. Confirm either no diff or one generated-only commit. Verify the next scheduled run and its health report. Follow the inactivity recovery guidance in AUTOMATION.md.

```sh
python -m pip install --only-binary=:all: --require-hashes -r scripts/profile/linux.lock
python -m pip check
npm --prefix scripts/profile/shieldcn ci --ignore-scripts --no-fund --no-audit
python scripts/profile/refresh.py --offline --check
python tests/test_refresh.py
python tests/test_workflow.py
```

## GitHub acceptance and rollback

Check the repository README and public profile signed out on desktop and mobile, in both themes and with reduced motion. Inspect the portrait entrance, legibility, rank animation, certificate GIF, brand marks, disclosure nesting, anchors, evidence links, shieldcn badges through GitHub's proxy, heatmap, inline STL rotation and raw download. Compare displayed dates, totals, streaks and personal best with the corresponding snapshot. Allow for proxy caching. The leaderboard and certificate use different participant counts as documented in HACKERRANK.md.

If a check fails, disable profile-assets and cancel pending runs. On a new branch from main revert affected generated commits newest first. For complete rollback also revert the squash commit. Review the diff against the recorded baseline, preserving unrelated changes. Merge the restoration PR, check the public profile and leave automation disabled until corrected and retested. Never force-push or replace intervening work.
