# Existing Linux host: zero additional service spend, paper-only

GitHub Pages cannot run a Python worker. These service definitions are **not** provisioned or a hosted uptime claim. Use an existing authorized Linux machine that can stay powered and online, with the repository checked out under ~/Trading-tool and a local .venv containing requirements-research.txt. Never expose the loopback research server publicly or use real-money credentials. The paper worker remains paused by default.

1. Review the checkout SHA and the three existing user service files, build the pinned chart bundle, install the Python environment, and run all offline tests. Ensure disk space and user-only data directory permissions.
2. Copy quant-continuous.service, quant-background-paper.service, quant-research-dashboard.service, quant-health-monitor.service and quant-health-monitor.timer from deploy/ to ~/.config/systemd/user/ only after reviewing paths. Run systemctl --user daemon-reload.
3. Start the three worker/dashboard services and monitor timer only on the authorized machine:
   ```
   systemctl --user enable --now quant-continuous.service quant-background-paper.service quant-research-dashboard.service quant-health-monitor.timer
   ```
   All remain local; monitor samples the sanitized loopback endpoint only. Confirm user services survive login changes only with the machine owner's approved configuration. Check journals and available disk regularly.
4. `python host_monitor.py summary` reports retained observed samples, missing gaps, evictions, stale monitor and current worker states. It does not infer uptime between observations. The default timer samples every 30 seconds with a 20,000 sample cap.
5. Export a consistent candidate and ledger snapshot without modifying the worker:
   ```
   python prospective_review.py export --root data/continuous --destination data/review-001
   python prospective_review.py verify data/review-001
   ```
   Files are bounded and digest-verified; the reviewed candidate ID, market, policy, timestamps and explanation linkage must reconcile. No independent provenance or label truth is implied. Share the package with an authorized independent reviewer, not with public services.
6. Exercise stopped-worker, restarted-worker and missing-data behavior; collect observed service logs, monitor history, backup/restore checks and actual hosted uptime evidence. CI smoke tests do not establish permanent hosting. BE-01, BE-02, BE-06, BE-07, BE-09 and QA-05 remain external acceptance gates. Do not expose a remote dashboard without separately authorized, reviewed authentication and network security.

The signed testnet exercise is separate, explicitly opt-in on a dedicated test account. No testnet key is needed for these services. Do not send private keys in chat or put them in Git, logs or CI artifacts.

Optional Node.js 22.13+ host trade archive (read-only, bounded 10,000 records and 16 MiB retained payload; disk pages/WAL overhead separate): review `quant-host-tape.service` and interpreter path before enabling it on an authorized existing machine. Test `node host_tape.mjs capture data/host-tape/trades.sqlite3 20 data/host-tape-sample.json`. A continuous process uses duration `0` and stops on SIGTERM. Export a retained run using `node host_tape.mjs export DB RUN output.json`. Retention evictions, missing terminal marker, malformed frames and disconnects are disclosed; no guarantee of complete exchange coverage. Monitor filesystem capacity and backup the SQLite database using the existing operations tool. No order endpoint or credentials.

After a bounded capture, run `node host_tape_verify.mjs data/host-tape/trades.sqlite3 data/host-tape-sample.json data/host-tape-overlap.json` immediately. It checks closed SQLite integrity, retained payload accounting, exact raw export equality and canonical public REST/WS trade overlap across five markets. It does not prove complete history, actual hosted uptime or TradingView reference parity.

Optional forward-only read-only scanner observation: `node shadow_scanner.mjs 180 data/shadow-sample.json`. It uses actual public WebSocket data and validated historical closed candles; two independent virtual desks with existing scanner rules. The 30–600 second duration is bounded; zero qualifying setups must be reported without forced entries. No independent strategy edge or continuous uptime claim.

On an authorized Linux desktop with the pinned Playwright browser installed, run `QA_HEADED=1 QA_SOAK_SAMPLES=600 python tests/live_soak.py` from the repository. This opens Chromium with actual public feed and records 10-minute observations, CDP timings and descendant OS RSS/PSS and lower-bound CPU-time metrics in qa-live-evidence/. It does not certify physical Android: the mobile-sized viewport is still desktop Chromium. Record exact release SHA, hardware/OS and independent reviewer/device evidence separately. Do not interpret process-tree RSS as unique memory or sampled CPU as total system CPU.

Reproducible bounded forward evidence (optional): `node shadow_scanner.mjs 360 data/forward-report.json data/forward-journal.ndjson` then `node shadow_replay.mjs data/forward-report.json data/forward-journal.ndjson data/forward-verify.json`. Journal is capped at 48 MiB and 120,000 records, and any overrun fails the run. Keep all files together, record exact source revision, and share only with an authorized reviewer. Reproducing identical decisions is not independent strategy validation.

For six-minute shadow quality acceptance, run the capture and replay commands above with a new output directory, then run `node shadow_quality.mjs data/forward-report.json data/forward-verify.json data/forward-quality.json "$(git rev-parse HEAD)" 360`. Keep the source tree clean and retain the exact source revision, journal and all reports together. The quality gate requires at least 90% healthy decisions and fresh observations for each market, a bounded capture duration and decision gaps no greater than five seconds, zero malformed messages, transport errors or dropped observations, and consistent replay metadata. Keep failed evidence; do not edit thresholds or rerun selectively to hide failures. Directional counts report actual observations and virtual outcomes without forcing entries. This is not an uptime or strategy-validation certificate.
