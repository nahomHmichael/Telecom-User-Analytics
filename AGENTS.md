# Working on Telecom-User-Analytics

Keep session and user grains distinct in src/telecom. Check DuckDB overview totals after publishing the sample twice. Use synthetic identifiers.

## Local checks

After the README setup, run from the repository root.

```sh
uv run --frozen pytest -q
```

The [verification workflow](.github/workflows/main.yml) retains `telecom-summary.txt` for seven days after a successful run. Report skipped integration checks separately.
