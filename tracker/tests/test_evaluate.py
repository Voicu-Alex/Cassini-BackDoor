from dtrack.evaluate import evaluate, report, summarise


def test_the_outside_judge_runs():
    runs = evaluate(range(3), workers=1)
    summary = summarise(runs)
    assert summary["flights"] == 3 and summary["instants"] > 0
    for horizon in (30, 60, 120, 300):
        row = summary["horizons"][horizon]
        assert row["rmse_m"] > 0 and row["rmse_base_m"] > 0 and 0.0 <= row["coverage"] <= 1.0
    assert "straight" in report(summary)
