# Signal Forge stabilization

## Checkpoint

Session 4 · **Phase 3 complete**. Awaiting explicit Phase 4 approval. The clean incoming working tree was at `e7be5570bde63073a55452d94d33c7fc02ccb0a2`. Phase 3 updated the dependency documentation, added environment templates and established a temporary verification setup.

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
- **Research** — `/agent` checks key status, prompts for a Gemini key as needed and posts to `/api/analyze`. `backend/app/api/user_keys.py` and `services/{gemini_resolver,encryption,supabase_client}.py` handle admin fallback and Fernet-encrypted keys in Supabase user metadata. `api/endpoints.py` resolves the ticker via Gemini, checks Redis unless regenerating, then checks daily usage. `agent/graph.py` loops between Gemini 2.5 Flash and LangGraph tools for yfinance and Tavily. The handler parses score/Markdown, gets chart data, updates or inserts an owner/ticker report, increments usage and caches the response for 12 hours.
- **Archive and settings** — `/dashboard` lists, filters and deletes reports. `/reports/[id]` loads an owner-scoped report, changes chart timeframe, regenerates and exports PDF. `services/finance.py` handles history and currency conversion. `/settings` covers profile, currency, password, TOTP, JSON export and purge. Browser storage includes sidebar pin and key-presence flags. Supabase metadata, SQL reports and Redis counters/cache have separate lifetimes.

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
| SF-001 | High | Confirmed | `backend/app/api/endpoints.py::analyze_company` caches the full response, including the owner's row ID, under a ticker-only key. A hit bypasses owner-specific persistence and currency selection. `AgentClient.tsx` opens that ID, while `get_report` filters by owner. A second user can receive the wrong ID, report and currency, then encounter a 404. | Phases 5/7/8. Isolate owner-specific responses and preserve quota semantics. Test two synthetic owners, currencies, repeated requests, regeneration and invalidation without clearing existing caches. |
| SF-002 | High | Confirmed | `backend/app/main.py::lifespan` prints the full Redis URL on successful limiter initialization. Credential-bearing URLs would be written to logs. | Phase 8 with Phase 3 configuration review. Omit connection details and check captured logs with synthetic values on success and failure. |
| SF-003 | Medium | Confirmed | `backend/app/main.py` registers `api/endpoints.py` before `api/reports.py`. Both declare GET and DELETE `/api/reports/{report_id}`. Earlier handlers win dispatch. FastAPI's schema builder can overwrite their method entries with the later handlers. See Phase 2 evidence below. | Phase 5. Preserve runtime behavior and retain both collection variants. Align the schema with dispatch after approval for public schema changes and a local framework check. |
| SF-004 | Medium | Confirmed | `frontend/app/(app)/dashboard/DashboardClient.tsx::handleDelete` removes a row before checking the token, ignores HTTP status and never restores it on failure. UI and persisted archive can diverge. | Phases 6/7. Reconcile failed deletions. Check missing token, network failure, non-2xx and success using mocks. |
| SF-005 | Medium | Confirmed | `frontend/app/(app)/settings/page.tsx::handleExport` always writes an empty-archive message and includes all user metadata. No reports are fetched. `services/supabase_client.py` stores encrypted key material in that metadata. | Phases 4/8. Confirm intended export fields before editing. Check empty and populated archives and exclusion of private metadata using fixtures. |
| SF-006 | Medium | Verified | `backend/test_agent.py` imported the missing `app_graph` symbol, sent obsolete company/ticker fields and expected a report field. The script now uses the actual graph export, a typed message state and the final message from streamed agent updates. | Phase 2. Offline fake-graph verification passed. Live LangGraph/provider execution remains pending. |
| SF-007 | Low | Verified | `README.md` described Next.js 14 while `frontend/package.json` declares ^16.1.6. Updated the badge and stack table to Next.js 16. | Temporary pnpm resolution reported Next.js 16.5.3. The checked-in frontend version range is unchanged. |

### Pending decisions and blockers

| ID | Status | Scope and next evidence |
| --- | --- | --- |
| SF-009 | Pending | Phases 4/7. README describes BYOK bypassing daily limits. `analyze_company` exempts admin emails and checks three daily generations for other users on cache misses. `AgentClient.tsx` also attempts key deletion on unload. Clarify quota rules and intended key lifetime before changing either. |
| SF-010 | Verified | Phase 3. Frontend type-check, backend app import and API schema generation passed in disposable pnpm and uv projects. Setup and versions are below. These checks use freshly resolved compatible versions. The exact hosted packages, build and runtime services were not verified. |
| SF-011 | Pending | Phase 8. Phase 1 found no current checked-in text references to `backend/sql_app.db` or `dump.rdb`. Their Git addition history points to early auth and autosave work. Contents, ownership, retention and deployed use remain unknown. Both files were retained without opening them. |
| SF-015 | Confirmed | Low · Phase 6. The OAuth callback redirects failed exchanges to `/auth/signin?error=auth_code_error`, but the sign-in page only reads `mfa_required` and never displays the callback error. Keep the route and defer the user-facing message to the UI error-state review. |
| SF-016 | Confirmed | Low · Phase 4 or 9. The backend import emitted a LangChain deprecation warning for `TavilySearchResults` in `backend/app/agent/tools.py`. It still imports in the isolated environment. Characterize search input and results before changing integrations. |

### Phase 1 removals

| ID | Severity | Status | Evidence and implemented change |
| --- | --- | --- | --- |
| SF-008 | Low | Verified | Deleted `frontend/lib/use-agent.ts` and `frontend/lib/api.ts`. Only the superseded streaming hook called `saveReport`, and nothing consumed the hook. It targeted an unregistered stream endpoint. The agent page and report regeneration still use `/api/analyze`. |
| SF-012 | Low | Verified | Deleted `frontend/components/protected-route.tsx` and removed unused exports from `frontend/lib/auth.ts`. Nothing consumed the wrapper, which was the sole caller of `isAuthenticated`. The remaining active `getToken` implementation is byte-for-byte identical. |
| SF-013 | Low | Verified | Deleted `backend/routers/app.py`. The module had no imports or registration and depended on a missing top-level `database` module. The mounted `backend/app/api/auth.py` router is still registered at `/api/auth`. |
| SF-014 | Low | Verified | Deleted `frontend/public/{file,globe,window}.svg`. Source and documentation contained no references. The check covers repository consumers. Direct external requests to those static URLs could no longer resolve after deployment. |

## Roadmap and dependencies

- [x] **0 — Baseline.** Map code and flows, capture evidence and limitations, establish this checkpoint.
- [x] **1 — Dead code and legacy files.** Removed disconnected research and auth code plus orphaned assets. Retained the manual agent script for Phase 2 and deferred data retention to Phase 8.
- [x] **2 — References and routing.** Checked local navigation, callback, dynamic report routes, API paths and aliases. Repaired SF-006. Characterized SF-003 and deferred the public schema decision. Logged SF-015 for Phase 6.
- [x] **3 — Dependencies and configuration.** Resolved SF-007 and restored isolated checks for SF-010. Mapped dependency manifests and configuration variables, added blank templates, and preserved existing deployment manifests.
- [ ] **4 — Business logic.** Check query validation, ticker resolution, model response parsing, sentiment, regeneration, BYOK/limits, currency, export and error handling. Resolve SF-005/009 product questions first.
- [ ] **5 — API and data integrity.** Compare mounted contracts with callers, ownership, report persistence, transactions and read-time conversion writes. Establish isolated checks for SF-001/003 before cache changes.
- [ ] **6 — UI reliability.** Cover authentication, agent, archive, charts, settings, export, loading/error states and SF-004. Exercise desktop, mobile, short and zoomed viewports while preserving the design.
- [ ] **7 — State and persistence.** Check session transitions, local flags, preferences, concurrent requests, counters, TTLs and invalidation after regeneration/deletion/purge. Recheck SF-001/004/009. Offline-first sync is **Not Applicable** because no offline queue or service worker was identified. Network failure recovery remains in scope.
- [ ] **8 — Security and privacy.** Review auth boundaries, MFA, owner checks, key handling, metadata exports, logging, CORS and retained artifacts. Recheck SF-001/002/005/011 using synthetic data. Do not expose real secrets.
- [ ] **9 — Performance and resource use.** Examine synchronous work in async analysis, repeated report conversions/commits, provider calls, Redis lifecycle, subscriptions, timers and chart/PDF memory. Measure before optimizing.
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
