# Daily profile refresh

The [workflow](../.github/workflows/profile-assets.yml) schedules a refresh at **05:17 UTC daily (10:47 IST)**. Cron is `17 5 * * *`. GitHub may queue or skip scheduled runs during load. In a public repository it can disable scheduled workflows after 60 days without repository activity. The workflow file must be on the default branch. Run workflow in the Actions tab also works on that branch. No push event is subscribed. One concurrency group serializes scheduled and manual runs.

See the [HackerRank coverage and recovery matrix](HACKERRANK.md) for independent provider outcomes, health reports, Linux dependencies and retry logic.

## Operation

1. The build job checks out the triggering revision without persisting credentials. Its only repository permission is `contents: read`. GitHub CLI receives the built-in token only during collection. Local online runs use the existing CLI login. No personal token is required. GitHub GraphQL supplies the contribution calendar, monthly commit windows, public repositories, public search counts, users and languages. REST supplies public organization memberships.
2. `scripts/profile/refresh.py` builds in a temporary workspace. The collector validates page totals, consecutive dates, weekdays, language bytes and calendar sums. It rejects private repository rows and partial GraphQL errors. The CLI adapter has a 65-second request timeout and four attempts with exponential backoff. It honors retry and quota-reset headers, aborting rather than retrying early if a requested delay exceeds 180 seconds. No API bodies or authentication errors are echoed.
3. `assets/profile/data/build.json` records input and output hashes. A source change invalidates the build. Otherwise the model depends on daily counts, shieldcn depends on its displayed values and history, and the README depends on the activity, languages and HackerRank snapshots. Data-only builds reuse static editorial drawings. The renderer validates data bindings, privacy patterns, local images, SVG syntax and agreement between both STL representations. Only changed files are promoted after validation. A failed provider keeps its snapshot while independent providers continue. A failed render blocks promotion.
4. A scoped Git diff transfers only a changed patch, retained for one day. The separate update job has `contents: write`, runs no project scripts, checks allowed paths and pushes without force using the built-in token. No change skips this job. Unrelated concurrent changes are rebased automatically. Conflicting profile changes and protection rules stop the push. Nothing bypasses branch rules.

The timestamp represents **the last changed, successful GitHub snapshot**, UTC. Repeated identical checks preserve the prior timestamp and chart endpoint. The rolling date range is data, so advancing to a new calendar day updates the heatmap bounds even on quiet days. The Actions run history records successful no-op checks.

## Local verification

Use Python 3.12, Node 22, GitHub CLI and the Python packages in the generated workflow. Run `npm ci --ignore-scripts --no-audit --no-fund` inside `scripts/profile/shieldcn` before the first full build. From the repository root run any of the following.

```sh
python scripts/profile/refresh.py --check
python scripts/profile/refresh.py --offline --check
python scripts/profile/refresh.py --offline --force
python scripts/profile/refresh.py
python tests/test_refresh.py
python scripts/profile/check_typography.py
python scripts/profile/workflow.py
actionlint .github/workflows/profile-assets.yml
```

The first command fetches and verifies without promoting. Offline mode uses saved snapshots. Force bypasses the stage cache. The script that writes the workflow only updates local YAML. These commands have no publishing step. Keep the generated data, vendored modules, fonts and evidence files together. Configure the schedule and output paths in `scripts/profile/workflow.py`. Maintain dates and tracked project names in `profile/refresh.json` and corresponding presentation bindings in `profile/profile.json`.

## Coverage matrix

The 58 numbered top-level blocks below include nested disclosures, links, diagrams and child cards. IDs are zero-based indices into the configured blocks. All daily and calculated rows retain the last valid output on failure. Live images depend on shieldcn and GitHub image caching and can show alt text during an outage.

| Blocks and components | Changes | Source and mechanism | Frequency and status | Fallback or reason for review |
|---|---|---|---|---|
| 0, 1, 3, 12, 22, 31, 38, 42, 47, 53, 55–57 · portrait, navigation, headers, social links, credits | By choice | Authored profile, portrait and fonts | Static, rendered locally | Approved identity, layout and destinations |
| 2, 23–26, 54 · introduction, Auric and CODESTREAK cards, footer subtitle | Yes | Configured dates and calendar date, calculated status and inclusive months | Daily | Last valid roles. Review extensions and end dates |
| 4–11 · award cards, timeline, medal, certificate animation, evidence and other recognition | New results | Reviewed portfolio, event and leaderboard evidence | Daily discovery and export ingestion | Reviewed competition results. No authenticated scraping or automatic credential claims |
| 13–21 · projects, demos, screenshots, baseline figures, architecture diagrams and links | Mixed | Reviewed project evidence, repository facts in block 37 | Daily status, manual project narrative | Historic test results and release links refer to specific versions |
| 14 · ScreenSaathi stats | Yes | Live shieldcn release, CI, release asset downloads, stars and forks | On request, provider cached | Descriptive alt text and existing release evidence |
| 27–30 · previous roles, leadership and memberships | Mixed | Configured open periods calculate time, earlier records stay reviewed | Daily for dated open roles | No unsupported start dates, renewals or new roles inferred |
| 32–33 · weekly chart, contribution total, restricted count and update time | Yes | GitHub calendar, weekly sums, aggregate restriction field | Daily | Missing restricted value explicitly unavailable, zero preserved |
| 34–35 · views, followers, stars and streaks | Yes | Three existing shieldcn endpoints and consecutive positive calendar days | Live badges, daily streaks | Counts are badge loads. Current streak ends on last observed date, longest is within the calendar |
| 36 · heatmap, daily, weekly and monthly totals, inline skyline and downloadable mesh | Yes | Same validated calendar for all displays, Sunday weeks | Daily | Leading and trailing padding stays blank, partial weeks counted as observed |
| 36 · lifetime curve, contribution badges, account age | Yes | GitHub commit contributions in monthly windows, account creation, public original default branches | Daily | Public default-branch authorship has a narrower scope than lifetime GitHub contributions |
| 37 · public repository count, stars, forks, releases, followers and following | Yes | Paginated owned public repository metadata, user counts | Daily | Public scope only, no private repository names or counts |
| 37 · engineering activity, authored PRs, open and merged PRs, authored and closed issues, organizations | Yes | Public search counts, public membership endpoint | Daily | Closed issues are not necessarily resolved. External merges mean outside this account |
| 37 · most active, recent and new repositories | Yes | Default-branch commits by author over 30 calendar days, push and creation dates | Daily | Excludes forks and the profile repository. Creation dates do not imply publication dates |
| 37 · seven project records | Yes | Public availability, archived state, open issues, recognized SPDX license, latest published release, push dates | Daily | Missing from public list is shown explicitly. Missing optional metadata omitted |
| 39–41 · stack icons, language chart and outlined groups | Mixed | Curated tools, bytes across public original repositories | Daily distribution, manual icons | Usage by bytes does not establish expertise |
| 43–46 · education cards and disclosures | Mixed | Configured IIT enrolment milestone and SIET period | Daily elapsed months, manual degrees | Graduation and credentials require confirmation |
| 48–52 · credentials and issuer links | New credentials | Curated issuer and HackerRank evidence | Daily import of reviewed HackerRank exports, other issuers manual | No verified direct public credential feed configured |

Full JSON snapshots retain the daily, weekly and monthly series, repository metrics and latest published tags. The reviewed project release remains linked alongside live data. GitHub release downloads are separate from package registry installs. No package registry identifiers or authorized HackerRank feed are configured. Connect an authorized adapter and review new professional facts before adding them. Roles without confirmed end dates remain open until corrected. No changes were made to unrelated repository workflows.

See [GitHub scheduling](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), [token permissions](https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-guides/use-github_token-in-workflows), [rate limits](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) and [shieldcn](https://github.com/jal-co/shieldcn).

## Hosted preflight and inactivity

On the default branch, Actions → profile-assets → Run workflow defaults to `report_only`. It runs collection, validation and rendering and skips the branch update. Clear this checkbox for a manual refresh with writes. The daily schedule already permits updates. See [release checks and rollback](RELEASE.md).

The [built-in token](https://docs.github.com/en/actions/concepts/security/github_token) represents an installation scoped to this repository. It does not inherit a developer's private access. [ContributionsCollection](https://docs.github.com/en/graphql/reference/users#contributionscollection) depends on viewer permissions and sharing settings. Read the calendar as returned, never add restricted counts to the total. If the viewer cannot establish a positive restricted count, the display conservatively omits that figure, even for an ambiguous zero. The report records the viewer, aggregate and snapshot time. A successful change of viewer can change totals. On unsuccessful acquisition the previous dated snapshot stays in use.

A real generated commit updates branch history. GitHub's [schedule policy](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) does not promise that bot-only pushes reset its inactivity timer. Do not rely on a no-change run, a cache hit or a report artifact as repository activity. After 60 days of repository inactivity GitHub can disable a public schedule. No job can recover while disabled. Open Actions → profile-assets → Enable workflow, then run the preflight and refresh. No keepalive commits are generated.
