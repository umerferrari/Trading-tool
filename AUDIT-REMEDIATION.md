# Ferrari Quant Desk 2.0-alpha.4 — audit remediation register

Baseline: ae3b38011d95b8ba9c09635e2e7e581f83c2e485. This is an incremental remediation candidate, not production acceptance. `Implemented` means source changed and applicable local tests pass; it does not imply real-world validation. `Partial` means some work done, further checks or features remain. `Open` means outstanding. External blockers are not waived. No real-money execution introduced.

Official references: [Hyperliquid subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions), [info endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint), [tick/lot sizes](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/tick-and-lot-size), [Lightweight Charts real-time updates](https://tradingview.github.io/lightweight-charts/examples/data/realtime-updates). Trade identity is (block time, coin, tid), not tid alone. TID is not assumed to order same-block trades. allMids can fall back to last trade for empty books. REST/WS overlap compares matched trade IDs; it does not establish independent venue/TradingView parity. Candle history requests are bounded and gaps are explicit. The displayed event-to-receipt latency depends on browser clock accuracy.

| ID | Status | Evidence / remaining gate |
|---|---|---|
| MD-01 | Partial | REST/WS matched trade identities; conflicts now latch an integrity fault and block paper entries. Independent timestamp-aligned TradingView comparison remains. |
| MD-02 | Partial | requestAnimationFrame coalesces quote updates; end-to-end latency not measured |
| MD-03 | Partial | Same-block conflicting prices display a range and no single last price; conflicting identity latches a fault. Authoritative within-block ordering remains unknown. |
| MD-04 | Implemented | composite trade dedupe key; fixture regression |
| MD-05 | Partial | 120 closed candles per market REST initialization; real network/CORS acceptance pending |
| MD-06 | Implemented | preserve candle history on reconnect and merge backfill, clear live quotes |
| MD-07 | Implemented | entire malformed book rejected; fixture regression |
| MD-08 | Partial | bounded retained tape increased to 2,000; still not a complete flow archive |
| MD-09 | Partial | selected-market retained-trade p50/p95 event-to-receipt; excludes negative clock offsets; real soak and exchange-to-screen measurements pending |
| MD-10 | Open | metadata-driven quote precision |
| UX-01 | Implemented | seven distinct workspaces with hidden inactive sections |
| UX-02 | Implemented | workspace switches replace anchor scroll |
| UX-03 | Partial | overview hierarchy and cards revised; visual QA pending |
| UX-04 | Partial | partitioned diagnostics; usability research pending |
| UX-05 | Partial | larger base text, labels and control targets; accessibility review pending |
| UX-06 | Partial | history and reconciliation loading states; comprehensive skeleton/error design pending |
| UX-07 | Partial | responsive workspace layout; wide tables still scroll |
| UX-08 | Partial | separated research from overview; copy review pending |
| UX-09 | Implemented | sortable five-market watchlist with market selection; local source and fixture test coverage; browser verification pending |
| UX-10 | Open | configurable layouts |
| UX-11 | Partial | refined common CSS; full design system missing |
| UX-12 | Partial | Scheduled research now uses structured cards; all research workspaces still require visual acceptance. |
| CH-01 | Open | mature chart package installation blocked by npm DNS; custom canvas retained |
| CH-02 | Implemented | price and UTC time axes |
| CH-03 | Implemented | gap-aware crosshair and OHLC/volume detail, source plus fixture controls; browser verification pending |
| CH-04 | Implemented | keyboard/button pan, zoom and reset within retained history; browser verification pending |
| CH-05 | Implemented | 1m, 5m and 15m complete UTC-aligned aggregation, gap and partial-bucket tests; bounded to retained history |
| CH-06 | Implemented | volume bars |
| CH-07 | Implemented | time-proportional x coordinates preserve gaps |
| CH-08 | Partial | paper-setup entry/stop/target overlays when within chart price range; browser QA pending |
| CH-09 | Implemented | DPR-aware chart canvas and ResizeObserver; other canvases remain unchanged; browser verification pending |
| CH-10 | Partial | candle redraw only when data changes; other visible charts remain periodic |
| TR-01 | Open | scanner heuristic, not ML |
| TR-02 | Open | short strategy not implemented |
| TR-03 | Implemented | eligibility includes paused/halt, global feed, positions, candle, cash and loss gates |
| TR-04 | Partial | Async IndexedDB archive stores up to 20 page runs and 250 transitions per run; browser persistence/restore acceptance and cross-run active setup recovery remain. |
| TR-05 | Partial | Observed five-complete-minute forward close relative to detection quote, gaps unresolved; local tests passed. Not a fill, cost-adjusted outcome, stop/target result or verified edge. Browser acceptance pending. |
| TR-06 | Open | fixed stop/target remains |
| TR-07 | Open | volatility-adjusted strategy |
| TR-08 | Open | multi-timeframe confirmation |
| TR-09 | Open | independently established strategy edge; no such claim |
| TR-10 | Partial | explicit portfolio rejection reasons; comprehensive feature explainability pending |
| PF-01 | Implemented | incremental table cells in ui.mjs and paper-view.mjs |
| PF-02 | Partial | hidden canvas redraws skipped, candle update key; full optimization pending |
| PF-03 | Implemented | Paper tick and analytics are separated; bounded Web Worker request queue and fallback; local regression tests pass. |
| PF-04 | Open | incremental rolling trade aggregation |
| PF-05 | Partial | skip inactive empty portfolio transactions and unchanged checkpoint writes; clone/serialize active state still occurs |
| PF-06 | Open | async persistence migration |
| PF-07 | Partial | Browser fixture captures navigation and long-task timings; no observed benchmark or acceptance budget yet. |
| PF-08 | Implemented | Web Worker analytics with bounded coalescing, stale-result invalidation, timeout and fallback; four focused local tests. |
| BE-01 | Open | always-on host not provisioned |
| BE-02 | Open | continuous backend-to-browser inference integration |
| BE-03 | Implemented | Scheduled report generation and UI selector cover BTC, ETH, SOL, HYPE and AVAX; remote generation and browser acceptance pending. |
| BE-04 | Open | unified backend and frontend state |
| BE-05 | Open | browser still must run for paper simulation |
| BE-06 | Open | sustained prospective real-market validation |
| BE-07 | Open | independent security audit |
| BE-08 | Open | authorized actual testnet execution |
| BE-09 | Partial | Local worker heartbeat age and unavailable-state health CLI, tests pass; no hosted monitor or uptime measurements. |
| BE-10 | Partial | SQLite online backup and checksum-verified restore to new file, local WAL fixture tests pass; candidate artifacts and host recovery drill remain. |
| QA-01 | Open | actual public release not verified |
| QA-02 | Partial | live browser test now requires matched exchange trades and history; actual run pending |
| QA-03 | Partial | Predeploy fixture collects desktop/mobile screenshots as CI artifacts; no screenshot baseline comparison or completed visual audit yet. |
| QA-04 | Open | accessibility audit |
| QA-05 | Open | prolonged live soak |
| QA-06 | Implemented | fixture browser test gate before Pages publication; run result pending |
| QA-07 | Implemented | release.json commit stamp and expected commit verification in external smoke; run result pending |
| QA-08 | Partial | Predeploy fixture captures navigation, DOM-node count and long tasks; runtime profiling remains unverified. |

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
