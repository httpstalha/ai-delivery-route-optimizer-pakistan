"""CLI smoke tests."""

from __future__ import annotations

import json
from pathlib import Path

from route_optimizer.cli import main

SAMPLE_CSV = (
    Path(__file__).resolve().parent.parent / "data" / "delivery_stops_sample.csv"
)


def test_cli_default_synthetic_day(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Rider 1" in out
    assert "Saved:" in out
    assert "Bahawalpur" in out


def test_cli_synthetic_city_and_size(capsys):
    assert main(["--synthetic", "12", "--city", "karachi", "--seed", "3"]) == 0
    out = capsys.readouterr().out
    assert "Karachi Depot" in out
    assert "12 stops" in out


def test_cli_json_output(capsys):
    assert main(["--synthetic", "10", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["totals"]["stops_count"] == 10
    assert data["savings"]["km_saved"] >= 0
    assert len(data["routes"][0]["stops"]) == 10


def test_cli_csv_input(capsys):
    assert main(["--csv", str(SAMPLE_CSV)]) == 0
    out = capsys.readouterr().out
    assert "40 stops" in out


def test_cli_multi_rider_split(capsys):
    assert main(["--synthetic", "30", "--max-stops-per-route", "10"]) == 0
    out = capsys.readouterr().out
    assert "Rider 3" in out


def test_cli_no_return_flag(capsys):
    assert main(["--synthetic", "8", "--no-return", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["return_to_depot"] is False


def test_cli_missing_csv_is_error(capsys):
    assert main(["--csv", "/nonexistent/stops.csv"]) == 2
    assert "error:" in capsys.readouterr().err
