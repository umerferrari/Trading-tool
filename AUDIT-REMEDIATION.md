# Ferrari Quant Desk 2.0-alpha.1 — audit remediation register

Baseline: ae3b38011d95b8ba9c09635e2e7e581f83c2e485. This is an incremental remediation candidate, not production acceptance. `Implemented` means source changed and applicable local tests pass; it does not imply real-world validation. `Partial` means some work done, further checks or features remain. `Open` means outstanding. External blockers are not waived. No real-money execution introduced.

Official references: [Hyperliquid subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions), [info endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint), [tick/lot sizes](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/tick-and-lot-size), [Lightweight Charts real-time updates](https://tradingview.github.io/lightweight-charts/examples/data/realtime-updates). Trade identity is (block time, coin, tid), not tid alone. TID is not assumed to order same-block trades. allMids can fall back to last trade for empty books. REST/WS overlap compares matched trade IDs; it does not establish independent venue/TradingView parity. Candle history requests are bounded and gaps are explicit. The displayed event-to-receipt latency depends on browser clock accuracy.

| ID | Status | Evidence / remaining gate |
|---|---|---|
| MD-01 | Partial | feed-integrity.mjs compares REST/WS by trade key; independent timestamp-aligned TradingView comparison remains |
| MD-02 | Partial | requestAnimationFrame coalesces quote updates; end-to-end latency not measured |
| MD-03 | Partial | ambiguous same-block prices flagged; authoritative within-block ordering not established |
| MD-04 | Implemented | composite trade dedupe key; fixture regression |
| MD-05 | Partial | 120 closed candles per market REST initialization; real network/CORS acceptance pending |
| MD-06 | Implemented | preserve candle history on reconnect and merge backfill, clear live quotes |
| MD-07 | Implemented | entire malformed book rejected; fixture regression |
| MD-08 | Partial | bounded retained tape increased to 2,000; still not a complete flow archive |
| MD-09 | Partial | selected trade event-to-receipt measurement, clock-dependent; p95 and soak missing |
| MD-10 | Open | metadata-driven quote precision |
| UX-01 | Implemented | seven distinct workspaces with hidden inactive sections |
| UX-02 | Implemented | workspace switches replace anchor scroll |
| UX-03 | Partial | overview hierarchy and cards revised; visual QA pending |
| UX-04 | Partial | partitioned diagnostics; usability research pending |
| UX-05 | Partial | larger base text, labels and control targets; accessibility review pending |
| UX-06 | Partial | history and reconciliation loading states; comprehensive skeleton/error design pending |
| UX-07 | Partial | responsive workspace layout; wide tables still scroll |
| UX-08 | Partial | separated research from overview; copy review pending |
| UX-09 | Open | dedicated sortable watchlist |
| UX-10 | Open | configurable layouts |
| UX-11 | Partial | refined common CSS; full design system missing |
| UX-12 | Open | structured model report visualization |
| CH-01 | Open | mature chart package installation blocked by npm DNS; custom canvas retained |
| CH-02 | Implemented | price and UTC time axes |
| CH-03 | Open | crosshair/OHLC hover |
| CH-04 | Open | zoom/pan |
| CH-05 | Open | multiple timeframes |
| CH-06 | Implemented | volume bars |
| CH-07 | Implemented | time-proportional x coordinates preserve gaps |
| CH-08 | Open | setup overlays |
| CH-09 | Open | DPR-aware sizing |
| CH-10 | Partial | candle redraw only when data changes; other visible charts remain periodic |
| TR-01 | Open | scanner heuristic, not ML |
| TR-02 | Open | short strategy not implemented |
| TR-03 | Implemented | eligibility includes paused/halt, global feed, positions, candle, cash and loss gates |
| TR-04 | Open | durable opportunity creation/expiry lifecycle |
| TR-05 | Open | opportunity performance ledger |
| TR-06 | Open | fixed stop/target remains |
| TR-07 | Open | volatility-adjusted strategy |
| TR-08 | Open | multi-timeframe confirmation |
| TR-09 | Open | independently established strategy edge; no such claim |
| TR-10 | Partial | explicit portfolio rejection reasons; comprehensive feature explainability pending |
| PF-01 | Implemented | incremental table cells in ui.mjs and paper-view.mjs |
| PF-02 | Partial | hidden canvas redraws skipped, candle update key; full optimization pending |
| PF-03 | Partial | paper tick separate timer; analytics throttled, worker separation pending |
| PF-04 | Open | incremental rolling trade aggregation |
| PF-05 | Partial | skip inactive empty portfolio transactions and unchanged checkpoint writes; clone/serialize active state still occurs |
| PF-06 | Open | async persistence migration |
| PF-07 | Open | measured performance budgets |
| PF-08 | Open | Web Worker analytics |
| BE-01 | Open | always-on host not provisioned |
| BE-02 | Open | continuous backend-to-browser inference integration |
| BE-03 | Open | scheduled reports remain BTC only |
| BE-04 | Open | unified backend and frontend state |
| BE-05 | Open | browser still must run for paper simulation |
| BE-06 | Open | sustained prospective real-market validation |
| BE-07 | Open | independent security audit |
| BE-08 | Open | authorized actual testnet execution |
| BE-09 | Open | operational uptime monitor |
| BE-10 | Open | disaster recovery acceptance |
| QA-01 | Open | actual public release not verified |
| QA-02 | Partial | live browser test now requires matched exchange trades and history; actual run pending |
| QA-03 | Open | screenshot regression suite |
| QA-04 | Open | accessibility audit |
| QA-05 | Open | prolonged live soak |
| QA-06 | Implemented | fixture browser test gate before Pages publication; run result pending |
| QA-07 | Implemented | release.json commit stamp and expected commit verification in external smoke; run result pending |
| QA-08 | Open | measured browser profiling |

## Verification

Local: 75 Python + 60 Node tests passed (135 total), Python and JS compilation. Live HTTP/exchange requests failed DNS resolution, browser test blocked by missing Playwright Chromium binary. npm registry lookup failed DNS, so no new chart library introduced. No claim of simultaneous price equality, observed performance gains, current deployment, profitability or independent security assurance. Remote Pages workflow must pass predeploy fixture tests, then exact release stamp, live browser and REST acceptance. If remote browser gate fails, prior public deployment remains unchanged.
