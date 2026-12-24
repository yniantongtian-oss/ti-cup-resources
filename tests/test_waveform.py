import csv
import json
from pathlib import Path

import pytest
from tools.waveform import compare, main

HEADER = "time_s,voltage_V\n"


@pytest.fixture
def traces(tmp_path):
    ref = tmp_path / "model.csv"
    ref.write_text(HEADER + "0,0\n1,2\n3,6\n", encoding="utf-8")
    sample = tmp_path / "samples.csv"
    sample.write_text(HEADER + "0,0\n0.5,1.25\n1,2\n3,6\n", encoding="utf-8-sig")
    return ref, sample


def test_interpolation_endpoints_and_optional_limit(traces, capsys):
    args = list(map(str, traces))
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == {
        "samples": 4,
        "rmse_V": 0.125,
        "max_abs_error_V": 0.25,
        "worst_time_s": 0.5,
        "limit_V": None,
        "within_limit": None,
    }
    assert main([*args, "--max-error-v", "0.25"]) == 0
    assert json.loads(capsys.readouterr().out)["within_limit"] is True
    assert main([*args, "--max-error-v", "0.2"]) == 1
    assert json.loads(capsys.readouterr().out)["within_limit"] is False


@pytest.mark.parametrize("rows", ["", "0,1\n0,2", "2,1\n1,0", "0,nan", "inf,0", "0,1,2", "1", "-1,0", "4,0"])
def test_bad_or_out_of_range_samples(traces, rows):
    traces[1].write_text(HEADER + rows, encoding="utf-8")
    with pytest.raises(ValueError):
        compare(*traces)


@pytest.mark.parametrize("limit", ["nan", "inf", "-1"])
def test_invalid_threshold(traces, limit):
    with pytest.raises(SystemExit) as exc:
        main([*map(str, traces), "--max-error-v", limit])
    assert exc.value.code == 2


def test_reference_requires_correct_units_and_multiple_points(traces):
    ref, sample = traces
    ref.write_text("time_ms,voltage_V\n0,0\n1,2", encoding="utf-8")
    with pytest.raises(ValueError, match="header"):
        compare(ref, sample)
    ref.write_text(HEADER + "0,0", encoding="utf-8")
    with pytest.raises(ValueError, match="two reference"):
        compare(ref, sample)


def test_record_template_status_stays_in_its_column():
    path = Path(__file__).resolve().parents[1] / "templates" / "project-plan" / "test-record.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["pass_fail"] == "pending"
    assert row["evidence_path"] == ""
    assert None not in row
