"""The command line end to end, with the fake geocoder injected (no network)."""

from pathlib import Path

import pytest

from trip_animator.cli import main

SAMPLES = Path(__file__).parents[2] / "samples"


def run(argv, geocoder, airports, today):
    return main([str(a) for a in argv], geocode=geocoder, airports=airports, today=today)


def test_bad_file_reports_every_error_and_writes_nothing(tmp_path, capsys, geocoder, airports, today):
    bad = tmp_path / "bad.txt"
    bad.write_text((SAMPLES / "bad.txt").read_text())

    code = run([bad], geocoder, airports, today)

    err = capsys.readouterr().err.splitlines()
    assert code == 1
    assert len(err) == 7
    assert [line.split(":")[1].strip() for line in err] == [f"line {n}" for n in range(1, 8)]
    assert all(line.startswith("error: line ") for line in err)
    assert '"bus"' in err[0]
    assert 'could not find place "Xyzzyplughville"' in err[4]
    assert 'place "Springfield" is ambiguous' in err[6]
    assert "Illinois" in err[6] and "Massachusetts" in err[6] and "Missouri" in err[6]
    assert not list(tmp_path.glob("*.mp4"))


def test_missing_file_is_a_usage_error(tmp_path, capsys, geocoder, airports, today):
    assert run([tmp_path / "nope.txt"], geocoder, airports, today) == 2
    assert "cannot read" in capsys.readouterr().err


def test_bad_duration_is_a_usage_error(geocoder, airports, today):
    with pytest.raises(SystemExit) as exit_info:
        run([SAMPLES / "demo.txt", "--duration", "2"], geocoder, airports, today)
    assert exit_info.value.code == 2


def test_check_on_valid_file_prints_summary_and_writes_no_video(tmp_path, capsys, geocoder, airports, today):
    demo = tmp_path / "demo.txt"
    demo.write_text((SAMPLES / "demo.txt").read_text())

    code = run([demo, "--check", "--by-year"], geocoder, airports, today)

    out = capsys.readouterr().out
    assert code == 0
    assert not list(tmp_path.glob("*.mp4"))
    rows = {r.split()[0]: r.split() for r in out.splitlines() if r.startswith("  ") and " trips " in r}
    assert [rows[m][1] for m in ("plane", "train", "boat", "car", "total")] == ["2", "1", "1", "3", "7"]
    assert rows["train"][-2] == "290"
    years = [r.split()[0] for r in out.splitlines() if r.strip()[:4].isdigit() and len(r.split()) == 6]
    assert years == ["2007", "2009", "2011", "2014", "2016", "2018"]


def test_only_place_names_reach_the_geocoder(tmp_path, geocoder, airports, today):
    demo = tmp_path / "demo.txt"
    demo.write_text((SAMPLES / "demo.txt").read_text())
    run([demo, "--check"], geocoder, airports, today)
    assert sorted(geocoder.calls) == sorted(
        ["Boston, MA", "Portland, ME", "Paris, France", "Lyon, France", "Dover, UK", "Calais, France"]
    )
