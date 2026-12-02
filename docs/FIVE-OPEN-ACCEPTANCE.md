# Five open findings — independent acceptance protocol

These are acceptance preparations, not closed findings. Freeze the tested source revision before each exercise. Preserve failed, incomplete and zero-signal results. No paid services, mainnet orders, automatic model promotion or disclosure of credentials.

| Finding | Internal work | Remaining acceptance |
|---|---|---|
| TR-09 | Fixed forward review, separated long/short outcomes, bounded shadow capture and exact replay | Independent validation of the preregistered strategy and labels, realistic costs/funding/fills and adequate directional outcomes; failed or absent edge remains open |
| BE-01 | Existing Linux user services, read-only host preflight and health monitor | Actual authorized persistent machine, boot/restart/backup checks, observed availability over the approved period |
| BE-06 | Frozen model/ledger snapshot and fixed forward protocol | Actual prospective observations over the full registered interval, sufficient market regimes and independent model/label review |
| BE-07 | Dependency advisories, safety regressions, durable journal, source-bound review scope | Independent qualified reviewer, actual evidence and remediation/retest of findings |
| BE-08 | Dedicated testnet-only signed lifecycle implementation, durable intent and acknowledgement, simulated regression | Authorized dedicated testnet account and signed actual order/query/cancel evidence, reconciled flat account; no real funds |

## TR-09 and BE-06: register once, observe, evaluate

On an authorized existing host with the frozen worker running, export the current candidate and ledger with prospective_review.py. Before any reviewed prediction window begins:

    python forward_protocol.py register data/review-start data/forward-plan.json --source-sha "$(git rev-parse HEAD)"

The fixed window begins at the next candle boundary and runs seven days. At least 95% of all expected windows must have matured resolved predictions. Each direction must satisfy the existing directional research gate (at least 100 qualifying observations, positive fixed-notional net estimate, drawdown at most 5%, positive block-bootstrap lower bound). Seven days is a minimum internal protocol, not sufficient evidence of all market regimes or independent edge. Register the plan digest with an independent reviewer before the start; retain it, the code and candidate digests and the original failed results. Do not restart the window to choose favorable results. Do not change model, threshold, cost assumptions or instrument.

After the full window, export a fresh consistent snapshot and run:

    python forward_protocol.py evaluate data/forward-plan.json data/review-end data/forward-result.json

The evaluator rejects changed frozen artifacts, invalid timing, premature labels and missing coverage; a completed window with zero signals is not strategy acceptance. A positive internal review gate is not authority to trade or promote. Independent reviewer must reconcile labels to separately acquired market evidence, evaluate execution assumptions and adverse periods, examine data leakage and selection bias, and explicitly approve or reject each requirement.

## BE-01: host preflight and observation

Use only an authorized existing Linux machine with the reviewed repository under ~/Trading-tool and the documented user services. Run:

    python host_preflight.py --output data/host-preflight.json

Preflight is read-only and reports the source SHA, matching unit files, enabled/active state, private data directory, disk availability and current loopback health. It requires paper paused. A fixture pass or point-in-time pass does not establish persistent hosting. Record host-owner authorization separately, restart/recovery, disk and backup/restore results and actual sustained monitor ledger. Do not expose the loopback dashboard or claim uptime from gaps.

## BE-07: independent reviewer scope

Provide the independent reviewer the exact Git revision, dependencies and lock constraints, CI links, deployed revision and relevant sanitized evidence. Require review of:
- supply chain and CI permissions, dependency and action integrity, release provenance, Pages caching and deployment races;
- browser injection/CSP, input and imported evidence validation, data retention bounds, malformed public feeds, WebSocket reconnect and resource exhaustion;
- loopback binding, local service permissions, filesystem paths, symlinks, atomic writes, private data, backups and restore;
- paper-only defaults, explicit testnet-only endpoint, private-key handling, order caps, unique client IDs, ambiguous responses, duplicate submission prevention, canceled/flat reconciliation;
- frozen model integrity, prediction freshness, no automatic promotion, risk controls and misleading acceptance or price claims.

Reviewer must provide date, scope, exact SHA, methodology, evidence, severity, reproducible finding, owner, fix and retest result. Do not include private keys, access tokens, personal account identifiers or confidential data in review artifacts. Automated checks and self-review are supporting evidence only.

## BE-08: signed testnet lifecycle

Review requirements-testnet.txt and testnet_execution.py on a dedicated authorized Linux testnet-only machine. Use only simulated tokens in a dedicated initially flat test account. Enter the key through the local hidden prompt only. Never copy it into chat, Git, CI, environment logs or a public artifact. Follow the existing explicit confirmation and price/notional constraints. Do not retry placement after ambiguous response; reconcile the original client order ID. If filled or status is uncertain, stop and reconcile manually; do not claim success. Retain the private local journal, timestamp, confirmed testnet endpoint, exchange receipt and canceled/flat state. Share only a sanitized review with a qualified reviewer. No account has been authorized or exercised by this preparation.

## Status rule

Each open finding remains open until its actual required evidence passes independent review where specified. The repository cannot independently certify its own security or strategy. No code-only status promotion.
