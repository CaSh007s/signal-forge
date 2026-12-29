# Signal Forge stabilization

## Checkpoint

Session 10 · **Phase 9 complete**. Await explicit Phase 10 approval. Incoming tree clean at `471194ffa52869402172e7678947f9cde6144aea`. Compared with `93597dd`, Phase 8 changes are committed. Phase 9 changes remain local.

Baseline: `main` at `038859379a4b3d7c3945197a05199e394b0c3fa7` (same as local `origin/main`). Initial `git status --short --branch --untracked-files=all` showed only untracked `.vscode/settings.json`. No tracked diff. No earlier tracker or session to reconcile.

## How to resume

1. Read this file first. Run `git status --short --branch --untracked-files=all`, `git rev-parse HEAD` and `git diff --stat HEAD`. Compare with the checkpoint and use `git diff --stat 0388593..HEAD` for intervening commits. Preserve unrelated work.
2. Confirm the approved phase and exact next task below. Read only relevant files and revisit earlier evidence only if affected by changes. Stop at each phase boundary for explicit approval.
3. Reproduce before editing. Record evidence, severity, root cause, proposed remedy and regression exposure. Ask before changing ambiguous behavior. Apply minimal fixes only in approved implementation phases. Add focused regression tests when warranted.
4. Update this file after each meaningful task. Record changed/deleted paths and reasons, actual commands and outcomes, decisions, blockers and next step. Split large phases at a documented checkpoint. End with a concise handoff.

Use stable, never-recycled IDs `SF-NNN`. Allowed issue statuses are **Pending**, **Investigating**, **Confirmed**, **In Progress**, **Fixed — Unverified**, **Verified**, **Blocked**, **Not Applicable**. Require supporting evidence for Verified and a reason for Not Applicable. A checked phase means its scoped work is complete, independent of open issues assigned to later phases.

## Constraints

- Preserve features, intended behavior, API contracts, architecture, deployment configuration, package managers, themes, type, branding, layout and interactions. No redesigns, speculative fixes, unnecessary rewrites, dependencies or major upgrades. Obtain approval before any public API change.
- No destructive database operations, user data deletion, cache clearing, secret disclosure or overwriting unrelated changes. No commits, pushes or deployments without explicit approval. Never commit secrets, local artifacts, logs, `AGENTS.md`, `rules.md` or `task.md`.
- One task at a time. No subagents or rewriting `task.md`. Use pnpm and uv. Do not use pip or install from requirements files. No linters, formatters or warning-only cleanup under current project rules. Run the smallest relevant check. Full suites and production builds need an explicit request. Never weaken tests or suppress failures.
- Do not open or scan dependency locks, `node_modules/`, `.venv/`, `dist/`, `.next/`, `.env` or binary/data files. Use names only for inventory. Keep secrets and URLs out of code, document configuration names in an example environment file when approved.
- Keep TS strict without new `any`, Python typed, components separated by responsibility and backend control flow shallow. No empty catches. Follow PascalCase for components/types/classes, camelCase for JS/TS functions and variables, snake_case for Python files and variables. Keep desktop forms viewport-friendly and mobile forms stacked, including short and zoomed screens.

## Product and architecture

Signal Forge turns a company query into a market research memo, sentiment score and price chart. Users can revisit reports in an owner-specific archive. This is a source map, not a live deployment inventory.

- **Web** — `frontend/package.json` declares Next.js ^16.1.6 App Router, React 19.2.3, TypeScript 5, Tailwind 4, Radix, Framer Motion, next-themes, Recharts and Supabase JS/SSR. Strict TS uses `@/*` from the frontend root. `frontend/app/layout.tsx` supplies typography, dark default theme, preferences and auth dialog state. `(app)/layout.tsx` adds user/sidebar contexts and navigation. Dashboard, agent and report pages delegate to client components. Root `package.json` has separate dependencies and no scripts.
- **Auth** — Landing at `/`, `/auth/signup`, `/auth/signin` with password/OAuth and MFA, then `/auth/callback` exchanges a code for cookies and defaults to `/dashboard`. `frontend/context/user-context.tsx` observes session and MFA state. `frontend/lib/auth.ts` reads the session token for bearer requests to the API configured by `NEXT_PUBLIC_API_URL`.
- **API and storage** — Python pin 3.11.12. `backend/app/main.py` mounts FastAPI routers, configures CORS and exposes `/` and `/health`. Startup creates SQLAlchemy tables and initializes a Redis limiter. `db.py` requires `DATABASE_URL` and handles SQLite options. README describes Supabase/PostgreSQL. `models.py` links User to Report by owner ID. `schemas.py` defines Pydantic contracts. `auth_utils.get_current_user` checks Supabase JWTs, finds or creates users by email and attaches subject and currency. Separate password routes under `/api/auth` are mounted.
- **Research** — `/agent` checks key status, prompts for a Gemini key as needed and posts to `/api/analyze`. `backend/app/api/user_keys.py` and `services/{gemini_resolver,encryption,supabase_client}.py` handle admin fallback and Fernet-encrypted keys in Supabase user metadata. `api/endpoints.py` resolves the ticker via Gemini, checks Redis unless regenerating and uses provider quota feedback. `agent/graph.py` loops between Gemini 2.5 Flash and LangGraph tools for yfinance and Tavily. The handler parses score/Markdown, gets chart data, updates or inserts an owner/ticker report and caches a freshness marker for 12 hours. A hit reuses the matching SQL report.
- **Archive and settings** — `/dashboard` lists, filters and deletes reports. `/reports/[id]` loads an owner-scoped report, changes chart timeframe, regenerates and exports PDF. `services/finance.py` handles history and currency conversion. `/settings` covers profile, currency, password, TOTP, JSON export and purge. Browser storage includes the sidebar pin. The agent checks key status on mount. Supabase metadata, SQL reports and the Redis cache have separate lifetimes.

## Phase 0 baseline

Local checks from the repository root. No installation, dependency resolution against a registry, live provider calls, server startup or application writes. Tool versions from `node --version`, `pnpm --version` and `uv --version` were 26.10.0, 10.33.0 and 0.12.23 respectively.

| Check | Observed result |
| --- | --- |
| Frontend type check | **Blocked**. `pnpm --dir frontend exec tsc --version` and `pnpm --dir frontend exec tsc --noEmit --incremental false --pretty false` reported command `tsc` not found. Type check exited 254 before compilation. |
| Production build | **Blocked**. `pnpm --dir frontend exec next --version` reported command `next` not found. `pnpm --dir frontend build` was not run. It writes generated output and requires explicit build authorization. |
| Lint | **Blocked** by the standing no-linter rule. Frontend declares an ESLint script. No lint or formatting results claimed for either stack. |
| Backend syntax | In-memory compilation below exited 0 for all 21 tracked Python files on CPython 3.11.14. The interpreter differs from the patch pin. No imports or bytecode writes. This does not test runtime imports, types or behavior. |
| Backend type check | **Blocked**. No tracked Python project/type-check setup identified. `command -v pyright` and `command -v mypy` returned no paths. |
| Unit, integration and E2E | No frontend test script or tracked frontend test/spec files identified. Only Python test-named file found was the manual live-provider script `backend/test_agent.py` (SF-006). No automated tests executed. |
| Browser and API smoke checks | **Blocked**. Next CLI unavailable. Backend startup can create tables and contact Redis. No isolated DB, cache or provider fixtures established. No deployed instance exercised. |

Python discovery with `uv python find --offline --no-python-downloads 3.11` initially hit sandbox cache permissions and succeeded after authorized access. The actual check used a temporary uv cache. The no-project warning was expected because there is no backend `pyproject.toml`.

```sh
uv run --no-project --no-cache --offline --no-python-downloads --python 3.11 python -IB -c '
from pathlib import Path
from sys import argv, version
print(version.split()[0])
for name in argv[1:]:
    compile(Path(name).read_bytes(), name, "exec")
print(f"{len(argv)-1} Python files compiled in memory")
' $(git ls-files 'backend/*.py')
```

## Findings by severity

The Phase 0 findings below come from source inspection at the baseline commit. Severity reflects potential impact. No production incident, actual credential exposure or user-data access was established. Phase 1 changes and verification follow separately.

| ID | Severity | Status | Evidence and root cause | Proposed action and regression check |
| --- | --- | --- | --- | --- |
| SF-001 | High | Verified | The old ticker-only key returned another owner's report and ID. `backend/app/api/endpoints.py` now matches the owner, ticker, requested currency and current saved response. Redis holds a 12-hour freshness marker. | In-memory API tests covered two owners, currency switches, repeated requests, regeneration, deletion, purge and stale markers. Retest against isolated Redis and PostgreSQL during regression. |
| SF-002 | High | Verified | `backend/app/main.py::lifespan` printed a synthetic Redis credential on both successful initialization and a simulated exception containing the connection URL. | Static messages passed both capture cases in `backend/test_security.py`. Review existing host logs privately and rotate any exposed Redis credential. |
| SF-003 | Medium | Verified | Duplicate registrations let OpenAPI document shadowed handlers. With explicit approval, removed the duplicate detail GET and DELETE in `backend/app/api/reports.py` and documented the actual 200 JSON DELETE response in `api/endpoints.py`. | Mounted API tests confirmed owner-only detail access, 404s for another owner, 200 DELETE, updated schema and both collection URLs. Generated clients may observe a changed GET operation ID and detail tags. |
| SF-004 | Medium | Verified | The dashboard removed a card before validating its delete request. Cards now remain visible until the API accepts deletion. Session, HTTP and connection failures show feedback and re-enable the action. | Headless Brave verified missing session, 401, 500, offline and success, including preservation of the other report. |
| SF-005 | Medium | Verified | Settings previously exported a fixed empty message and all Supabase metadata. The user selected saved reports plus basic profile fields. `frontend/lib/archive.ts` checks session ownership and reads the authenticated list. | Populated, empty, failed and mismatched-session export fixtures passed. Only ID, email, creation time, name, avatar style and currency are included from the profile. |
| SF-006 | Medium | Verified | `backend/test_agent.py` imported the missing `app_graph` symbol, sent obsolete company/ticker fields and expected a report field. The script now uses the actual graph export, a typed message state and the final message from streamed agent updates. | Phase 2. Offline fake-graph verification passed. Live LangGraph/provider execution remains pending. |
| SF-007 | Low | Verified | `README.md` described Next.js 14 while `frontend/package.json` declares ^16.1.6. Updated the badge and stack table to Next.js 16. | Temporary pnpm resolution reported Next.js 16.5.3. The checked-in frontend version range is unchanged. |

### Pending decisions and blockers

| ID | Status | Scope and next evidence |
| --- | --- | --- |
| SF-009 | Verified | User confirmed BYOK exemption and key retention until explicit logout or purge. Removed daily checks and increments for the only supported key sources, personal and admin. Removed unload deletion and local key-status trust. Tested generation, regeneration, provider rate limits, logout and purge with mocks. Recheck session transitions in Phase 7. |
| SF-010 | Verified | Phase 3. Frontend type-check, backend app import and API schema generation passed in disposable pnpm and uv projects. Setup and versions are below. These checks use freshly resolved compatible versions. The exact hosted packages, build and runtime services were not verified. |
| SF-011 | Blocked | Phase 8 confirmed `backend/sql_app.db` and `dump.rdb` remain tracked by name. Phase 1 found no current source references. Their contents and deployed use are unknown. Project rules prohibit opening them, and removal or history changes require a separate retention decision. Preserve both pending that decision. |
| SF-015 | Verified | Low · The sign-in form now displays failed callback and Google initiation messages. Brave exercised the real callback redirect without a code and a mocked provider failure. The Google button became available again. |
| SF-016 | Verified | Low · Phase 9. Replaced the deprecated TavilySearchResults wrapper using the existing tavily-python client. A mocked transport comparison returned the same memo with advanced search and three results. Targeted tests verified content, client closure and DuckDuckGo fallback. |

### Phase 1 removals

| ID | Severity | Status | Evidence and implemented change |
| --- | --- | --- | --- |
| SF-008 | Low | Verified | Deleted `frontend/lib/use-agent.ts` and `frontend/lib/api.ts`. Only the superseded streaming hook called `saveReport`, and nothing consumed the hook. It targeted an unregistered stream endpoint. The agent page and report regeneration still use `/api/analyze`. |
| SF-012 | Low | Verified | Deleted `frontend/components/protected-route.tsx` and removed unused exports from `frontend/lib/auth.ts`. Nothing consumed the wrapper, which was the sole caller of `isAuthenticated`. The remaining active `getToken` implementation is byte-for-byte identical. |
| SF-013 | Low | Verified | Deleted `backend/routers/app.py`. The module had no imports or registration and depended on a missing top-level `database` module. The mounted `backend/app/api/auth.py` router is still registered at `/api/auth`. |
| SF-014 | Low | Verified | Deleted `frontend/public/{file,globe,window}.svg`. Source and documentation contained no references. The check covers repository consumers. Direct external requests to those static URLs could no longer resolve after deployment. |

### Phase 4 findings

| ID | Severity | Status | Reproduction, fix and verification |
| --- | --- | --- | --- |
| SF-017 | High | Verified | A database quota error used to trigger Gemini key deletion. Only the two provider calls now map model errors. Invalid key markers return 428, provider quota exhaustion 429, invalid companies 400 and other failures a generic 500. Mock tests confirmed a timeout and database error preserve the key and omit raw details. |
| SF-018 | Medium | Verified | Blank queries reached Gemini. Empty reports and out-of-range scores reached persistence. Trimmed requests, handled text blocks and rejected empty or incomplete reports before persistence. Verified plain Markdown, malformed quotes, fenced JSON and score bounds with neutral fallback 50. |
| SF-019 | High | Verified | Missing FX quotes previously relabeled USD 10 as INR 10. `services/finance.py` now keeps the original currency and prices when no valid rate is available. Fresh and saved chart fixtures passed including a real 1.0 conversion rate. |
| SF-020 | Medium | Verified | A truthiness fallback in `DashboardClient.tsx` replaced zero with 50. The new nullish fallback preserved 0 and 100 and defaulted missing and null values to 50 in a Node expression check. |

### Phase 5 evidence

An offline FastAPI TestClient probe used in-memory SQLite, two synthetic users and mocked Redis, models and finance services. The second user received the first user's USD report and ID, then got 404 on detail with an empty archive. After regeneration and purge, the old ID remained reachable via analysis (SF-001). DELETE returned 200 JSON while OpenAPI listed 204 and 422 (SF-003). The user then approved the schema correction.

Implemented owner-specific freshness markers, post-commit invalidation, optional cache handling and response-only currency conversion. The marker includes the requested currency and exact saved response because regeneration replaces the same row. Older ticker-only entries are ignored and expire naturally. Approval covered removal of the duplicate detail handlers and the resulting OpenAPI operation ID and tag changes. Added the DELETE response model.

| ID | Severity | Status | Evidence and resolution |
| --- | --- | --- | --- |
| SF-021 | Medium | Verified | Looking up an EUR chart in GBP persisted new prices. List and detail now convert a response model. Tests prohibited commits during reads and confirmed the original prices and currency on subsequent reads. |
| SF-022 | High | Verified | A cache failure after commit returned 500 despite a saved report. Redis errors now degrade to a miss or a logged write/invalidation failure. Tests injected Redis connection failures and a failed SQL commit. The previous report and marker survived rollback. |

### Phase 6 evidence

| ID | Severity | Status | Finding and change |
| --- | --- | --- | --- |
| SF-023 | Medium | Verified | A failed timeframe change previously relabeled the existing chart. Report view now advances the label only after valid data arrives. Brave verified HTTP 500, same-label retention, retry and successful 1Y selection. |
| SF-024 | Medium | Verified | At 320 × 260 CSS pixels the BYOK modal clipped its heading and action. The dialog now scrolls. Report and chart controls wrap and authentication can scroll. Verified BYOK submission and signup navigation in the short viewport and report/chart control bounds at 320px. |
| SF-025 | Medium | Verified | A saved 280px sidebar offset was applied to narrow viewports by both the layout and navbar. Desktop pinning now depends on width and hover support. Verified desktop pin persistence, compact navigation open/close and content bounds at 1440px, 720px and 320px. |
| SF-026 | Medium | Verified | Agent errors disappeared with the progress view, report failures looked like missing data, and failed OAuth initiation left the button busy. Brave verified persistent agent 429 feedback, a distinct HTTP 500 report error, archive list retry, and recoverable Google initiation failure. |

### Phase 7 evidence

| ID | Severity | Status | Finding and change |
| --- | --- | --- | --- |
| SF-027 | High | Verified | `backend/app/api/endpoints.py` looked up the destination only after the agent finished. A second regeneration, DELETE or purge completed first. All three late responses returned 200 and republished "Late result" even after purging an empty archive. Approved latest generation precedence and HTTP 409. Short SQL transactions now reject all three late writes with 409, including during Redis outages. Overlapping unrelated owners and tickers still succeed. |
| SF-028 | High | Verified | Two Brave tabs switched from alpha to beta. The dashboard kept alpha's card, and the agent stayed mounted on sign-out. `frontend/context/user-context.tsx` now invalidates old refreshes and resets account views by identity. Browser checks passed for account switch, a delayed refresh, sign-out and late agent navigation. |
| SF-029 | Medium | Verified | Saving a key in one tab left the second agent locked. Key status and archive views fetched only on mount, and the modal retained its input while hidden. Same-owner tabs now receive invalidations and re-read the server. Brave passed key save, new report, deletion, purge, currency refresh and 409 feedback in agent and report views. |
| SF-030 | Low | Verified | A second tab changed sidebar-pinned to true but the desktop pin did not update. Storage events now sync the pin. Brave passed pin propagation, loading, logout and purge with storage exceptions injected for the pin and legacy flags. |
| SF-031 | Medium | Verified | During SF-029 verification a delayed background archive response restored a card after successful DELETE. `DashboardClient.tsx` now aborts and retries an overlapping list request after successful deletion. Brave replayed a delayed currency refresh and the card stayed deleted. |

### Phase 8 evidence

| ID | Severity | Status | Finding and change |
| --- | --- | --- | --- |
| SF-033 | Medium | Verified | Raw auth, Supabase, key and market provider exceptions reached logs. `backend/app/agent/tools.py` also passed provider errors and response bodies into model context. Removed raw details. Synthetic Supabase and market data failures stayed out of captured output and tool results. |
| SF-034 | High | Blocked | `backend/app/auth_utils.py` checks the token but omits a current identity and enrolled factor check. User directed preserving API behavior. Revisit server-side identity, verified-factor and AAL checks only with future approval. Owner resolution still uses email. |
| SF-035 | High | Verified | `backend/app/api/auth.py` issued a synthetic token without a configured signing secret. Approved 503 for local registration and login. Blank configuration now fails before queries or commits. Configured registration and login passed. |
| SF-036 | High | Verified | `backend/app/services/gemini_resolver.py` accepted a bare admin username at another email domain. User confirmed the bypass is for their Gmail address. Exact case-insensitive full addresses passed and bare or different-domain matches failed. Verify hosted ADMIN_EMAIL contains the complete address. |
| SF-037 | Medium | Verified | `frontend/app/auth/callback/route.ts` concatenated unvalidated next values with the origin. Local paths resolve against the current origin. Nine mocked callback cases covered local paths and query strings, dashboard fallback and exchange failure. |
| SF-038 | High | Verified | `frontend/context/user-context.tsx` allowed protected views after failed assurance checks. `frontend/app/auth/signin/page.tsx` restored scheduled accounts before MFA and continued after factor lookup errors. Brave confirmed failed checks kept the archive inaccessible and restoration followed successful MFA. |
| SF-039 | Medium | Verified | A Supabase-managed account stores a placeholder in the local password column. Passing it to legacy password verification raised UnknownHashError. The mounted login route now returns its existing incorrect-credentials response (400). |
| SF-040 | High | Blocked | SQLAlchemy startup creates users, reports and pending_analyses. Hosted schema exposure, grants and row-level security are outside repository evidence. Verify effective access for anon and authenticated roles on all three tables with authorized hosted metadata before rollout. No exposure confirmed. |

### Phase 9 evidence

| ID | Severity | Status | Finding and change |
| --- | --- | --- | --- |
| SF-041 | High | Verified | Synchronous provider, SQL and Redis calls in `backend/app/api/endpoints.py::analyze_company` stalled a 5 ms event-loop probe. With 80 ms each for ticker and chart, maximum gaps were 185.1 ms on miss, 92.7 ms on hit and 177.6 ms on force. Worker threads reduced these to 18.2, 5.9 and 6.6 ms in the same fixture. Agent invocation stays async. |
| SF-042 | Medium | Verified | ORM expiration after pending registration caused an extra SELECT and a held connection during key and ticker lookups. Snapshotting key owner fields eliminated both. Reusing the hit transaction for cleanup reduced begins from three to two. Miss and force retain three commits for request ordering, claim and save. |
| SF-043 | Medium | Verified | Three saved USD reports requested in EUR made three identical rate calls with a SQL connection checked out. The repeated fixture recorded one rate call and zero connections held after releasing read transactions and reusing successful rates per list. |
| SF-044 | Medium | Verified | An exception at the lifespan yield skipped shutdown. The async and sync Redis doubles each recorded zero closes. AsyncExitStack raised both counts to one on the same interrupted shutdown. |
| SF-045 | Medium | Verified | Brave counted two chart containers and 162 hidden print descendants on an idle synthetic report. Leaving during the export delay caused a PDF failure alert on the dashboard. On-demand rendering left one idle chart and zero print nodes before and after two downloads. Navigating away canceled export without alerts or extra downloads. |
| SF-046 | Low | Verified | Sign-in, signup, settings save and clipboard feedback scheduled timers without cleanup. Bound them to their views. Brave checked canceled sign-in navigation, normal redirects, clipboard reset and settings save. |
| SF-047 | Medium | Verified | Both Alpaca requests omitted timeouts in a transport probe. Set 5 seconds for connection and 30 seconds for read inactivity. Both calls recorded the new limits and injected timeouts preserved the existing tool error and unavailable chart paths. |

## Roadmap and dependencies

- [x] **0 — Baseline.** Map code and flows, capture evidence and limitations, establish this checkpoint.
- [x] **1 — Dead code and legacy files.** Removed disconnected research and auth code plus orphaned assets. Retained the manual agent script for Phase 2 and deferred data retention to Phase 8.
- [x] **2 — References and routing.** Checked local navigation, callback, dynamic report routes, API paths and aliases. Repaired SF-006. Characterized SF-003 and deferred the public schema decision. Logged SF-015 for Phase 6.
- [x] **3 — Dependencies and configuration.** Resolved SF-007 and restored isolated checks for SF-010. Mapped dependency manifests and configuration variables, added blank templates, and preserved existing deployment manifests.
- [x] **4 — Business logic.** Verified analysis validation and error mapping, report parsing and regeneration, BYOK policy, currency fallback and the settings archive using isolated checks.
- [x] **5 — API and data integrity.** Verified report ownership, persistence, rollback, read-only chart conversion, cache invalidation, collection routes and approved schema corrections.
- [x] **6 — UI reliability.** Fixed archive request states, OAuth errors, agent error visibility, chart timeframe recovery and narrow or short viewport clipping. Verified in headless Brave with synthetic fixtures.
- [x] **7 — State and persistence.** Verified SF-027–031, revisited SF-001/004/009/022 and checked session transitions, preferences, local flags, conflicts, counters and cache marker lifetimes. Offline-first sync is **Not Applicable** because there is no offline queue or service worker. Preserve network error recovery.
- [x] **8 — Security and privacy.** Reviewed auth boundaries, MFA, owner checks, key handling, metadata exports, logging, CORS and retained artifacts. Rechecked SF-001/002/005/011. See SF-011/034/040 for remaining decisions and hosted evidence.
- [x] **9 — Performance and resource use.** Measured event-loop stalls, SQL transactions, conversions, provider calls, Redis shutdown and report rendering. Verified SF-016 and SF-041–047. Reviewed subscriptions and timer cleanup. See Session 10 for fixture limits.
- [ ] **10 — Regression and readiness.** Reconcile all IDs and residual risks. With approval and isolated fixtures, run applicable full suites, build and browser flows. Record evidence and missing coverage. Lint remains subject to the standing restriction. No deployment implied.

## Session 1 handoff

- **Changes** — Created `STABILIZATION.md` for the requested persistent audit record. No other files changed by this session. No deletions, dependency changes, application fixes or commits.
- **Verification** — Final `git status --short --branch --untracked-files=all` showed only the pre-existing editor settings and this new tracker. `git diff --stat HEAD` was empty. An `awk` check using full checkbox prefixes confirmed 11 ordered phases with only Phase 0 checked and 11 sequential issue IDs, zero mismatches.
- **Decision** — Keep Phase 0 read-only outside this tracker. Deferred all remediation, including high-severity findings. Do not mistake duplicate-looking code for unused functionality or a failed tooling preflight for a failed application build.
- **Regression risks** — Removing a helper could break alternate login or report creation. Changing cache scope can affect owner isolation, costs and quotas. Route ordering can change status codes and payloads. Key lifetime and exports involve user privacy. Retain these checks across phases.
- **Next** — Wait for explicit Phase 1 approval. Then run the resume checks above and start SF-008 with `git grep -nE 'useAgent|use-agent|saveReport|@/lib/api' -- 'frontend/*.ts' 'frontend/*.tsx'`. Follow direct, re-exported and dynamic references. Record consumers and proof before deciding on any edit. If verification is blocked, preserve the candidate and document the gap. Stop after Phase 1 or its next checkpoint.

## Session 2 handoff

- The user approved Phase 1 only. Updated this tracker, edited one auth module and deleted seven disconnected source/asset files listed under Phase 1 removals. `git diff --name-status HEAD` showed exactly those eight tracked paths. No commits.
- The post-edit `git grep -I -n -E` reference check over tracked source and docs returned exit 1 with no matches for the deleted symbols, module names or SVG names. A positive search found the four remaining `getToken` consumers, both analysis calls and the mounted auth router.
- `git show HEAD:frontend/lib/auth.ts | sed -n '1,6p' | cmp - frontend/lib/auth.ts`, `pnpm --dir frontend exec node --check lib/auth.ts` and `git diff --check` exited 0. Verified in the Phase 1 table refers to source reachability and preservation checks. Frontend type-check still blocked with command `tsc` not found (exit 254). Runtime and build coverage remain pending.
- `backend/test_agent.py` is a directly runnable manual script despite having no checked-in callers. Retained it while SF-006 remains open. Preserve mounted report and auth routes. Runtime regression risks are optional external static URL consumers and coverage gaps in the research and authentication flows.
- **Next** — Wait for explicit Phase 2 approval. After the resume checks, start SF-003. Compare router registration order in `backend/app/main.py`, overlapping decorators in `api/endpoints.py` and `api/reports.py`, and the retained frontend report callers. Record the dispatch and API schema differences with isolated verification where possible. Preserve behavior until any needed contract change is approved. Stop at the next Phase 2 checkpoint or phase boundary.

## Session 3 handoff

### SF-003 routing evidence

| Method and path | First registered handler and runtime behavior inferred from route order | Later handler and schema impact inferred from upstream code |
| --- | --- | --- |
| GET `/api/reports/{report_id}` | `endpoints.get_report` filters by owner and returns 404 for a missing or inaccessible record. Converts chart currency when needed. Called by `ReportClient`. | `reports.read_report` declares the same success model with a different operation ID and tag. Its implementation has a separate ownership error and no conversion. |
| DELETE `/api/reports/{report_id}` | `endpoints.delete_report` looks up by owner, invalidates the ticker report cache and returns 200 with JSON. Called by `DashboardClient`. | `reports.delete_report` declares 204 with no response body. Its implementation has a separate ownership error and no cache invalidation. |

Source-based inference follows [Starlette route priority](https://starlette.dev/routing/#route-priority) and [FastAPI’s OpenAPI builder](https://github.com/fastapi/fastapi/blob/master/fastapi/openapi/utils.py), which updates a path's method entries as it iterates. The deployed dependency version and schema were not queried. The two collection URLs are distinct. `GET /api/reports` is the dashboard's list endpoint. `GET /api/reports/` has pagination and `POST /api/reports/` supports creation. Phase 5 should confirm dispatch and schema with an isolated FastAPI app and seek specific approval before changing the published operation IDs or response declarations. Test owner-scoped 404s, currency conversion, delete status/body and cache invalidation with fixtures.

### Changes and verification

- Updated `backend/test_agent.py` to keep its normal `uv run`/Python script entry point and stream mode while passing a `HumanMessage` and displaying the final report preview. Imports live inside `run_test` so test discovery can import the module without loading provider code. No application routes, links, files or providers were removed.
- `uv run --no-project --no-cache --offline --no-python-downloads --python 3.11 python -IB` ran three focused inline checks. The source AST check found 13 distinct mounted method/path pairs, exactly the two expected duplicates and 15 existing frontend alias targets. The navigation check resolved eight local targets, the OAuth callback and all six tracked README screenshot paths, and confirmed the README fragment IDs. The changed script and graph compiled in memory.
- The same uv invocation with `runpy.run_path` and stubbed graph/message imports verified the script's main entry point, TSLA message, streamed node logs and final preview. A second fixture verified that an empty stream raises an error. This covers the script contract without contacting providers. It does not verify live LangGraph behavior.
- The local FastAPI preflight using `python -IB -c 'import fastapi, starlette; print(fastapi.__version__, starlette.__version__)'` under the same uv flags failed with `ModuleNotFoundError: No module named 'fastapi'`. Actual OpenAPI generation and request dispatch remain unverified. No dependency installation, hosted calls or browser checks performed.
- `git diff --check` passed. Working-tree changes are this tracker and `backend/test_agent.py`. No commits, pushes or deployments. The editor settings file was already committed when this session began.

### Next session

Wait for explicit Phase 3 approval. Then compare HEAD and the working tree against the Session 3 checkpoint and start SF-010. Inspect the tracked root/frontend dependency manifests and backend packaging metadata, identify the minimal pnpm/uv setup for reproducible checks, and document configuration names without opening environment or lock files. Keep SF-003 queued for Phase 5 and SF-015 for Phase 6. Phase 3 ends at its next checkpoint or phase boundary.

## Session 4 handoff

### Configuration and packaging

- The root JS manifest declares four libraries also declared by `frontend/package.json` and has no scripts. The app runs from `frontend/`. The tracked frontend lock belongs to the existing package setup. Python 3.11.12 is pinned at the root and the backend has an existing deployment dependency manifest, including `fastapi-limiter==0.1.6` and `yfinance>=1.2.0`. No tracked uv project was present. Package manifests, locks, framework configuration and deployment settings were retained. The temporary toolchains below avoid changing how the hosts install dependencies.
- Added `frontend/.env.example` for Supabase URL/browser key and API base. Updated `frontend/.gitignore` to allow only that example among the previously ignored frontend environment variants. The existing API URL fallback is loopback on port 8000. OAuth builds a callback from the browser origin. Backend CORS uses a source-defined localhost port 3000 origin and a deployed frontend origin. Actual hosting dashboards, CORS behavior and provider redirect allowlists were outside this local check.
- Added `backend/.env.example` with database, Redis, Supabase, BYOK encryption, Tavily, optional Gemini/admin fallback, password token and Alpaca settings. Redis defaults to local Redis. Tavily gets its key through the integration rather than an explicit application environment lookup. Supabase service credentials, encryption material and provider keys belong on the backend. Startup creates tables, so use an isolated database for smoke tests. No real environment files were opened and the examples contain no active values.
- Updated `README.md` for SF-007. No application logic was modified. The only other changed file was this tracker.

### Repeating the isolated checks

1. Create a temporary directory under `/tmp`. Copy `frontend/package.json` and tracked frontend TS/TSX/MJS/CSS sources plus `tsconfig.json` to its `frontend/` subdirectory. Copy tracked Python sources into its `backend/` subdirectory. Copy no locks, environment files or data. The Phase 3 check selected tracked paths with `git ls-files -z` and archived only those sources.
2. For the frontend run `pnpm --dir <temp>/frontend install --ignore-scripts --lockfile=false --store-dir <temp>/pnpm-store --config.fetch-retries=0`. Then run `pnpm --dir <temp>/frontend exec next --version` and `pnpm --dir <temp>/frontend exec tsc --noEmit --incremental false --pretty false`. Version and type-check exited 0 with Node 26.10.0, pnpm 10.33.0, Next 16.5.3 and TypeScript 5.9.3. No build or generated Next route types were used.
3. Initialize the temporary backend using `uv --cache-dir <temp>/uv-cache init --bare --name signal-forge-check --python 3.11 --no-pin-python <temp>/backend` before copying Python sources. Run `uv add --directory <temp>/backend --no-python-downloads --cache-dir <temp>/uv-cache` with the dependency arguments below. Phase 3 used uv 0.12.23 and CPython 3.11.14. Registry and sandbox cache access initially failed. Both installs succeeded with authorized access and a dedicated temporary cache/store.

```text
fastapi 'fastapi-limiter==0.1.6' 'yfinance>=1.2.0' uvicorn redis sqlalchemy
psycopg2-binary pydantic python-dotenv python-multipart passlib bcrypt cryptography
pyjwt python-jose supabase requests langchain-community langchain-core
langchain-google-genai langgraph tavily-python ddgs duckduckgo-search
```

4. Use `uv run --directory <temp>/backend --no-sync --offline --cache-dir <temp>/uv-cache python -B -` for targeted fixture checks. For the import check, patch the process environment to only fixture values (`DATABASE_URL=sqlite:///:memory:`, loopback `REDIS_URL`, dummy `TAVILY_API_KEY`, `PYTHON_DOTENV_DISABLED=1`) and patch `socket.socket.connect` to raise `OSError`. Import `app.main.app` and call `app.openapi()` without starting its lifespan. Import and schema generation exited 0 with FastAPI 0.169.1, Starlette 1.11.2 and LangGraph 1.3.6. The backend reported Redis unavailable under isolation. SF-003 reproduced in the schema with duplicate-operation warning and DELETE responses `204` and `422`. Request dispatch is still a Phase 5 check. A separate synthetic password hash/verify round trip exited 0 with passlib 1.9.6 and bcrypt 5.1.0.
5. A uv source check found all 12 explicit backend environment names and all three frontend names in the examples. It caught an incorrect commented token expiry during drafting. Corrected it to 1440 minutes and reran successfully. `git check-ignore -q frontend/.env.local` and `git check-ignore -q backend/.env` confirmed both real filenames remain ignored. `git diff --check` passed.

### Next session

Wait for explicit Phase 4 approval. Run the resume checks and start with analysis request validation and error mapping in `backend/app/api/endpoints.py`. Map current branches for blank and invalid queries, ticker resolution failures and model output parsing, then use synthetic clients/providers to reproduce failures without exercising live services. Confirm intended quota, key lifetime and JSON export behavior before changing SF-005 or SF-009. Keep SF-003 queued for Phase 5, SF-015 for Phase 6 and the untested deployment/build checks for Phase 10.

## Session 5 handoff

### Changes and decisions

- `backend/app/api/endpoints.py` and new `backend/app/services/analysis.py` handle invalid requests, Gemini text blocks, provider errors and sentiment. `backend/app/services/finance.py` shares the chart conversion path. Invalid scores default to 50. Failed regeneration with an unusable response leaves the old report intact.
- `backend/app/services/cache.py` removes the retired per-user counter helpers. Existing Redis data was left in place. `backend/app/api/user_keys.py` trims keys, rejects blank ones and stops purge if key removal fails. All current resolved keys are BYOK or admin. A future shared non-admin key would require a specific quota decision.
- Under `frontend/app/(app)/`, changed `agent/AgentClient.tsx`, `reports/[id]/ReportClient.tsx`, `dashboard/DashboardClient.tsx` and `settings/page.tsx` for the confirmed business rules. Invalid keys can be replaced from the agent prompt after a regeneration error. A failed archive request shows an error instead of creating an empty download. New `frontend/lib/archive.ts` releases the download URL and limits profile fields.
- `frontend/lib/auth.ts` and `frontend/components/layout/app-navbar.tsx` share key cleanup with the settings sign-out path. The client requests key deletion while authenticated, with a 10-second timeout. If that request fails, it still attempts sign-out and warns that the saved key may remain. Purge requires successful key cleanup before report deletion. Provider errors never erase the key. The same Supabase account may have multiple active sessions sharing a key.
- Added `backend/test_analysis.py` and updated this tracker. No deleted files, commits, pushes, deployments, dependency changes or live data operations.

### Verification

- Before edits, an isolated uv probe reproduced a whitespace query reaching the model, empty Markdown and score 103 reaching commit, valid block-form tickers and timeouts mapping to 400, a database error invoking the key deletion mock, and a failed conversion mislabeling USD as INR.
- From `backend/`, `uv run --project /tmp/signal-forge-phase3.Vg83uw/backend --no-sync --offline --cache-dir /tmp/signal-forge-phase3.Vg83uw/uv-cache python -B -m unittest -v test_analysis` passed all **9 tests**. This uses the temporary Phase 3 dependencies with current repository code. If unavailable, rebuild the isolated toolchain per Session 4. Existing Pydantic and LangChain deprecation warnings were emitted. Additional inline mocked checks passed for fresh chart conversions, search tool fallback, logout and successful purge.
- Copied tracked and untracked frontend TS/TSX, CSS, MJS and tsconfig sources into the isolated frontend. `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/frontend exec tsc --noEmit --incremental false --pretty false` exited 0. Inline `pnpm exec node --experimental-vm-modules --input-type=module` with mock Supabase, fetch and DOM verified both export sizes, failed requests, user mismatch, key exclusion, download URL cleanup and sign-out ordering on success, HTTP failure and offline failure. No hosted services or browser sessions were exercised.
- Source checks confirmed no active unload deletion or daily counter calls. `git diff --check` passed. The existing shared report cache issue SF-001 remains a high-priority risk. Past cached or saved reports were not rewritten.

### Next session

Wait for explicit Phase 5 approval. Read this tracker, inspect Git status, compare HEAD with `bd7551a` and check the Session 5 paths for edits. Start with SF-001 in `backend/app/api/endpoints.py` using two synthetic owners and currencies with the same ticker. Reproduce cache-hit ownership, history and regeneration behavior in an isolated database and fake cache before changing keys or invalidation. Include purge and deletion behavior. Then revisit SF-003 with isolated request dispatch. Public API changes still require approval. Keep SF-015 for Phase 6 and live/browser verification for the appropriate later phases.

## Session 6 handoff

### Changes and decisions

- `backend/app/api/endpoints.py` validates a Redis freshness marker against the owner's SQL report and requested currency. On a miss, the handler flushes and validates the result before commit, then publishes the marker. A failed database write rolls back. List and detail render converted chart copies. Individual deletion invalidates the owner's marker after commit.
- `backend/app/services/cache.py` uses a versioned owner/ticker key and handles Redis availability errors. `backend/app/api/user_keys.py` collects the purged owner's ticker keys and invalidates them after SQL commit. Legacy keys expire on their existing TTL. No existing cache was cleared. Each marker hit adds an owner-scoped SQL lookup and avoids a new model run. Measure the lookup in Phase 9.
- `backend/app/api/reports.py` retains paginated GET and manual POST at `/api/reports/`. Removed only the shadowed GET/DELETE detail functions. The approved schema change describes existing runtime dispatch, including the JSON deletion result with `status` and `id`. Review generated-client compatibility before deployment.
- Added `backend/test_reports.py` with six targeted API tests. Updated this tracker. No files deleted, migrations, live data operations, commits, pushes or deployments.

### Verification and remaining risks

- Before editing, the isolated probe reproduced SF-001, SF-003, SF-021 and SF-022. The post-edit tests exercised the mounted FastAPI app through TestClient with dependency overrides, synthetic identities, in-memory SQLite, simulated Redis and mocked providers. Startup was skipped and network connections blocked.
- From `backend/`, `uv run --project /tmp/signal-forge-phase3.Vg83uw/backend --no-sync --offline --cache-dir /tmp/signal-forge-phase3.Vg83uw/uv-cache python -B -m unittest -v test_reports test_analysis` passed **15 tests** (6 report and 9 analysis). Existing Pydantic and LangChain deprecation warnings remain. Use the Session 4 setup if the temporary project is gone. `git diff --check` passed.
- Live PostgreSQL, Redis, Supabase, browser behavior and overlapping multi-worker requests remain unverified. No attempt was made to reconstruct previously converted chart data. Phase 7 should cover concurrent generation and session transitions. Phase 8 should revisit isolation with real auth fixtures.

### Next session

Wait for explicit Phase 6 approval. Read the tracker, inspect Git status and compare HEAD with `181f618` and the paths above. Start SF-004 in `frontend/app/(app)/dashboard/DashboardClient.tsx::handleDelete`. Reproduce a failed DELETE, missing session and network failure with mocks before editing. Confirm successful deletion removes the right card and that failures keep the archive consistent. Then address SF-015 and the remaining responsive and interaction checks, preserving the current design. Stop at the Phase 6 checkpoint or boundary.

## Session 7 handoff

### Changes and decisions

- `frontend/app/(app)/dashboard/DashboardClient.tsx` waits for server acknowledgement before removing a card. Disables the button while that ID is pending, preserves cards on errors, distinguishes an empty search from an empty archive and exposes a retry when the archive load fails.
- `frontend/app/auth/signin/page.tsx` reports OAuth callback and initiation failures. `frontend/app/auth/layout.tsx` and `frontend/app/auth/signup/page.tsx` keep forms reachable on short screens and stack signup fields at narrow widths.
- `frontend/app/(app)/agent/AgentClient.tsx` keeps request failure messages visible after loading and handles expired sessions in the research and BYOK flows. It clears the pending progress or navigation timer when unmounted. `frontend/components/ByokModal.tsx` allows vertical scrolling and labels the dialog and key input.
- `frontend/app/(app)/reports/[id]/ReportClient.tsx` separates load failure from a missing report, waits for chart data before selecting a timeframe, resets to 3M after a successful regeneration, and reports clipboard failure. Report actions wrap and hidden PDF content is excluded from focus and accessibility navigation. `frontend/components/stock-chart.tsx` fits wrapped timeframe controls above the chart.
- `frontend/app/(app)/layout.tsx`, `frontend/context/sidebar-context.tsx`, `frontend/components/layout/app-navbar.tsx` and `frontend/components/layout/latent-sidebar.tsx` retain saved pin preferences and apply the offset only at desktop widths with a hover-capable pointer. An explicit open/close control handles compact navigation. `frontend/app/(app)/settings/page.tsx` lays out profile fields side by side on wider screens. Updated this tracker. No files added or deleted.

### Verification and limits

- Before edits, a Node fixture executed the original dashboard handler and observed removal on missing session, HTTP 500, connection failure and success. The browser baseline confirmed the wrong chart timeframe after HTTP 500 and BYOK clipping at 320 × 260. The sidebar issue was confirmed by the unconditional offset in source.
- Copied current tracked frontend sources into the Session 4 isolated tree and ran `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/frontend exec tsc --noEmit --incremental false --pretty false`. After correcting a misspelled sidebar state setter, it exited 0. `git diff --check` passed.
- Booted the isolated Next dev tree on 127.0.0.1:3696 with fixture Supabase and fallback fonts. Headless Brave used Playwright installed in `/tmp/signal-forge-phase3.Vg83uw/browser-check` and intercepted the API with synthetic records. `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/browser-check exec node verify.cjs` exited 0. Verified archive load retry and filtering, per-card delete failure and success, narrow navigation, report failure, chart retry, short BYOK submission, agent 429 feedback, OAuth failure recovery, signup scroll, and JSON and PDF downloads. The PDF downloaded with fallback fonts after the fixture blocked remote CSS. PDF page content and font fidelity were not inspected.
- Browser checks used 1440 × 900 desktop, 720 × 450 (equivalent CSS width and height for a 200% zoom check), 320 × 400 mobile and 320 × 260 short viewports. Native browser zoom, live successful OAuth/MFA, external providers and physical devices were outside the fixture pass. The temporary dev server was stopped. No production build, live data, commit or deployment.

### Next session

Wait for explicit Phase 7 approval. Read the tracker, inspect Git status and compare HEAD with `fb9a4f3`. Start with concurrent analysis/regeneration and cache invalidation from SF-001 and SF-022. Check overlapping requests, session changes, key status across tabs and stale responses with isolated fixtures. Keep general performance optimization and hosted checks in their planned phases.

## Session 8 handoff

### Concurrent analysis

- SF-027 extends SF-001/022. Added `backend/app/services/pending_analysis.py` and `PendingAnalysis` in `backend/app/models.py`. The existing startup create_all creates one new table, `pending_analyses`. It stores request order, owner, start and excluded tickers, never prompts, reports or keys. SQL coordinates workers even without Redis. Owner locks cover short changes only, never provider calls. Purge removes pending rows, deletion and newer generation exclude the affected ticker on older requests. Cleanup runs on completion and failure. A subsequent request from the owner reclaims rows over a day old.
- Updated `backend/app/api/{endpoints,user_keys}.py` for generation, OpenAPI 409, deletion and purge. Cache hits do not supersede active generation. Kept the 43,200 second marker and SQL validation. No daily counter applies under the approved SF-009 rules. `backend/test_analysis.py` isolates SQL coordination in mock-only cases. `backend/test_reports.py` exercises actual coordination, final commit failure, marker reuse, conflicts and unrelated requests.
- From backend, `uv run --project /tmp/signal-forge-phase3.Vg83uw/backend --no-sync --offline --cache-dir /tmp/signal-forge-phase3.Vg83uw/uv-cache python -B -m unittest -v test_reports test_analysis.AnalysisTests` passed 14 tests using in-memory SQLite and fake providers/Redis. Existing LangChain and Pydantic warnings remain. Phase 10 must check PostgreSQL row locks and table creation permissions, concurrent workers, Redis and production settings before rollout. Redis writes remain after SQL commit. An out-of-order marker can cause a miss, and cannot supply report content.
- After expanding the race tests, ran the same uv command with `-m unittest -v test_reports.ReportTests`. All 11 report tests passed, including simultaneous cache misses with Redis unavailable, a newer failed regeneration, empty purge, successful delete, independent requests and a cache hit during regeneration. The seven AnalysisTests had already passed with the same implementation. TTL validation asserts the setex argument, without waiting 12 hours.

### Browser state and verification

- `frontend/context/user-context.tsx` gates protected views on the active identity, rejects stale user/MFA responses and handles session refresh failures. `frontend/context/sidebar-context.tsx` syncs the pin between tabs while keeping the compact viewport override. Motion and density remain in memory because there are no active setter consumers.
- Added `frontend/lib/workspace-events.ts`. BroadcastChannel carries owner-scoped invalidations, never keys, tokens or report content. In `frontend/app/(app)/`, updated `agent/AgentClient.tsx` for key rechecks, modal input reset and canceled navigation, `reports/[id]/ReportClient.tsx` for action cancellation and 409 recovery, `dashboard/DashboardClient.tsx` for archive invalidation and SF-031, and `settings/page.tsx` for purge notifications and preserving unsaved edits. `frontend/lib/auth.ts` and `frontend/components/layout/app-navbar.tsx` isolate legacy flag removal from logout success.
- Copied current frontend sources including untracked TS into the isolated Session 4 tree. `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/frontend exec tsc --noEmit --incremental false --pretty false` passed with the real source before browser fixtures and after the final dashboard change.
- Ran isolated Next dev on 127.0.0.1:3696 with temporary Supabase/session and font fixtures. `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/browser-check exec node phase7.cjs` passed in headless Brave after correcting the fixture to put both tabs on the same account. Checked delayed user refresh, account change, sign-out, key save/purge, pin sync, 409 feedback and navigating away before analysis completed. With the same prefix, `archive7.cjs` passed creation, deletion, purge, currency reload, report conflict and denied storage checks. `delayed7.cjs baseline` reproduced a restored card, then `delayed7.cjs` passed after SF-031. Temporary server stopped.
- Browser fixtures use synthetic records and intercepted API calls. Live auth/MFA, background tab suspension, PostgreSQL and real Redis remain regression checks. Browsers without BroadcastChannel refresh archive content on the next load. Key status also refreshes on focus. Review new table visibility and permissions in Phase 8, and the additional short transactions in Phase 9. No files deleted, cache flushes, live operations, dependency changes, builds, commits or deployments. `git diff --check` passed.

### Next session

Wait for explicit Phase 8 approval. Read this tracker, inspect the tree including the two new Phase 7 source files and compare HEAD against `00ac1ff`. Start with SF-002 in `backend/app/main.py::lifespan`. Capture startup success and failure logs with synthetic Redis connection details, verify the exposure and remove sensitive output. Continue the Phase 8 roadmap including SF-011 without opening retained binary data. Stop for approval before Phase 9.

## Render startup repair

| ID | Severity | Status | Finding and fix |
| --- | --- | --- | --- |
| SF-032 | High | Verified | Render crashed before binding its port because SQLAlchemy selected Psycopg 3, which was missing from the hosting environment. Reproduced with SQLAlchemy 2.1.10 and synthetic plain and explicit Psycopg 3 PostgreSQL URLs. `backend/app/db.py` now selects the packaged Psycopg 2 driver for both URL forms and preserves connection parameters through SQLAlchemy's URL object. Local verification covered all three PostgreSQL schemes and SQLite. |

The current Render service uses Uvicorn and the existing deployment dependency manifest already includes `psycopg2-binary`. No deployment settings, environment values, dependencies or Phase 7 changes were modified. Render's actual database connection and lifespan remain deployment checks.

From `backend/`, ran a synthetic startup probe with `uv run --project /tmp/signal-forge-phase3.Vg83uw/backend --no-sync --offline --cache-dir /tmp/signal-forge-phase3.Vg83uw/uv-cache python -B`. In separate processes for `postgresql`, `postgresql+psycopg`, `postgresql+psycopg2` and `sqlite`, Uvicorn loaded `app.main:app` and an in-process request to `/health` returned 200. The probe checked the database URL fields, percent-encoded credentials and SSL options, and ran `SELECT 1` on in-memory SQLite. External connections were blocked and lifespan was skipped. `git diff --check` passed.

## Session 9 handoff

### Changes and decisions

- SF-002/033 removed sensitive values from Redis startup, authentication and provider diagnostics in `backend/app/main.py`, `auth_utils.py`, `api/endpoints.py`, `agent/tools.py` and `services/{encryption,finance,gemini_resolver,supabase_client}.py`. Market tool failures now return generic messages. Review historical Redis logs privately. Rotate exposed credentials if present.
- SF-035/039 updated `backend/app/api/auth.py` and documented the approved 503 in OpenAPI. SF-036 scopes the admin key to full configured addresses. The user's Gmail format informed the decision to drop bare-name matching. Comma-separated addresses still work. Supabase MFA enforcement on API calls is deferred by user direction (SF-034).
- SF-037/038 changed `frontend/app/auth/callback/route.ts`, `frontend/app/auth/signin/page.tsx` and `frontend/context/user-context.tsx` for same-origin redirects, MFA failure handling and restoration ordering. Added `backend/test_security.py` and updated this tracker. No deletions or deployment actions.

### Verification and limits

- From backend, ran selected methods of `uv run --project /tmp/signal-forge-phase3.Vg83uw/backend --no-sync --offline --cache-dir /tmp/signal-forge-phase3.Vg83uw/uv-cache python -B -m unittest -v test_security.SecurityTests` in four groups. All seven passed. Covered both Redis log paths, CORS allowlist and denied origin, Supabase and stock provider failures, password routes, admin key resolution, report JWT checks and owner-bound encrypted key storage, status and deletion. Existing LangChain and Pydantic warnings remain. Same prefix with `test_reports.ReportTests.test_same_ticker_isolated_by_owner_and_currency test_reports.ReportTests.test_delete_and_purge_invalidate_only_current_owner` passed both tests.
- Current source copy passed `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/frontend exec tsc --noEmit --incremental false --pretty false`. A temporary Node harness using the same pnpm prefix transpiled the callback with mocked cookies and session exchange. Nine redirect cases passed. Next dev on localhost port 3698 with synthetic Supabase, intercepted API and fallback fonts passed `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/browser-check exec node phase8.cjs` in headless Brave. Verified failed assurance and missing factor information, retry, MFA before restoration and JSON export including a saved memo and profile while excluding key material, bearer token and deletion flag. Dev server stopped. `git diff --check` passed.
- Verification used synthetic data. Hosted JWT/MFA, CORS configuration, historical logs, grants and RLS remain unverified. The encrypted key is still stored in Supabase user metadata, which may reach sessions. Keep it excluded from exports. SF-011 preserves both tracked data artifacts pending an authorized retention decision. For SF-040, consult [Supabase RLS guidance](https://supabase.com/docs/guides/database/postgres/row-level-security). For deferred SF-034, see [Supabase MFA enforcement](https://supabase.com/docs/guides/auth/auth-mfa).

### Next session

Wait for Phase 9 approval. Read this file, inspect the working tree including `backend/test_security.py` and compare HEAD with `93597dd`. Start with `backend/app/api/endpoints.py::analyze_company`. Measure event-loop responsiveness during synthetic ticker and chart delays and count SF-027 SQL transactions on hits and misses. Review resource cleanup and SF-016 within Phase 9. Stop before Phase 10.

## Session 10 handoff

### Changes and decisions

- `backend/app/api/endpoints.py` runs synchronous analysis stages sequentially in FastAPI workers around the async agent call. `backend/app/services/gemini_resolver.py` provides the key owner snapshot. `backend/app/services/pending_analysis.py` reuses the successful cache read for cleanup. Registration still precedes external calls so a purge can cancel unresolved work. SF-027 ordering, failures, owner isolation and Redis outage tests passed.
- Archive and chart reads release SQL before external lookups. `backend/app/services/finance.py` reuses successful rates within one archive response. It and `backend/app/agent/tools.py` use a shared Alpaca timeout chosen for this phase. The existing Tavily SDK replaces the deprecated wrapper, keeps advanced depth and three results, closes per call and falls back to DuckDuckGo. Removed the old warning filter. `backend/app/main.py` and `backend/app/services/cache.py` close Redis clients on exit, including interrupted startup or shutdown. Extended `backend/test_reports.py` and `backend/test_security.py`.
- `frontend/app/(app)/reports/[id]/ReportClient.tsx` creates print content and imports PDF libraries only on demand. It cancels export delays, ignores abandoned capture results and clears clipboard feedback timers. `frontend/components/stock-chart.tsx` disables animation for print only. `frontend/app/auth/{signin,signup}/page.tsx` and `frontend/app/(app)/settings/page.tsx` clean up redirect and refresh timers. User, sidebar, navbar, workspace channel and agent event subscriptions already have cleanup. Updated this tracker. No deletions, dependency changes, commits or deployment.

### Verification and limits

- From backend, used `uv run --project /tmp/signal-forge-phase3.Vg83uw/backend --no-sync --offline --cache-dir /tmp/signal-forge-phase3.Vg83uw/uv-cache python -B`. Inline probes used HTTPX ASGITransport, SQLite event counters, a real ORM user, fake Redis and delayed providers. SF-041 records single-run maximum scheduling gaps, not production latency. SELECT counts fell from 6/3/6 to 5/2/5 on miss/hit/force. The agent, ticker and chart phases run outside SQL transactions. A three-report fixture checked conversion calls and connection checkouts. The interrupted lifespan fixture verified both Redis close calls.
- With that prefix, `-m unittest -v test_reports.ReportTests test_analysis.AnalysisTests test_security.SecurityTests.test_redis_startup_does_not_log_credentials test_security.SecurityTests.test_interrupted_lifespan_closes_both_redis_clients test_security.SecurityTests.test_news_client_closes_on_success_and_fallback test_security.SecurityTests.test_admin_key_requires_full_address` passed 24 tests. A separate `-m unittest -v test_security.SecurityTests.test_provider_errors_remain_private` passed after setting Alpaca timeouts. Tavily transport comparison used synthetic data. Initial incomplete mocks hit blocked DNS. Mocking the HTTP session verified the real SDK request options and output. Existing langchain-community (DuckDuckGo) and Pydantic deprecation warnings remain.
- `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/frontend exec tsc --noEmit --incremental false --pretty false` passed with current sources. In the temporary Next dev tree with fake accounts, fallback fonts and intercepted API calls on 127.0.0.1:3699, `pnpm --dir /tmp/signal-forge-phase3.Vg83uw/browser-check exec node phase9.cjs` and the same command with `timers9.cjs` passed. A 90-point chart and 12-section report verified timeframe selection, two downloads, cleanup and navigation during export. Timer checks covered clipboard, profile save, leaving sign-in early and normal signup/sign-in redirects. Server stopped. `git diff --check` passed.
- The browser measured mounted elements, not heap size. PDF contents and hosted font fidelity remain unchecked. In-progress image capture may finish after navigation, with its result discarded. Real PostgreSQL contention, worker saturation, live providers and hosted Redis require separate verification.

### Next session

Wait for Phase 10 approval. Read the tracker, inspect status and compare HEAD to `471194f`. Reconcile outstanding SF-011/034/040, the Render startup check, hosted verification limits and remaining warnings before making a readiness assessment. Refresh the temporary source copies to replace fixtures before type checking or building. Confirm explicit full-suite and production-build scope under project rules. Use isolated regression data and preserve the existing prohibition on linting and deployments.
