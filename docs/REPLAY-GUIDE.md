# Sampled-depth round-trip research

Use the public Hyperliquid l2Book REST endpoint to collect bounded, market-bound displayed-depth snapshots while observing a setup. No authentication, order submission or trading credentials.

```bash
python roundtrip_replay.py --capture-market BTC --count 600 --period-ms 500 --output btc-depth.json
```

Export the browser opportunity journal and select a retained detection ID. The capture must span detection and its five-complete-minute forward observation endpoint.

```bash
python roundtrip_replay.py --journal ferrari-opportunity-journal.json --observation-id 'BTC:...:baseline:long' --capture btc-depth.json --output replay.json
```

The fixed quantity is reference notional divided by the recorded entry estimate. A long buys at asks and sells at bids; a short sells at bids and covers at asks. Each leg selects the first available snapshot after decision plus assumed latency, subject to maximum delay. Each leg sweeps sampled visible depth and pays assumed fees. Partial or missing depth returns null hypothetical P&L. No best-future-price selection. Observed candle movement remains distinct from this conditional execution approximation. No stop/target ordering, funding, liquidation, queue priority, own market impact, authenticated imported provenance, or proof of actual fills/edge. The default capture of two samples is connectivity evidence only. Independent strategy validation remains outstanding.

Optional `--exit-policy observed-thresholds --max-gap-ms 2000` uses the frozen journal stop and target, first **observed full-depth liquidation VWAP** threshold crossing in strict receipt order, and the next eligible snapshot after exit latency (never the same triggering snapshot). A missing, stale or partial depth sample before resolution makes threshold order unknown and P&L null. This is not intrainterval execution or the exact paper policy at a changed entry. Funding remains excluded; no inference of actual fills or strategy edge.

Fixed-horizon and threshold replay also bound the age of the underlying exchange snapshot independently of receipt delay. Every result excludes funding; completed results explicitly record whether an hourly boundary was crossed. The bounded live-depth probe predeclares two independent fixed-horizon markers using the first actual public sample, records the manifest before collecting later samples, and retains the capture/report. It is not a strategy-generated detection or independently validated edge.

For threshold replay, the source age limit applies to every intermediate depth snapshot as well as both execution legs; a looser receipt gap cannot override a tighter source age. Imported capture integrity and independent funding/strategy validation remain separate.
