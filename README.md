# Telecom user analytics

This project organizes network session records into customer usage and experience
segments for telecom due diligence. The local demo runs on synthetic records.

```powershell
uv sync --frozen --python 3.12
uv run --frozen python -m telecom.run
uv run --frozen streamlit run app.py --server.address 127.0.0.1
```

Open the URL printed by Streamlit. The dashboard reads the published DuckDB
snapshot in read-only mode. Set `TELECOM_DB` if you publish to a different path.

```
Session CSV -> validation and cleaning -> per-user metrics -> K-means -> DuckDB -> Streamlit
```

The included fixture produces 12 users and 36 sessions. Across the three
engagement segments, average sessions per user are 2, 3, and 4. The weakest
experience segment averages 101.96 ms RTT and 1,235 kbps throughput. The
strongest averages 53.00 ms and 5,705 kbps. These values show that the pipeline
recovers patterns built into the synthetic fixture.

## Metric definitions

| Metric | Calculation |
| --- | --- |
| Session frequency | Count of identified input rows per user |
| Duration | Sum of session durations in milliseconds divided by 1,000 |
| Traffic | Sum of bytes per user |
| RTT, retransmission, throughput | Per-user mean of each session measure |
| Handset | Most common known handset, with ties sorted alphabetically |
| Satisfaction proxy | Mean of the user's standardized Euclidean distances from the lowest-engagement and worst-experience cluster centroids |

The loader drops sessions without user IDs, treats missing or negative numeric
values as invalid, fills invalid values with each column's median, and clips
the upper tail at the observed 99th percentile. A wholly invalid metric aborts
the load. Both segment models standardize their inputs and fit up to three
clusters with seed 42. Experience favors lower RTT, lower retransmission
volume, and higher throughput. Segment zero has the weakest mean standardized
signal. The satisfaction proxy is relative to the cohort and is neither a
customer survey measure nor a causal estimate.

## Input, recovery, and original analysis

Rebuild the synthetic CSV with `uv run --frozen python scripts/generate_sample.py`.
Pass `--input path/to/sessions.csv --database demo/custom.duckdb` to load a
different snapshot. The loader accepts the synthetic column names and the
original provider field names. For the provider schema, it sums both directions
for traffic and experience measures before aggregation. Use authorized or
synthetic data only. The unsampled extract and saved model artifacts are not
shipped in the refreshed tree.

Loading replaces the current snapshot in a single transaction. A failed input
preserves the last valid snapshot. Rerunning the same file does not duplicate
users. Keep the dashboard on loopback when working with any non-synthetic data.

The four [notebooks](notebooks/) retain the original analytical cell sources
and start with runnable examples based on the package. The earlier dashboard
modules and source field definitions remain as references. The original repo
has about 125 MiB of packed Git history. The refresh does not rewrite that
history. The synthetic demo is not a basis for an investment recommendation.

```powershell
uv run --frozen pytest -q
uv run --frozen ruff check app.py src tests/test_analytics.py scripts/generate_sample.py
```
