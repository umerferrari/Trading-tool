# v0.7 Advanced research milestone (not a production trading release)

All new code is MIT. Optional research libraries are open-source NumPy, SciPy, scikit-learn, XGBoost and LightGBM. No paid API, AI subscription, keys or actual order path. Existing standard-library paper simulator and public Pages dashboard remain separate. Research reports and model artifacts stay local in ignored `data/` by default. Never publish secrets or private datasets to this public repository.

## Reproduce

Python 3.12 recommended; local tests also run on 3.13. Use a virtual environment and install `requirements-research.txt`. Run:

```sh
python -m unittest -v test_advanced
python market_history.py --coin BTC --interval 5m --count 500 --output btc.csv
python advanced.py --csv btc.csv --candidate-dir data/candidates/first
python research_cycle.py collect-train --coin BTC --interval 5m
python research_cycle.py shadow --candidate data/candidates/first --csv extended-btc.csv
```

CSV must have strictly contiguous, fixed-interval `timestamp,price` rows. Shadow input must contain the exact original price sequence followed by enough new observations; use the same market/interval and archive data. Candidate artifacts use native XGBoost JSON, LightGBM text and scalar calibration JSON, no pickle. Verify artifacts before loading; hashes detect accidental tampering, not an attacker who can replace both report and artifacts. Never load untrusted model files. Candidate directories cannot overwrite existing ones. `collect-train` fetches 500 closed public candles, fails if coverage is incomplete, and creates a new candidate; does not promote a model or initiate any trade.

The models train on a chronological training segment, fit a sigmoid calibrator on a separate segment, tune an abstention threshold on validation data, and evaluate one held-out segment with one-row label purges. Compare Brier, log loss, calibration error, disagreement and estimated costs. The gates are illustrative; repeated use of a holdout invalidates its independence. No verified profitability or calibration on actual market data is claimed. Frozen shadow monitoring calculates Brier deterioration and a simple alert; no automatic promotion, full champion/challenger comparison or statistically justified drift threshold yet. Sample tests are synthetic. Fixed-notional returns are not a funded portfolio.

## Allocation and execution research

`advanced.optimize_portfolio(returns, cap=.4, gross=.8)` accepts an aligned matrix of historical simple returns (rows time, columns assets); returns constrained long-only minimum variance weights with cash remainder, covariance shrinkage, historical VaR/expected shortfall and uniform downside stress. It is in-sample research, not a recommendation. No transaction-cost-aware portfolio optimization or live allocation.

`book_replay.Book(ts, bids, asks)` stores strictly sorted uncrossed depth snapshots as tuples of `(price, quantity)`; `book_replay.replay_order(books, decision_ts, side, quantity, latency_ms=100, max_delay_ms=1000, fee_bps=5)` uses the first snapshot at/after simulated arrival, refuses stale/missing snapshots, walks the visible levels, reports partial fills, VWAP and assumed fees. Independent orders only; no maker queue, matching engine, funding, liquidation or own impact. Real order-book archive and exchange validation still needed.

## Zero-cost operations (requires an existing always-on Linux machine)

Copy `deploy/quant-paper.service`, `deploy/quant-research.service`, `deploy/quant-research.timer` to `~/.config/systemd/user/` after editing checkout/interpreter paths. Install the research environment at `.venv` or adjust the service. `systemctl --user daemon-reload`, `systemctl --user enable --now quant-paper.service quant-research.timer`. Inspect `journalctl --user -u quant-paper.service` and `journalctl --user -u quant-research.service`. User session/laptop shutdown can stop the services; arrange lingering with the machine administrator if needed. Check port 8765 is loopback-only; never expose this unauthenticated server. Back up SQLite and candidate directories; monitor storage and uptime. The examples are not deployed or 24/7 verified. Pages only serves static public data while a browser is open.

`python testnet_probe.py` checks only a read-only testnet mid-price endpoint. No account, signer, orders, cancellation, reconciliation or testnet execution is implemented. `advanced-research-tests` runs offline fixtures on pushes; manual dispatch also probes mainnet public data, website and testnet read-only connectivity. No cloud runner is an always-on trading host.

## Security and acceptance boundaries

Internal review: no wallet secrets, signing, withdrawal or exchange write code in these new modules; finite-data and ordering validation, artifact checks, fixed chronological splits, constrained allocation, loopback recommendation, least-privilege CI permissions. This is not an independent security audit. Dependency advisories, SBOM, supply chain review, host hardening, restore drills, live feed verification and production monitoring remain external gates. Do not enable actual trading until an independently validated strategy, risk policy, authorized eligible account and tested execution infrastructure exist.


## v0.8: paired comparison, execution research and browser report viewer

`challenger.py --champion <candidate-dir> --challenger <candidate-dir> --csv <extended.csv>` loads two frozen artifacts from the same original data and declared provenance, scores both on identical appended labeled observations, and reports the paired Brier difference, a deterministic illustrative block-bootstrap interval and fixed-notional net outcomes under identical assumed cost. At least 60 new labels are required. Candidates are never promoted. Original timestamp/market identity must be verified independently (price hash and provenance string are not proof). The bootstrap does not adjust for multiple comparisons or all serial dependence. Candidate artifacts must be trusted local files.

`execution_lab.passive_replay` adds a single passive order approximation: visible best-level queue ahead, exact-price opposing aggressor trades, expiry and assumed fees. Ignores cancellations, price-through, own impact, exchange priority and hidden liquidity. `funding_cashflow` accounts for explicit supplied funding events and fixed signed quantity; no inferred events, liquidation or margin simulation. Use only as conservative research estimates.

The public website now has a Model Research Workspace: select a local `report.json` produced by `advanced.py` or `research_cycle.py`. The parser verifies schema and recalculates research gates; the browser displays provenance, Brier scores, calibration error, disagreement, threshold, cost and holdout metrics without uploading files. It cannot verify a report's truth or run inference. Never interpret an imported report as real-time model output. No order capability is introduced.

Run `python -m unittest -v test_challenger test_execution_lab` and `node --test docs/*.test.mjs`. The Pages workflow now includes `tests/live_browser.py` after deployment, which checks the deployed URL and real public feeds with Playwright without WebSocket fixtures, market selection, candle/trade arrival, report rejection, mobile width, export, reconnect and browser errors. GitHub-hosted execution is not an always-on backend. Check the actual workflow results before claiming the live checks pass.

Still required: real-data training and untouched forward validation, market/time provenance strengthening, integrated authenticated paper backend UI, independently assessed execution model and security, host deployment/uptime, and read-only testnet connectivity. No testnet order or real-money order support in this release.
