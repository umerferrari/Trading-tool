# Binance research monitor (alpha)

This additive branch preserves the original Hyperliquid research/dashboard. Six fixed USD-M perpetual symbols; public data only, no exchange API key or orders. WebSocket receives updates continuously; analysis triggers on a completed 15-minute candle, fetches recent 15m/1h closed history, and rejects stale/gapped inputs. It does not replay missed signals during downtime. Signals are unvalidated paper watchlist candidates only, not green signals.

Implemented definitions: confirmed two-sided swing pivots, HH/HL or LH/LL trend, close-cross BOS/CHOCH proxies, wick/close liquidity sweeps, three-candle FVG, premium/discount, EMA20/50, ATR displacement, volume ratio. Entry heuristic requires a new close-cross aligned with 1h EMA, displacement and volume. Sweep/FVG are reported features, not required filters. IDM, order blocks, OTE, sessions, market/volume profile, funding, open interest, depth, macro/news, calibration and portfolio correlation remain research tasks; no claim that these improve performance. Each needs preregistered rules, chronological validation, realistic execution and ablation.

## Local host
Use an authorized always-on Linux host you already own. Existing hardware/electricity/internet still cost resources; no additional paid subscription required. GitHub Pages is not backend hosting, GitHub Actions is for bounded tests only.
```sh
python -m venv .venv
.venv/bin/python -m pip install -r requirements-binance-watch.txt
.venv/bin/python -m unittest -v test_binance_watch
.venv/bin/python binance_watch.py
```
Without Telegram variables, records remain local. Use BotFather in Telegram to create a bot, start a private conversation, and obtain your chat ID through the Bot API locally. Never paste the token into chat, Git, logs or CI. Create ~/.config/ferrari-quant/telegram.env locally with permissions 600, containing TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. Run the worker with those variables or install the user unit from deploy/quant-binance-watch.service in ~/.config/systemd/user/ after checking its checkout and venv paths. Then run systemctl --user daemon-reload and systemctl --user enable --now quant-binance-watch.service. Host-owner approval is needed for boot persistence (linger). Verify actual logs, reboot recovery and Telegram receipt; no credentials or host are provisioned by this branch.

SQLite dedupe prevents blind retry after ambiguous send; a crash between reservation and delivery may lose an alert, and unknown/reserved statuses need local review. No unlimited delivery guarantee. The worker is sequential and can miss events during outages/slow calls; load and recovery acceptance remain open. Log rotation, retention, heartbeat, independent security review, dependency review and real exchange/Telegram E2E are pending. The illustrative $20 paper sizing budgets assumed 0.2% round-trip cost; funding, actual fees, exchange minimums and exact ticks are not modeled. No automatic trading, account access, guaranteed loss or win probability.

Official docs: https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams ; https://core.telegram.org/bots/api
