import json

import pytest

from eval.judge_spread import METRICS, load_rows, spread


def test_spread_reports_range_deviation_and_extremes():
    rows = [
        {"faithfulness": 1.0, "answer_relevancy": 0.9, "context_precision": 0.0, "context_recall": None},
        {"faithfulness": 0.5, "answer_relevancy": 0.92, "context_precision": 1.0, "context_recall": 1.0},
        {"faithfulness": 0.0, "answer_relevancy": None, "context_precision": 0.5, "context_recall": 1.0},
    ]
    s = spread(rows)
    assert set(s) == set(METRICS)
    assert s["faithfulness"]["min"] == 0.0 and s["faithfulness"]["max"] == 1.0
    assert s["faithfulness"]["n"] == 3 and s["faithfulness"]["at_1"] == 1 and s["faithfulness"]["below_half"] == 1
    assert s["faithfulness"]["stdev"] == pytest.approx(0.5)
    assert s["answer_relevancy"]["n"] == 2  # None (e.g. a refusal) is not a score
    assert s["context_recall"]["min"] == 1.0


def test_load_rows_reads_every_result_file(tmp_path):
    for name, value in (("a.json", 1.0), ("b.json", 0.0)):
        (tmp_path / name).write_text(json.dumps({"meta": {"run_id": name}, "rows": [{"faithfulness": value}]}), encoding="utf-8")
    runs = load_rows(sorted(tmp_path.glob("*.json")))
    assert [run_id for run_id, _ in runs] == ["a.json", "b.json"]
    assert [rows[0]["faithfulness"] for _, rows in runs] == [1.0, 0.0]
