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

Use one running process per database. Demo and public data are stored separately under `data/` (ignored by Git). Each accepted sample and checkpoint are committed atomically in SQLite. On restart positions and the saved emergency latch are recovered; new entries stay paused until manually started with fresh data. A disk write failure disables entries for the current process; inspect the database before restarting. No guarantee that a failed disk can preserve an emergency latch. Data files grow with samples; back up and monitor disk usage. Replay runs independently of the saved paper portfolio, enables the existing heuristic after the first sample, and closes remaining simulated positions at the last sample. It is a baseline sampled-mid replay, not a realistic order-book backtest. No trained models, actual orders or verified trading edge. Fixed-parameter log-price Kalman filtering and sample volatility are research analytics only.

## v0.3 public market observatory (static website)

The `docs/` site connects directly from a browser to the public Hyperliquid WebSocket (`allMids`, `l2Book`, `trades`, 1m `candle`) for BTC, ETH, SOL, HYPE and AVAX. It needs no API keys, secrets, paid CDN, or server. No simulated fallback or order interface. The browser retains a limited session history, not a complete historical data archive; the trade window is capped at 500 trades per market and may undercount activity. The 5-minute price movement requires six consecutive closed candles. The market network visualizes observed book imbalance, not ML votes. Activity ranking is observed notional, not a trading signal. Browser closure suspends the website; the separate local Python paper engine is not hosted by Pages.

Local run: `python -m http.server 8080 --bind 127.0.0.1 --directory docs`, then open http://127.0.0.1:8080. Node 22 tests: `node --test docs/market.test.mjs` and `node --check docs/ui.mjs`. Live exchange availability and browser rendering require a network-enabled environment.

Free public GitHub Pages deployment: in repository Settings > Pages, set Source to GitHub Actions, then run the `public-market-pages` workflow. Expected project URL after successful deployment: https://umerferrari.github.io/Trading-tool/. GitHub Pages only serves static files; do not expose the local Python server. Verify a successful workflow and live data status before treating the website as deployed. No real-money functionality, trained AI models, or profitable edge is claimed.

## v0.4 offline model research

Run the dependency-free, regularized logistic-regression baseline against a recorded database or a CSV with `timestamp,price` columns (one market, ascending epoch timestamps, preferably equally spaced samples).

```sh
python research.py --db data/public.sqlite3 --mode public --coin BTC
python research.py --csv samples.csv --train 120 --test 40 --cost-bps 12
python -m unittest -v test_research test_quantlab
node --test docs/market.test.mjs
```

The report uses rolling chronological training windows, a one-sample embargo for next-step labels, disjoint test windows and train-only feature scaling. It includes Brier score versus the training base rate, direction accuracy, fixed-notional simulated round-trip results after an assumed cost, and drawdown. It is an offline evaluation, not a capital-funded portfolio simulation. No model is automatically promoted or used for live trading. Costs are illustrative, not current exchange fees; gaps or unequal sampling change the meaning of the horizon. No profitability claims can be inferred from the synthetic unit tests. Real historical data, additional execution modeling, out-of-sample acceptance criteria and live endpoint validation remain necessary.

### Public historical candle collection

```sh
python market_history.py --coin BTC --interval 5m --count 500 --output btc-5m.csv
python research.py --csv btc-5m.csv
```

The read-only candleSnapshot collector requests up to 500 recent closed candles from the official public API. It rejects gaps, wrong symbols/intervals, conflicting duplicates and invalid OHLC values; no fabricated fill-in data. The output is timestamped at candle close. The endpoint has finite historical coverage and rate limits. Live retrieval still requires a network-enabled machine; fixture tests do not verify exchange availability.
