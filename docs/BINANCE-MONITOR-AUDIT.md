# Binance/Telegram monitor — baseline audit (2026-12-02)

Baseline main commit: 29d5af2b9105d591ea52a6f3aca298c9c606da81. Scope is a targeted source review, not a complete repository audit or independent certification. Direct clone failed because the execution environment cannot resolve github.com; connector file access works. Reviewed README, AUDIT-REMEDIATION register, FIVE-OPEN-ACCEPTANCE protocol, advanced-research CI, host_preflight, forward_protocol, testnet_execution, continuous, background_paper, market_history, research_server, market.mjs, deployment unit, gitignore and research dependencies (some source reviewed by excerpts/inventory only). Existing test results and deployed status not independently rerun.

| Severity | Finding | Disposition |
|---|---|---|
| P0 release blocker | No independently verified strategy edge (TR-09, BE-06); 95% coverage in forward protocol is not 95% win rate. | Preserve paper-only mode; no green/execute signals, no fabricated confidence. New scanner is watchlist research only. |
| P0 release blocker | No authorized continuously running host (BE-01); Pages is browser-bound and Actions schedules are not real time. | Existing Linux host preferred; actual host uptime and reboot/restore acceptance required. No paid service provisioned. |
| P0 release blocker | Independent security review and signed testnet acceptance remain open (BE-07/08). Existing testnet module is Hyperliquid-only. | No wallet API, order route, mainnet or testnet execution in new monitor. |
| P1 | Existing history/feed, paper worker and browser are Hyperliquid-specific. | Isolate Binance USD-M adapter rather than silently mix venues; no dashboard migration until explicit integration tests. |
| P1 | Binance routed WS endpoint required after 2026 migration. | Use /market stream for klines; validate freshness, interval, closed-candle continuity; reconnect and backfill. |
| P1 | Telegram destination and delivery not configured. | Local environment credentials, durable dedupe, no token in Git/logs. No paid broadcast. Live acceptance requires owner-created bot and chat. |
| P1 | Exchange rules, cost/funding, quote/fill risk and strategy evidence are not validated for Binance. | Illustrative risk plans only; do not place orders or claim exact executable sizing. |
| P2 | Existing frontend, price parity, accessibility and archived retention have partial acceptance in prior register. | Preserve functionality; full inventory, full suite and independent cross-venue/live QA remain required. |

Architecture decision: additive monitor on a separate branch, not a wholesale replacement. WebSocket for closed 15m/1h data and live event updates; bounded REST initialization/recovery. Telegram only for explicitly unvalidated watchlist events. SQLite durable dedupe, no order endpoints. For a $20 paper account, 1% planned risk is illustrative; fees, slippage, funding and minimum order size can make a setup unviable. No promise of profitability or maximum realized loss.

Release gates: exact-source CI and existing regressions; valid real Binance stream + reconnect/gap recovery; actual Telegram delivery and ambiguous-send recovery; independently validated strategy, cost model and security; owner-authorized continuously running host with sustained uptime and restart evidence. No production sign-off until gates pass.

References: https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams ; https://core.telegram.org/bots/api ; https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
