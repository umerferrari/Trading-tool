# Independent acceptance handoff — seven next gates

This is a reproducible checklist, **not a completed audit**. Record actual release SHA, browser/device, date, reviewer, pass/fail, evidence filenames and issue IDs. Do not publish user keys, credentials or personally identifying test data.

| Finding | Actual review task | Pass criterion |
|---|---|---|
| UX-03 | A representative desktop and mobile user finds the selected market, current quote, chart and candidate setups without help | Correct market/price type, stale status and virtual-only distinction understood; no task-blocking layout issues |
| UX-04 | Same user locates feed diagnostics, candidate decision evidence, paper history and model explanation, then returns to Overview | No hidden mandatory actions; no navigation trap; disclosure labels understood |
| UX-05 | Keyboard-only and assistive-technology test | Focus visible and unobscured; labels, status and table readings meaningful; no trap or unreachable control |
| QA-03 | Product-owner reviews pinned 21 baseline screenshots, 200% text and actual position overlay evidence | Written approval tied to exact baseline SHA; record any required corrections before approval |
| QA-04 | Physical Android TalkBack / desktop screen reader and real browser zoom at 200% | Complete price selection, workspace change, chart controls, paper start/pause/halt with understandable feedback; no critical issues |
| PF-07 | Representative actual desktop and mobile hardware running unmocked public feed; record model/browser/OS and duration | No repeated long task stalls or page overflow, data freshness and recovery within existing budgets; retain physical measurements |
| QA-08 | Same actual hardware session with profiler, memory and renderer timing | Measured load, CPU/memory and long-task evidence, clearly identify profiler/tool and physical hardware; no fabricated device metrics |

For QA-03 use PR30 artifact 15509127794 as developer evidence, not independent approval. Automated 22/22 keyboard tasks and 21/21 pixel comparisons do not establish user research or screen-reader certification. For paper tasks use a separate fresh browser profile; only virtual simulation, no wallet or orders. Do not ask for or share testnet private keys.

TradingView reference: obtain an authorized CSV export of standard closed candles for HYPERLIQUID:BTCUSDC.P, same interval and UTC opening timestamps, with provenance and display precision. Use the existing Health reference comparison. No other instrument or price type is a substitute. For host delivery, use the authorized always-on machine runbook; CI jobs are not hosting. Independent strategy and security review remain separate.
