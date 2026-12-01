# Consolidated completion plan — Ferrari Quant Desk

Baseline: 68 audit findings, 48 implemented, 15 partial, 5 open, as recorded in the updated remediation register. All 20 outstanding findings must retain their existing status until their acceptance criteria are demonstrated. This plan is not a claim of 100% completion.

## Acceptance matrix: all 15 partial findings

| ID | Remaining work | Required evidence / dependency |
|---|---|---|
| MD-01 | Reconcile independent identical perpetual instrument reference data, price type and UTC buckets | Authorized TradingView CSV and comparison report; do not substitute different price types |
| MD-08 | Add bounded durable raw event archive with retention, coverage and explicit gap reporting | Replay and truncation tests; host storage capacity and independent coverage evidence |
| UX-03 | Refine hierarchy across all seven workspaces | Desktop/tablet/mobile screenshot review and task walkthroughs |
| UX-04 | Reduce diagnostic density and make research details progressively disclosed | Task-based usability review with representative users |
| UX-05 | Keyboard, focus order, contrast and screen-reader checks | Automated axe plus manual assistive-technology testing |
| TR-01 | Deliver fresh, market-bound prospective model observations with feature explanations and eligibility gates | Actual worker output and independently validated model before any model-authorized paper entries |
| TR-02 | Implement and validate symmetric short paper accounting, costs and risk controls | Separate signed-direction test cases, replay and prospective validation; no exchange order path |
| PF-07 | Define and verify device/feed performance budgets | Documented test machine, load, long tasks and duration; sustained measurements |
| BE-02 | Deliver current and expired ML status reliably | Local real-data acceptance already passed; authorized persistent host required for public continuous delivery |
| BE-09 | Monitor worker heartbeats, unavailable states and recovery | Hosted health checks and uptime evidence after authorized host provision |
| QA-02 | Compare actual deployed quotes with independent reference | Exchange REST/WS checks and authorized independent TradingView data |
| QA-03 | Maintain approved visual regression baselines per workspace and viewport | Deterministic fixture snapshots, reviewed image diffs and controlled baseline updates |
| QA-04 | Complete manual accessibility checks beyond axe | Keyboard and screen-reader review, zoom, text scaling and contrast evidence |
| QA-05 | Longer stability, deliberate disconnect and recovery | Unmocked bounded soak plus sustained observation on authorized host |
| QA-08 | Profile real desktop/mobile sessions under representative feed load | Recorded CPU/long tasks, rendering and memory evidence with explicit budgets |

## Five open requirements, separate release gates

| ID | Required external evidence |
|---|---|
| TR-09 | Independently validated prospective long/short edge after realistic costs; do not tune on the acceptance set |
| BE-01 | Authorized persistent host, storage and uptime; no paid subscription without explicit authorization |
| BE-06 | Sustained frozen-model predictions across sufficient market conditions, mature coverage and independent review |
| BE-07 | Independent security reviewer and evidence; automated scans alone are not independent |
| BE-08 | Dedicated authorized testnet account and reconciled signed testnet lifecycle, no real-money orders or secrets in source |

## Execution and release gates

1. Restore exact revision deployment: every main commit triggers Pages build; maintain mandatory predeployment tests and exact SHA acceptance. Do not disable security or acceptance gates.
2. Consolidated implementation: data integrity, UI, chart and performance changes; preserve existing user data and default paper-only policies.
3. Research and backend: validated read-only status, persistent frozen models, separate ledgers, no automatic promotion; use deterministic fixtures before real feed checks.
4. Run all Python/JavaScript suites, dependency/security regression, browser fixture, accessibility and responsive checks. Require successful latest head results before merging feature changes.
5. Verify exact deployed revision with unmocked public browser, live feed and backend smoke tests. Collect screenshots, latency, recovery and regression evidence. A previous revision's pass is not latest deployment acceptance.
6. Record per-ID acceptance evidence and blockers in AUDIT-REMEDIATION.md. Manual/independent/external acceptance remains incomplete until actually evidenced. No claims of guaranteed profit or 24/7 uptime without evidence.

Decisions: retain GitHub Pages for the static site and separate local workers; retain current paper-only defaults and no real order path. The release plan does not authorize hosting spend, live orders, or disclosure of testnet credentials.

PF-05 is implemented at source-level; large-ledger performance profiling remains under PF-07. The PR 15 exact deployed revision passed bounded E2E; new revisions must be independently verified.

Re-audit: MD-02, MD-03, MD-09, TR-10 and BE-04 meet functional acceptance, with actual PR 21 exact-release and worker evidence. Physical-device timing, independent reference, sustained model validation and hosted operations remain in their distinct acceptance rows. This does not certify production readiness.

PR 24 exact deployment and extended acceptance passed; UX-11 and UX-12 functional token/component documentation and research-state evidence meet local acceptance. Independent visual/accessibility gates remain open/partial under their distinct rows. PR 25 remains a candidate until exact checks pass.

UX-06, UX-08 and TR-04 source-level closure staged following PR 25 exact acceptance and PR 26 browser evidence. Manual visual/accessibility, independent reference, funding/strategy validation, physical performance, hosting and independent review remain separately tracked. PR 27 candidate requires complete CI and deployment acceptance.

PR 28 candidate stages CH-08, PF-02, TR-05 and UX-07 functional closures based on accepted PR 26/27 evidence. QA-03/04/08, TR-09 and external dependency gates remain independently tracked. Pinned visual baseline must pass exact candidate and pre-deployment tests; independent approval is not claimed.

PR 29 candidate stages CH-10 functional closure based on PR 28 visual regression and exact PR 27 deployment/profile. Actual authorized host, independent reference, physical/manual acceptance, prospective validation and security/testnet authorization remain outstanding. Local monitor/evidence packaging must pass candidate CI and does not establish uptime.

PR 30 candidate: durable optional existing-host public trade archive and exact decimal reference reconciliation. MD-08, MD-01/QA-02 remain partial until independent coverage and authorized reference evidence exist. No persistent host provisioned.

PR 30 also stages real Chromium keyboard-only task walkthrough evidence at desktop/mobile sizes. Representative-user and screen-reader acceptance remain distinct, not inferred from automated test success.

Host archive verification candidate adds exact public REST/WS overlap evidence and closed database integrity. The target 55/68 does not waive independent/manual/host acceptance. TR-02 browser directional lifecycle evidence and MD-08 archive implementation will be evaluated against existing acceptance criteria following exact PR30 and follow-on checks.
