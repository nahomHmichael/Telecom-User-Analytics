from pathlib import Path

import pandas as pd
import pytest

from telecom.analytics import aggregate, clean, segment
from telecom.run import publish


def sessions():
    return pd.DataFrame(
        {
            "user_id": ["a", "a", "b", "c", None],
            "duration_ms": [1000, 3000, -1, 2000, 100],
            "traffic_bytes": [100, 300, 500, 1000, 0],
            "rtt_ms": [10, 30, 100, 20, 10],
            "retransmit_bytes": [1, 3, 90, 2, 0],
            "throughput_kbps": [500, 700, 80, 500, 1],
            "handset": ["Second", "First", "Second", None, "Third"],
        }
    )


def test_metrics_and_invalid_values():
    table = aggregate(clean(sessions(), clip_quantile=1)).set_index("user_id")
    assert table.loc["a", "sessions"] == 2
    assert table.loc["a", "duration_seconds"] == 4
    assert table.loc["a", "traffic_bytes"] == 400
    assert table.loc["a", "mean_rtt_ms"] == 20
    assert table.loc["a", "mean_retransmit_bytes"] == 2
    assert table.loc["a", "mean_throughput_kbps"] == 600
    assert table.loc["a", "handset"] == "First"
    assert table.loc["b", "duration_seconds"] == 2
    assert len(table) == 3


def test_reordering_does_not_change_segments():
    first = segment(aggregate(clean(sessions())))
    second = segment(aggregate(clean(sessions().iloc[::-1])))
    pd.testing.assert_frame_equal(first, second)
    assert first.loc[
        first.user_id == "b", "experience_distance"
    ].item() == pytest.approx(0)


def test_publish_rolls_back_by_validating_before_replacement(tmp_path):
    import duckdb

    source, db = tmp_path / "sessions.csv", tmp_path / "data.duckdb"
    sessions().to_csv(source, index=False)
    publish(source, db)
    publish(source, db)
    source.write_text("wrong\n1\n")
    with pytest.raises(ValueError, match="missing columns"):
        publish(source, db)
    with duckdb.connect(str(db), read_only=True) as connection:
        assert connection.execute("select count(*) from users").fetchone() == (3,)


def test_dashboard_reads_published_tables(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    source, db = tmp_path / "sessions.csv", tmp_path / "analytics.duckdb"
    sessions().to_csv(source, index=False)
    publish(source, db)
    monkeypatch.setenv("TELECOM_DB", str(db))
    result = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "app.py", default_timeout=15
    ).run()
    assert not result.exception
    assert {metric.label: metric.value for metric in result.metric}["Users"] == "3"
