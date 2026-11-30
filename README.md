# Ferrari Quant Desk

Zero-dependency local research prototype inspired by the amber quantitative terminal reference. Python 3.10+ and a modern browser are sufficient. No API keys, paid data, AI subscriptions, or hosting are required for demo use.

## Run

```sh
python app.py --self-test
python app.py
```

Open http://127.0.0.1:8765 and choose Start paper after the feed connects. The baseline needs 20 samples before ranking. Use Pause entries or Emergency halt to prevent new entries; existing positions retain simulated stop/target management when data is available. The emergency latch cannot be cleared without restarting. Session state resets on restart.

To use public Hyperliquid mid prices instead of synthetic data:

```sh
python app.py --mode public
```

Public mode polls the documented `allMids` endpoint every five seconds after a response. It never submits exchange orders. An unavailable feed pauses entries and does not silently substitute synthetic prices. External API connectivity must be tested on the host. Do not expose the local HTTP server to the internet.

## Scope and limitations

- Five markets, sampled mid prices, a heuristic moving-average momentum ranker, simulated long/short positions, assumed fees/slippage, session loss and drawdown latches.
- $10,000 simulated starting equity; no actual capital required. Gross entry allocation capped at 15% at order time, $500 per position and at most three positions; subsequent price movements can change exposure. Stops are sampled, not guaranteed execution prices.
- No funding, order-book execution simulation, persisted state, trained model, exchange account, or mainnet order interface. No evidence of profitability. Demo data is synthetic. Ensemble graphic is explicitly decorative; EMA is not a Kalman filter.
- Next milestones: validated market data recorder and replay; realistic fills/fees/funding; walk-forward backtests; trained models and calibration; persistent risk/ledger state; security review; testnet integration. Actual trading is outside this prototype.

## License and dependencies

MIT. Python standard library and browser-native HTML/CSS/JS/SVG only. No proprietary assets, external CDN, package installation, or paid service required. Public exchange data is an external service and subject to its own terms and availability.

## v0.2 persistent research desk

```sh
python -m unittest -v test_quantlab
python quantlab.py
python quantlab.py --mode public
python quantlab.py --replay
```

Use one running process per database. Demo and public data are stored separately under `data/` (ignored by Git). Each sample and checkpoint are committed atomically in SQLite. On restart positions and saved emergency latch recover; entries stay paused until manually started with fresh data. A disk write failure disables entries for the current process; inspect the database before restarting. Failed storage cannot guarantee preservation of the emergency latch. Data files grow; monitor disk usage. Replay runs independently of the saved portfolio, enables the baseline after the first sample and closes remaining simulated positions at the last sample. It is a sampled-mid replay, not an order-book backtest. No trained models, actual orders or verified trading edge. Kalman filtering and sample volatility are research analytics only.
