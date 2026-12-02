# Milestone 55/68 — evidence intake, not pre-approved closures

Current accepted register: 48 implemented, 15 partial, 5 open. Target: seven additional closures while preserving every existing acceptance requirement. No claim of completion follows from this checklist alone. Use the latest exact deployed release SHA from release.json and preserve failed observations. Do not submit passwords, wallet secrets, private keys, identifying user information or confidential data.

## A. Independent price evidence — MD-01 and QA-02 (two findings)

- Open TradingView's exact HYPERLIQUID:BTCUSDC.P instrument, standard candles, not Heikin Ashi or another perpetual/spot pair. Choose 1m or 5m and UTC.
- Obtain a CSV export through an authorized TradingView interface, including 20–100 completed candles with opening time and close. Include a screenshot identifying the symbol, interval, price type, timezone and export source; remove account identifiers.
- Use Health > independent closed-candle reference comparison. Keep the original authorized CSV, exported JSON, actual comparison time and any differences. Verify the provenance and precision; do not alter prices or discard mismatches to get a pass. The actual last-trade vs closed-candle scope must be explicit; closed-candle comparison alone does not establish simultaneous last-price parity. Independent price-type and timestamp reconciliation, including a contemporaneous last-trade observation if required by the audit, remains necessary.

## B. Product-owner baseline review — QA-03 (one finding)

Review candidate artifact 15509473590 or the equivalent artifact of the current exact release, including all 21 workspace/viewport images, text enlargement and committed position overlays, and candidate/reference/diff evidence. Record approved SHA, review date, actual issues or corrections, and whether the reviewed visual baseline is approved. A requested change is a failed/pending approval until fixed and reviewed again. Automated comparison is not owner approval.

## C. Representative-user task test — UX-03 and UX-04 (two findings)

Ask representative desktop and mobile users, independent of the implementation, to perform the tasks without coaching: identify selected instrument and last/mid distinction; find chart and candidate setups; locate feed diagnostics, paper history and model evidence; return to Overview. Record actual task results, time, confusion and blockers; anonymized reviewer identifier, real browser/device, date and release SHA. A failed task remains failed until remedied and retested. No fabricated user research.

## D. Manual keyboard and assistive technology — UX-05 and QA-04 (two findings)

On actual supported devices, test a real desktop screen reader and Android TalkBack, 200% actual browser zoom/text scaling where supported, visible unobscured focus, headings, named controls, status announcements, data-table semantics, chart controls, and paper start/pause/halt on an isolated fresh browser profile. No orders or keys. Save actual task records, screenshots/recording if authorized, device/browser, assistive technology and version, exact SHA, and unresolved defects. Automation, viewport simulation, and axe are supporting evidence only.

## Evidence record template (one per task or review)

- Finding ID(s):
- Exact deployed SHA:
- Date/time and timezone:
- Reviewer role (owner / representative user / independent accessibility reviewer):
- Anonymized reviewer ID:
- Actual device, operating system, browser and version:
- Assistive technology and version (if applicable):
- Task or requirement tested:
- Actual observed outcome:
- Result: PASS / FAIL / BLOCKED
- Evidence filenames:
- Remaining issues and retest required:

Only count a finding when all of its original acceptance criteria are met. The four evidence groups are a path toward 55, not a guarantee. Separately retain actual persistent hosting, physical performance, sustained prospective strategy evidence, independent security review and signed authorized testnet gates. No spend, automatic promotion, or real-money orders.
