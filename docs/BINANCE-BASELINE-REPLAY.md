# Preliminary Binance baseline replay — 2026-12-02

Status: FAILED strategy research gate. Do not promote to A+, green, or live trading.

Source: Binance USD-M futures connector, 1499 closed 15m and 499 closed 1h candles per instrument. Fast source range 2026-11-17 02:45 UTC to 2026-12-02 17:30 UTC, with warmup and final 16-bar horizon exclusion. Preliminary JavaScript translation of the Python fixed heuristic at branch revision 4313377535a97e7cbb5666772d7c3d833ff06868; not an exact-source test. Separate $20 simulated account per symbol, 1% planned risk, 2x notional cap, 0.2% assumed round-trip friction, next-open entry, TP1 or stop or 16-bar timeout; stop first on ambiguous candles, adverse gap stops. No actual funding, liquidity, exchange lot constraints, portfolio correlation, independent holdout or live execution. Raw source candles were not archived by this exercise.

| Pair | Trades | Wins | Net USDT | Max realized drawdown |
|---|---:|---:|---:|---:|
| ETHUSDT | 22 | 7 | -0.5481 | 4.81% |
| SOLUSDT | 14 | 5 | -0.3946 | 4.42% |
| XRPUSDT | 20 | 5 | -1.5583 | 8.06% |
| HYPEUSDT | 18 | 8 | -0.1024 | 3.40% |
| ZECUSDT | 16 | 6 | -0.4986 | 4.64% |

90 trades, 31 positive net outcomes (34.44%). All five individual simulations lost money. These observations are not independent or a calibrated probability estimate. BTC excluded under current paper notional cap and exchange minimum. No A+ setup established.

Next research: exact-source replay with archived historical data and cost sensitivity, preregistered variants before accessing untouched holdout, report every failed trial and per-direction outcomes. Do not tune on this same window then claim it is independent validation. Require realistic execution, out-of-sample and forward validation, independent review, and production release gates. Keep current main branch unchanged.
