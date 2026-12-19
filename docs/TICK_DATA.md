# Tick Data for Execution Replay

The existing strategy generates signals from OHLCV bars. Its execution model still uses bars, so downloading event data alone does not change trade fills. Use historical event data to compare the bar-based result with a tick-replayed result before risking money.

## Affordable Source

Databento's official pricing page currently advertises $125 in signup credits and usage-based historical downloads. The credits are applied before charges, are shared across a team, and expire after six months. Historical data has no monthly subscription fee, but usage is billed per byte after credits are exhausted. The signup and billing docs say payment methods can be added after account creation; they do not confirm whether debit cards are accepted.

For MNQ execution replay, start with the CME Globex `GLBX.MDP3` dataset and the `mbp-1` schema on the continuous `MNQ.v.0` symbol. MBP-1 includes top-of-book bid/ask updates, sizes, and trades with exchange-event and receive timestamps. That is sufficient to replay trade-throughs and marketable exits with spread-aware fills for small size. MBO is only needed to model depth and queue position for resting limit orders, and is much larger.

Official references:

- https://databento.com/pricing
- https://databento.com/docs/schemas/mbp-1
- https://databento.com/docs/schemas/trades
- https://databento.com/docs/architecture/timestamping-guide
- https://databento.com/docs/api-historical/metadata/metadata-get-cost

## Capped Download

Install the optional client and set the API key in the shell, not in a source file:

```sh
python -m pip install databento
export DATABENTO_API_KEY='your-key'
```

First request a small date range as an estimate only:

```sh
python scripts/fetch_mbp1.py \
  --start 2026-01-05T00:00:00Z \
  --end 2026-01-06T00:00:00Z \
  --output data/mnq_sample.dbn.zst
```

The script prints the estimated cost before account credits and the estimated billable size. To download, you must explicitly provide a maximum acceptable estimated cost:

```sh
python scripts/fetch_mbp1.py \
  --start 2026-01-05T00:00:00Z \
  --end 2026-01-06T00:00:00Z \
  --output data/mnq_sample.dbn.zst \
  --max-cost-usd 125 \
  --download
```

The tool refuses to download if the estimate exceeds the ceiling. This is a guard on the estimate, not a guaranteed vendor billing cap: Databento bills actual bytes sent. Before any download, check remaining credits in the Billing page and set a historical monthly usage limit under Billing > Usage-based access. If no limit is set, historical usage is unlimited. Set the limit to the maximum data usage you are willing to authorize, start with a short sample, and check actual account usage before requesting more. Estimates may be conservative unless request boundaries align to 10-minute UTC boundaries; use aligned boundaries for the clearest estimate.

## Data Caveats

The current Yahoo `NQ=F`/`MNQ=F` files are continuous-symbol bar data, not exchange tick history. The sampled `mnq_2026_1min.csv` has zero reported volume on about 22% of its bars. The CSV loader now preserves those zeros rather than inventing volume; a bar-based VWAP therefore reflects only reported volume.

The engine does not yet consume Databento DBN event files. Do not pass `.dbn.zst` files to `run_multi.py`; the next integration step is an event replay path that uses `ts_recv` plus a configurable decision/order latency, bid/ask-side market fills, and conservative trade-through rules for target limits. Historical exchange-event timestamps alone do not include your real broker/network latency.
