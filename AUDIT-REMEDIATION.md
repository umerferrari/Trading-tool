# Ferrari Quant Desk 2.0-alpha.4 — audit remediation register

Baseline: ae3b38011d95b8ba9c09635e2e7e581f83c2e485. This is an incremental remediation candidate, not production acceptance. `Implemented` means source changed and applicable local tests pass; it does not imply real-world validation. `Partial` means some work done, further checks or features remain. `Open` means outstanding. External blockers are not waived. No real-money execution introduced.

Official references: [Hyperliquid subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions), [info endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint), [tick/lot sizes](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/tick-and-lot-size), [Lightweight Charts real-time updates](https://tradingview.github.io/lightweight-charts/examples/data/realtime-updates). Trade identity is (block time, coin, tid), not tid alone. TID is not assumed to order same-block trades. allMids can fall back to last trade for empty books. REST/WS overlap compares matched trade IDs; it does not establish independent venue/TradingView parity. Candle history requests are bounded and gaps are explicit. The displayed event-to-receipt latency depends on browser clock accuracy.

| ID | Status | Evidence / remaining gate |
|---|---|---|
| MD-01 | Partial | Verified REST/WS overlap comparison now includes trade size and side in addition to price; authorized independent TradingView reference remains outstanding. |
| MD-02 | Partial | Browser queue-to-quote DOM update timing instrumented, with fixture acceptance. Actual display paint, clock calibration and prolonged live timing acceptance remain. |
| MD-03 | Partial | PR 15 passed regression and browser gates; ambiguous same-block quotes now expose a range with null single value and receipt timestamp. Conflicting identity faults latch. Authoritative within-block ordering remains unavailable. |
| MD-04 | Implemented | composite trade dedupe key; fixture regression |
| MD-05 | Implemented | 120 closed candles per market REST initialization; deployed E2E confirmed 5/5 history sources. No guarantee of complete future windows. |
| MD-06 | Implemented | preserve candle history on reconnect and merge backfill, clear live quotes |
| MD-07 | Implemented | entire malformed book rejected; fixture regression |
| MD-08 | Partial | bounded retained tape increased to 2,000; still not a complete flow archive |
| MD-09 | Partial | Bounded post-subscription event-to-receipt median rolling p95 measurements 385, 623, 589 and 308 ms. Separate browser queue-to-DOM diagnostic; not exchange-to-screen latency. |
| MD-10 | Implemented | Metadata validates exact market szDecimals and displays permitted perpetual order-price precision. Actual mark/mid observations are not rounded into order ticks. Unit and remote browser fixture tests passed. |
| UX-01 | Implemented | seven distinct workspaces with hidden inactive sections |
| UX-02 | Implemented | workspace switches replace anchor scroll |
| UX-03 | Partial | Overview hierarchy revised; fixture screenshots captured and automated scans passed. Independent manual visual review and dense-table/mobile usability remain. |
| UX-04 | Partial | partitioned diagnostics; usability research pending |
| UX-05 | Partial | Keyboard skip navigation, reduced-motion styles, focusable table regions and automated accessibility checks passed; manual screen-reader and accessibility acceptance remain. |
| UX-06 | Partial | Quote age, exchange versus receipt time, disconnect and integrity-fault messaging verified; other loading and error states still require review. |
| UX-07 | Partial | Mobile opportunity records now stack with field labels; zero page-level overflow in fixture scans. Other wide tables retain focusable scrolling. |
| UX-08 | Partial | separated research from overview; copy review pending |
| UX-09 | Implemented | Sortable five-market watchlist; remote fixture selection/sorting and deployed five-market controls passed. |
| UX-10 | Implemented | Three optional overview panels can be hidden; local preferences saved, mandatory price/chart/opportunities retained and full Markets workspace accessible. Remote browser fixture passed; deployed reload check staged. |
| UX-11 | Partial | refined common CSS; full design system missing |
| UX-12 | Partial | Scheduled research now uses structured cards; all research workspaces still require visual acceptance. |
| CH-01 | Implemented | Pinned self-hosted TradingView Lightweight Charts v5.0.9 with license/attribution and canvas fallback; real deployed browser checks passed. |
| CH-02 | Implemented | price and UTC time axes |
| CH-03 | Implemented | Canvas crosshair and OHLC/volume detail; remote browser chart controls and professional chart acceptance passed. Manual interaction checks remain. |
| CH-04 | Implemented | Pan/zoom/reset controls; fixture and live browser controls passed. |
| CH-05 | Implemented | 1m, 5m and 15m complete UTC-aligned aggregation, gap and partial-bucket tests; bounded to retained history |
| CH-06 | Implemented | volume bars |
| CH-07 | Implemented | time-proportional x coordinates preserve gaps |
| CH-08 | Partial | Committed paper position levels override hypothetical watch levels, with threshold and labeling regression tests passed. Exhaustive visual geometry/interaction checks remain. |
| CH-09 | Implemented | DPR-aware canvas; remote browser chart rendering passed; other canvases remain outside scope. |
| CH-10 | Partial | Unchanged book, heat, network, filter and flow draws skipped with input cache and regression coverage; profiling and chart aggregation optimization remain. |
| TR-01 | Partial | Fresh market-matched ML shadow candidate displayed in opportunity workspace; no model-authorized entries. |
| TR-02 | Partial | Separate prospective long/short evaluation and directional research gates implemented; browser paper execution remains long-only, no validated short edge. |
| TR-03 | Implemented | eligibility includes paused/halt, global feed, positions, candle, cash and loss gates |
| TR-04 | Partial | Prior-session pending observations recovered from complete retained candles; reload/export acceptance passed. Cross-run active setup continuity and full archive retention remain. |
| TR-05 | Partial | First valid observed outcome retained across reload and revised/missing history; real browser fixture recovery/export passed. Not cost-adjusted fills, stop/target results or verified edge. |
| TR-06 | Implemented | Optional experimental paper policy computes cost-adjusted loss/target thresholds at entry and persists them; baseline remains selectable; fixture and threshold exit regression passed. No real order path. |
| TR-07 | Implemented | Adaptive paper policy scales closed-minute volatility, bounded risk threshold and 2x target; frozen per-position parameters and malformed checkpoint rejection tested. No claim of profitability or guaranteed exit price. |
| TR-08 | Implemented | Optional adaptive paper mode requires aligned complete closed 5m and 15m trends. Missing history blocks setup; directional context and eligibility tests passed. No validated edge. |
| TR-09 | Open | independently established strategy edge; no such claim |
| TR-10 | Partial | PR 15 verified actual evaluated heuristic market and portfolio gates, observed values, thresholds and first blocker in browser and unit tests. Model-specific explanation remains outstanding; no causal explanation claim. |
| PF-01 | Implemented | incremental table cells in ui.mjs and paper-view.mjs |
| PF-02 | Partial | Unchanged diagnostic canvas drawing skipped and hidden panels not drawn. Regression and browser suite passed; sustained performance evidence remains. |
| PF-03 | Implemented | Paper tick and analytics are separated; bounded Web Worker request queue and fallback; local regression tests pass. |
| PF-04 | Partial | Batch per-market trade sorting/trimming and composite deduplication verified; cached retained-window flow and single-pass heatmap. Full stream indexing remains. |
| PF-05 | Implemented | Shared immutable existing records, isolated mutable containers, unchanged-state detection before serialization, and validated atomic IndexedDB commit on changes. Three focused tests and browser regression passed. Large-ledger performance budgets tracked separately under PF-07. |
| PF-06 | Implemented | Asynchronous IndexedDB checkpoint commits under document Web Lock; legacy migration, committed-write recovery, reload halt and second-tab protection passed in remote fixture. Browser storage remains local and can be evicted. |
| PF-07 | Partial | Fixture navigation/long-task evidence collected; no long tasks observed in that capture. No prolonged production budget acceptance. |
| PF-08 | Implemented | Web Worker analytics with bounded coalescing, stale-result invalidation, timeout and fallback; four focused local tests. |
| BE-01 | Open | always-on host not provisioned |
| BE-02 | Partial | Live BTC 1m worker prediction, frozen restart, resolved outcome and loopback browser bridge passed in run 46504038511. Public Pages does not host the worker. |
| BE-03 | Implemented | Five-market scheduled report generation and selector; real BTC candidate training passed, gates not passed; explicit unavailable report supported. |
| BE-04 | Partial | Local read-only combined backend research and paper state API verified; separate virtual ledgers, no unified execution state. |
| BE-05 | Implemented | Independent local sampled-mid paper process verified on actual public feed; persisted ticks advanced after browser closure, restart paused, stop unavailable. Always-on hosting separately open under BE-01. |
| BE-06 | Open | Actual bounded live worker demonstrated one resolved prospective outcome, zero missed windows and one current pending prediction. Sustained independent validation is still absent; no promotion. |
| BE-07 | Open | independent security audit |
| BE-08 | Open | authorized actual testnet execution |
| BE-09 | Partial | Local worker heartbeat age and unavailable-state health CLI, tests pass; no hosted monitor or uptime measurements. |
| BE-10 | Implemented | Stopped-worker checksum bundle and frozen model/ledger identity restore tested with real fitted XGBoost/LightGBM fixture models and prospective continuity. Actual hosted disaster recovery remains untested (BE-01). |
| QA-01 | Implemented | PR 15 actual public browser and exact deployed production revision 9b8c9384d11fb6d367de5030c5a51fd1b89a3e5f passed; subsequent revision requires own acceptance. |
| QA-02 | Partial | Exchange overlap comparison and actual public browser passed; independent TradingView reference not available. |
| QA-03 | Partial | Fixture screenshots captured and archived; no maintained approved visual regression baseline or confirmed manual visual acceptance. |
| QA-04 | Partial | Automated axe gate reported zero serious/critical findings and no document overflow; manual keyboard, screen-reader and accessibility acceptance remain. |
| QA-05 | Partial | PR 15 bounded live soak: 60/60 healthy samples, no recorded page errors or long tasks; prolonged stability and uptime acceptance remain. |
| QA-06 | Implemented | Predeployment fixture and axe gate passed; prior release actually deployed and tested. |
| QA-07 | Implemented | Release stamp and exact expected commit verified on live run 46499781091; newer revision requires its own acceptance. |
| QA-08 | Partial | Browser fixture screenshot and performance evidence collected; sustained device/live profiling still required. |

## Verification

Local: 75 Python + 60 Node tests passed (135 total), Python and JS compilation. Live HTTP/exchange requests failed DNS resolution, browser test blocked by missing Playwright Chromium binary. npm registry lookup failed DNS, so no new chart library introduced. No claim of simultaneous price equality, observed performance gains, current deployment, profitability or independent security assurance. Remote Pages workflow must pass predeploy fixture tests, then exact release stamp, live browser and REST acceptance. If remote browser gate fails, prior public deployment remains unchanged.

## Alpha 2 verification

Local 75 Python + 68 JavaScript = 143 passing tests. New unit cases verify OHLCV aggregation, incomplete bucket rejection, retained time windows, gap-aware hover, latency filtering, setup lifecycle and expiry. Browser smoke and deployed-site test scripts include new chart and watchlist controls. Bundled Playwright Chromium is unavailable; system Chromium launched but navigation to loopback failed with ERR_BLOCKED_BY_ADMINISTRATOR. npm registry DNS still fails EAI_AGAIN; retained custom canvas is not Lightweight Charts. Public website and exchange REST DNS requests still fail. No external acceptance, real TradingView parity, independently validated strategy edge, continuous hosting or independent audit established.

## Alpha 3 verification

Scope: integrity failure handling, worker-based analytics, five-market historical research, and QA evidence tooling. Audit implementation totals: 20 implemented, 25 partial, 23 open (68). These are source-level remediation statuses, not independent acceptance scores.

- Local regression: **76 Python and 75 Node tests passed (151 total)**. Python compilation and all `.mjs` syntax checks passed. Standalone Python self-test passed.
- Conflicting duplicate identities suppress the last-trade quote and block new paper positions. REST/WS mismatch latches the same fault; reconnect clears current feed state. Same-block different prices show a range, not a claimed last trade. No exchange or TradingView equality claim.
- Analytics worker supports latest-only coalescing, invalidation, bounded timeout, and synchronous fallback. Unit tests cover queue, failure, disconnection, and parity. Browser performance improvement is not measured.
- Public research workflow emits separate per-market files with independent unavailable states; UI validates market provenance, cancels superseded requests, and presents historical metrics. It is not continuous inference or a trading signal.
- Live endpoint checks (`python verify_live.py --website --expected-commit 17e5699550b1b5933f83cf7c3ddf485a68154c6e`) failed for public mids, closed candles, and website with DNS resolution error. Local browser fixture could not launch because Playwright Chromium headless shell is missing. Package registry check timed out.
- Browser evidence and per-market research workflow are source changes only until remote CI executes. Deployment, actual feed accuracy, latency budgets, visual acceptance, and sustained real-market validation are NOT confirmed. No hosting provision, wallet access, or live orders.

## Alpha 4 verification

- Source-level totals: 20 implemented, 27 partial, 21 open (68). No external gate closed.
- 79 Python + 80 Node tests passed (159 total); compilation and JS syntax passed. New tests cover prospective observation boundaries, missing/duplicate candle rejection, journal event deduplication, worker heartbeat, SQLite online backup/restore and per-fill risk recheck.
- Async IndexedDB archive preserves retained runs independently of paper storage; export includes current and previous retained runs. Browser storage eviction, write errors, bounded retention, and loss of unresolved observations across reload remain limitations. The observation calculation is descriptive, not a realized or simulated trading return.
- Operations commands: `python operations.py health data/continuous/status.json`, `python operations.py backup data/continuous/ledger.sqlite3 backups/ledger.sqlite3`, `python operations.py restore backups/ledger.sqlite3 recovered/ledger.sqlite3 --sha256 <backup checksum>`. Create destination directories first. Restore to a new path, never overwrite a running database. Candidate model files and configuration need separate protected backups and verification.
- Live REST/website requests failed with temporary DNS resolution errors; Playwright browser acceptance blocked by missing Chromium headless executable. Remote deployment, actual price reconciliation, independent audit, always-on backend and real testnet acceptance are not verified.

## December 1, 2026 — remote acceptance update

- Prior deployed revision `cf720fa6f343fe01994be1157508c8408957db45`: [actual live E2E PASS](https://github.com/umerferrari/Trading-tool/actions/runs/46499781091/job/142134306062), exact stamp, real public mids/books/candles/trade tape, REST/WS overlap, chart controls, paper controls, exports and reconnect. Scope is tested controls, not every possible behavior.
- [All four workflows for CSP correction](https://github.com/umerferrari/Trading-tool/actions/runs/46504038511) passed. [Continuous live test](https://github.com/umerferrari/Trading-tool/actions/runs/46504038511/job/142149385501): one genuinely prospective BTC 1m outcome resolved; frozen model restart, timestamps, host protection and browser status bridge verified. No automatic promotion. 169 regression tests passed on the preceding accepted codebase. Correction merged as `41af1b33e8d88bfc819d814b5ca5bbb3923e0a44`; exact post-merge live verification is pending at this document revision.
- Professional chart package and full fixture browser/axe gate verified in [run 46499412592](https://github.com/umerferrari/Trading-tool/actions/runs/46499412592). 21 workspace/viewport screenshots, zero automated violations in the collected report, zero document-level overflow, 24 incomplete manual checks. Dense tables and vertical scrolling remain; no full WCAG conformance claim.
- Reference CSV utility: use an authorized TradingView export with exact symbol HYPERLIQUID:BTCUSDC.P, matching interval, time/close columns and explicit timezone or Unix timestamps. Bounded comparison windows, no interpolation, strict missing/duplicate rejection. Example: `python price_reference_csv.py --symbol HYPERLIQUID:BTCUSDC.P --interval 1m --csv reference.csv --output reconciliation.json`. Reference provenance cannot be verified by the CSV parser alone. New unit cases and post-merge acceptance are staged for CI, not declared passed here.
- Critical gates remain: independent TradingView comparison, sustained validated long/short edge (candidate research gates failed), 24/7 persistent host, manual accessibility checks, independent security audit and authorized testnet signed order lifecycle. No mainnet orders or paid services authorized or provisioned.

## Remediation 5 — December 1, 2026

- PR #4 all four workflow suites passed and merged as `3a40692d7dd0deda6a588c1dcfe330578c52196d`. The CSV comparison still requires independently sourced TradingView reference data.
- PR #5 merged as `c7a902f7f2c8b57f2ded8f785d7ee4ed5830830c`. [Remote browser and unit evidence](https://github.com/umerferrari/Trading-tool/actions/runs/46589093273): 91 JavaScript tests and 29 basic Python tests passed; [62 advanced Python tests passed](https://github.com/umerferrari/Trading-tool/actions/runs/46589093339), total 182 distinct tests. Browser fixture and 21-scan automated accessibility/overflow gate passed; [security regression](https://github.com/umerferrari/Trading-tool/actions/runs/46589093284) passed. Snapshot evidence is artifact 15458417661. No claim of independent audit or full accessibility certification.
- Added quote metadata validation (official Hyperliquid meta/tick rules), cached retained-trade aggregation, overview panel preferences and mobile opportunity layout. The rolling cache is incremental only when the retained array is unchanged. No new strategy approval or real orders.
- Current source-level register: 25 implemented, 30 partial, 13 open (68). MD-10 and UX-10 move to implemented, and UX-07 retains its partial status; remaining subgates stay explicit. Post-merge live E2E and bounded 60-second soak are staged in this QA-only branch; not yet accepted at this document revision.
- External requirements remain unchanged: persistent host and authorization, independent audit, authorized signed testnet acceptance, independent TradingView data, sustained prospective validation. No paid service or mainnet execution provisioned.

## Adaptive paper remediation — December 1, 2026

- [PR 6 live acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46589572950/job/142443790737): exact prior deployed revision, 60/60 healthy feed samples, zero recorded long tasks/page errors, saved layout recovery, actual public browser and read-only testnet checks passed. All retained event-to-receipt p95 median 23604.5 ms; replay and clock offsets may influence measurement. Not a sustained production uptime or latency guarantee.
- [PR 7 browser regression](https://github.com/umerferrari/Trading-tool/actions/runs/46593698814): async IndexedDB migration and halt/reload recovery passed; merged as da7d1f6da957acda5db69e3d63a88c87ce913ab3.
- [PR 8 browser and unit evidence](https://github.com/umerferrari/Trading-tool/actions/runs/46594391720): 99 JS and 91 Python regression tests passed across basic and advanced workflows (190 unique); remote fixture and serious/critical accessibility and overflow gates passed. [Advanced research](https://github.com/umerferrari/Trading-tool/actions/runs/46594391674), [security regression](https://github.com/umerferrari/Trading-tool/actions/runs/46594391713) passed. Merged as 316c9964c32b629e18eb5e87d756bb5231575725. Source-level statuses: 29 implemented, 31 partial, 8 open. Implementation is not independent production acceptance.
- Baseline paper policy remains default; optional adaptive policy uses closed-candle volatility and aligned timeframes, with frozen entry thresholds, no real execution. Neither policy has validated strategy edge. Post-merge public E2E still requires exact-deployment evidence.
- Remaining external gates: independently supplied TradingView reference, authorized persistent hosting, independent security audit, authorized signed testnet execution, sustained prospective research. No paid services or live financial orders provisioned.

## Background paper remediation — December 1, 2026

- [PR 9 exact-deployment acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46594670201/job/142460722966) passed: 60/60 healthy samples, 385 ms median rolling p95 post-subscription event-to-receipt latency, no recorded long tasks or runtime errors. Scope is bounded, not sustained uptime.
- [PR 10](https://github.com/umerferrari/Trading-tool/pull/10) merged as `cf1f29e14b132b1bcb9e24fbede9a2fe7f7cf29d`. [Offline/browser suite](https://github.com/umerferrari/Trading-tool/actions/runs/46598746684), [advanced suite](https://github.com/umerferrari/Trading-tool/actions/runs/46598746462), [security regression](https://github.com/umerferrari/Trading-tool/actions/runs/46598746475) and [release acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46598746574) succeeded. 102 JavaScript + 96 distinct Python regression tests = 198.
- [Actual background worker acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46598746574/job/142474339579) passed: ticks 3 before browser closure, 5 after, paused restart, unavailable when stopped, read-only API, no exchange orders. Independent sampled-mid simulated ledger is distinct from the browser depth-based ledger; no unified execution or real fills. Service is local and paused by default. GitHub Pages is not a backend host.
- Fresh market-matched shadow model probability shown locally, without permission to enter trades. Real-market research candidate did not pass strategy gates. No validated edge or sustained prospective results claimed.
- Source-level register: 30 implemented, 33 partial, 5 open (68). Scope-limited BE-05 local process accepted; TR-01 and BE-04 partial. Exact post-merge deployment verification of PR 10 still required; PR 10 public acceptance targeted its preceding deployed base. Independent security review, signed authorized testnet lifecycle, persistent authorized hosting, strategy validation, and independently sourced TradingView data remain outstanding. No real-money trading or paid resource provision.

## Recovery and research coverage update — December 1, 2026

- [PR 11 live E2E](https://github.com/umerferrari/Trading-tool/actions/runs/46603126059): 60/60 healthy samples, 623ms median rolling p95 post-subscription event-to-receipt, no recorded long tasks or runtime errors; local backend and continuous smoke passed. Scope is bounded, not always-on service.
- [PR 12 browser and offline regression](https://github.com/umerferrari/Trading-tool/actions/runs/46607708254) passed 204 regression tests across suites, prior-session archive reload/export and automated accessibility/overflow gate. Merged as edfe8017a53f873deedd70739e59d30b54eb171a. Archive observations remain research only.
- [PR 13 actual model recovery fixture](https://github.com/umerferrari/Trading-tool/actions/runs/46608205938/job/142506318832) passed, including frozen candidate artifacts, ledger recovery, lock and tamper checks. All three workflows passed; merged as c6a3e6945467ddf5e4e21143bd92f6fb75218516. 205 distinct regression tests on that verified revision.
- Source-level register: 31 implemented, 32 partial, 5 open. Prospective quality additions staged: count matured windows, missing predictions, expired unresolved and current pending separately, and generation delay. This does not demonstrate sustained coverage or profitability. New tests and exact post-merge public acceptance require CI before further claims.
- No actual exchange orders, paid resources, external security reviewer or always-on host provisioned. Independent TradingView reference and sustained strategy validation remain required.

## Consolidated acceptance update — December 1, 2026

- PR 14 merged as `9b8c9384d11fb6d367de5030c5a51fd1b89a3e5f` after all four workflows passed. [Offline/browser](https://github.com/umerferrari/Trading-tool/actions/runs/46624200127), [research](https://github.com/umerferrari/Trading-tool/actions/runs/46624200346), [security](https://github.com/umerferrari/Trading-tool/actions/runs/46624200173), [live acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46624200302). 116 JS plus 103 distinct Python regression cases = 219. Zero serious/critical axe findings and document overflow in fixture acceptance. No independent accessibility/security certification.
- [Actual public E2E](https://github.com/umerferrari/Trading-tool/actions/runs/46624200302/job/142561504457) targeted the preceding production revision; 60/60 healthy samples, median rolling p95 post-subscription event-to-receipt 589ms, zero recorded long tasks and page errors. Not the newly merged candidate's deployment evidence. Every main revision now triggers the gated Pages workflow.
- [Continuous ML smoke](https://github.com/umerferrari/Trading-tool/actions/runs/46624200302/job/142561503758): one resolved target, one current pending, zero missing/expired windows, generation-lag p95 42828ms. Bounded test only. [Backend process smoke](https://github.com/umerferrari/Trading-tool/actions/runs/46624200302/job/142561503980): ticks 2 to 4 after browser closure, paused restart, read-only status. Real-market candidate research gates failed. No model promotion or actual orders.
- Source-level register: 32 implemented, 31 partial, 5 open (68). PF-05 implementation gate satisfied; large-ledger performance still tracked. Candidate decision-evidence and ambiguous last quote changes staged for separate CI; no claim of their acceptance yet. No paid hosting or independent security review provisioned; authorized independent reference data, persistent host, sustained prospective validation and signed testnet lifecycle remain required.

## Decision evidence release handover — December 1, 2026

- [PR 15](https://github.com/umerferrari/Trading-tool/pull/15) merged as `b0491649feac60e8c8c816b2e76562059888dff0` after all four workflows succeeded. [Offline/browser](https://github.com/umerferrari/Trading-tool/actions/runs/46627155180), [advanced research](https://github.com/umerferrari/Trading-tool/actions/runs/46627155116), [security](https://github.com/umerferrari/Trading-tool/actions/runs/46627155712), [live acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46627155141). 121 JavaScript + 103 distinct Python = 224 passing regression cases. Automated serious/critical accessibility and document overflow findings zero. Screenshot capture is not manual visual acceptance.
- [Actual public acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46627155141/job/142571805321) verified the preceding deployed revision, 60/60 healthy samples and 308ms median rolling p95 post-subscription event-to-receipt latency, no recorded long tasks/page errors. [Continuous ML smoke](https://github.com/umerferrari/Trading-tool/actions/runs/46627155141/job/142571805606) passed with one resolved outcome, one current pending, zero missed/expired windows; generation lag p95 32317ms. [Background worker smoke](https://github.com/umerferrari/Trading-tool/actions/runs/46627155141/job/142571805759) passed: ticks 1 to 3 after browser closure, paused restart, stop unavailable. Actual candidate research gates still false. No sustained uptime, independently validated edge, or real orders claimed.
- Audit baseline 32 implemented, 31 partial, 5 open. Verified PR 15 closes specific subgates of MD-03/TR-10, not authoritative exchange ordering or ML explanation. Exact post-merge acceptance of `b0491649feac60e8c8c816b2e76562059888dff0` requested by this QA-only PR. Remaining external requirements unchanged: independent TradingView reference, authorized host, sustained prospective results, independent security reviewer and authorized testnet lifecycle. No new spending or real orders.

## Exact PR 15 production acceptance and next remediation

- Exact deployed revision `b0491649feac60e8c8c816b2e76562059888dff0`: [Pages deploy and external/browser checks](https://github.com/umerferrari/Trading-tool/actions/runs/46638373221) passed. [PR 16 live acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46638477792/job/142611122216) checked that exact SHA, actual browser E2E, 60/60 healthy samples, 372 ms median rolling p95 post-subscription event-to-receipt, zero recorded long tasks and runtime errors, and read-only testnet. This is a bounded observation, not exchange-to-screen latency or 24/7 uptime.
- [PR 16 continuous smoke](https://github.com/umerferrari/Trading-tool/actions/runs/46638477792/job/142611122434) resolved one prospective BTC outcome, one current pending, zero missing or expired windows, generation lag p95 54565 ms. [Background worker smoke](https://github.com/umerferrari/Trading-tool/actions/runs/46638477792/job/142611121930) passed, ticks 2 to 4 after browser closure, paused restart, stopped unavailable. No model promotion, strategy edge or signed orders.
- This candidate adds a shared immutable closed-candle cache, UTC minute invalidation, professional chart point conversion bypass on unchanged aggregation, and removal of arbitrary same-price same-block receipt timestamps. New regression cases are staged; CI and visual/profile acceptance are pending. MD-03, CH-10 and PF-02 remain partial; no external gate is closed. Status remains 32 implemented, 31 partial, 5 open.

## Chart-cache candidate and responsive visual review

- PR 17 merged as `aaf1e9bb8ac07bb923ceea8baf6c2dabcc430cc3`. [Offline/browser](https://github.com/umerferrari/Trading-tool/actions/runs/46650600141) passed 125 JavaScript and 29 basic Python tests; [advanced research](https://github.com/umerferrari/Trading-tool/actions/runs/46650600009) passed 74 Python tests, giving 228 distinct regression cases. [Security](https://github.com/umerferrari/Trading-tool/actions/runs/46650599985) and [live acceptance](https://github.com/umerferrari/Trading-tool/actions/runs/46650600005) passed. Initial cache hit assertion failure corrected and rerun, not waived. Actual chart performance profiling remains outstanding.
- Exact PR 16 deployed SHA `dc5823e65235bddc4445044b733d8da9f990ae71`: [Pages](https://github.com/umerferrari/Trading-tool/actions/runs/46650091187) and [live soak](https://github.com/umerferrari/Trading-tool/actions/runs/46650600005/job/142653418436) passed, 60/60 healthy feed samples, median rolling p95 313 ms event-to-receipt, no recorded long tasks or errors. Not 24/7 uptime. PR 17 exact deployment requires independent verification.
- Internal visual inspection of the initial visible layouts for seven workspaces at 1440, 768, 390 px from [artifact 15490112337](https://github.com/umerferrari/Trading-tool/actions/runs/46650091187/artifacts/15490112337) found mobile horizontal workspace navigation concealed some options, quote diagnostic density, and narrow paper tables without explicit scroll regions. Fixture evidence contained 21 scans with no reported violations or document overflow and 24 incomplete checks. This is not a full-page or assistive-technology certification.
- This candidate introduces a wrapping mobile workspace grid, collapsible quote diagnostics, and labeled keyboard-focusable paper-table regions; adds fixture assertions and updates live verification to expand diagnostics before reading them. Latest candidate tests and full visual/profile acceptance pending. UX-03/04/05/07/08/11/12, QA-03/04 and related performance gates remain partial. No status count change: 32 implemented, 31 partial, 5 open.
