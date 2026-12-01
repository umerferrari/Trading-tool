# Consolidated completion plan — Ferrari Quant Desk

Baseline: 68 audit findings, 32 implemented, 31 partial, 5 open, as recorded in the updated remediation register. All 36 outstanding findings must retain their existing status until their acceptance criteria are demonstrated. This plan is not a claim of 100% completion.

## Acceptance matrix: all 31 partial findings

| ID | Remaining work | Required evidence / dependency |
|---|---|---|
| MD-01 | Reconcile independent identical perpetual instrument reference data, price type and UTC buckets | Authorized TradingView CSV and comparison report; do not substitute different price types |
| MD-02 | Measure event-to-receipt and receipt-to-render separately, including reconnect and stale states | Instrumented real browser traces and documented clock uncertainty |
| MD-03 | Preserve same-block ambiguity and refuse fabricated ordering | Conflicting-identity and ambiguous-range regression; authoritative ordering only if exchange supplies it |
| MD-08 | Add bounded durable raw event archive with retention, coverage and explicit gap reporting | Replay and truncation tests; host storage capacity and independent coverage evidence |
| MD-09 | Record latency distributions, replay separation, receipt/render delay and clock limitations | Real feed measurements under load; no unsupported exchange-to-screen claim |
| UX-03 | Refine hierarchy across all seven workspaces | Desktop/tablet/mobile screenshot review and task walkthroughs |
| UX-04 | Reduce diagnostic density and make research details progressively disclosed | Task-based usability review with representative users |
| UX-05 | Keyboard, focus order, contrast and screen-reader checks | Automated axe plus manual assistive-technology testing |
| UX-06 | Consistent loading, stale, unavailable, recovery and error presentation | Fixture and actual browser state transitions |
| UX-07 | Responsive readable tables, cards and keyboard scroll regions | 390, 768, 1440 px plus zoom/text enlargement, manual table semantics |
| UX-08 | Consolidate repeated caveats and distinguish data/strategy/portfolio states | Copy review with no lost safety information |
| UX-11 | Define and apply spacing, typography, color, control and state tokens | Component inventory, visual comparison, automated contrast checks |
| UX-12 | Review every research workspace including empty, unavailable and populated states | Captured representative screenshots and manual review |
| CH-08 | Bind overlays to committed position or explicitly hypothetical watch setup, test level geometry and switching | Unit and browser tests for entry/stop/target, market changes, stale state and offscreen levels |
| CH-10 | Avoid unchanged drawing and aggregation, preserve chart correctness | Render counters, profile, visual regression |
| TR-01 | Deliver fresh, market-bound prospective model observations with feature explanations and eligibility gates | Actual worker output and independently validated model before any model-authorized paper entries |
| TR-02 | Implement and validate symmetric short paper accounting, costs and risk controls | Separate signed-direction test cases, replay and prospective validation; no exchange order path |
| TR-04 | Restore historical observations and cross-run setup lifecycle without duplicate detections | Reload, expiry, retention and multi-tab tests |
| TR-05 | Distinguish observed close movement from executable, cost-aware hypothetical outcomes | Reproducible replay with fee/depth/latency assumptions; no fabricated fills |
| TR-10 | Explain each decision with feature values, rule thresholds, risk gates and model limitations | Reason and numerical consistency tests; no implied causal model explanation |
| PF-02 | Skip unchanged analytics chart redraw, minimize hidden work | Render counts and live browser profiling |
| PF-04 | Incremental stream indices and bounded aggregation | Multi-market duplicate/gap/replay correctness and stress tests |
| PF-07 | Define and verify device/feed performance budgets | Documented test machine, load, long tasks and duration; sustained measurements |
| BE-02 | Deliver current and expired ML status reliably | Local real-data acceptance already passed; authorized persistent host required for public continuous delivery |
| BE-04 | Consistent versioned state and explicit separation of browser and backend virtual ledgers | API contract, restart, stale and reconciliation tests; no silent merging of balances |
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
