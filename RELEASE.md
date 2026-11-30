# Ferrari Quant Desk v0.5 — research release candidate

This is a zero-dependency, MIT-licensed research and paper-trading prototype, not a production trading system. No actual order or wallet interface exists. No tested profitability claim is made.

## Local acceptance

```sh
python app.py --self-test
python -W error::ResourceWarning -m unittest -v test_quantlab test_research test_market_history test_release
node --test docs/market.test.mjs
node --check docs/ui.mjs
python -m py_compile *.py
```

The release includes per-market freshness, strict sorted uncrossed books, finite-value checks, contiguous-candle analytics, a connection timeout, and pause-on-feed-gap protection for the local simulator. Local HTTP is bound to loopback with Host and Origin checks. This is not authentication or permission to expose the server publicly. Portfolio marks may remain historical during an outage.

## External acceptance (required before claiming live availability)

1. Open Settings > Pages in the GitHub repository; select GitHub Actions as the publishing source.
2. Run `public-market-pages` from Actions; verify its deployment job succeeds.
3. Run `read-only-live-check` from Actions, or `python verify_live.py --website` on a network-enabled host. All checks must pass. No secrets or paid APIs required.
4. Open the expected Pages URL `https://umerferrari.github.io/Trading-tool/` in desktop and mobile browsers. Select each market, verify fresh prices, books, candles and trade events. Disconnect/reconnect and verify status changes and no synthetic fallback. HTTP success alone does not verify the WebSocket or browser rendering.
5. For continuously running paper simulation, use a local always-on machine: `python quantlab.py --mode public`. Keep the service loopback-only. Back up the SQLite database and monitor disk space. Pages cannot run this service.

## Remaining production gates

- Real market history retrieval and browser/end-to-end validation on a network-enabled host; operational uptime measurements.
- Accurate order-book replay, realistic execution/fees/funding, portfolio stress tests and independently validated out-of-sample performance. Current models and sampled-mid simulations are baselines only.
- Gradient-tree model experiments, calibration, model registry, challenger testing, drift monitoring and approval-controlled promotion are not implemented as a production pipeline.
- Screenshot-equivalent visual finish, authenticated remote access, independent security review and disaster recovery drills are not complete.
- No actual orders or testnet order interface; no unattended mainnet trading. Exchange eligibility, regulatory compliance, capital and separate user authorization would be needed before any future live execution.

The independent deployment gates and remaining scope must not be relabeled as completed merely because offline tests pass.

## v0.6 browser analytics

The public observatory now adds per-market freshness and candle gaps, hypothetical displayed-depth sweep costs, time-aligned return correlations, observed one-minute volatility and local JSON export. No trading signals or order execution. A book sweep is a static estimate, not a fill guarantee; it excludes fees and latency. Correlations and volatility need at least ten contiguous closed return observations; the website retains only session data. Both Pages and offline CI now run all JavaScript test files.
The separate `browser-fixture` job uses Playwright and Chromium with intercepted WebSocket messages, including mobile width, export and reconnect. This is not a test of live exchange connectivity. The Pages workflow now has a separate post-deploy `external-smoke` job for public REST and website HTML checks. Neither new GitHub job is considered passed until its actual status is checked.


## v0.8 acceptance additions

- `python -m unittest -v test_challenger test_execution_lab`: paired frozen comparisons, visible queue, funding arithmetic and invalid-input checks.
- `node --test docs/*.test.mjs`: includes research report schema and recomputed gates.
- `python tests/live_browser.py`: actual deployed URL, unmocked market WebSocket, all five mids/books, trade/candle arrival, export, invalid model report handling, mobile width and reconnect. Requires network and Playwright Chromium. Pages deploy triggers this independent gate; deployment success alone is not a live test pass.
- Research report viewer is not a running ML backend. No real orders, no signer, no verified edge. The portfolio, queue and funding simulations are still approximations. Always-on deployment, independent audit and real-data validation remain separate acceptance requirements.
