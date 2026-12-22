from datetime import date

import pytest

from trip_animator.tripfile import parse_trip_file
from trip_animator.trips import TransitMode

CONTRACT_EXAMPLE = """\
#! trips v2
# Family trips
2006-08-12 | car   | Boston, MA   | Portland, ME
2006-08-14 | car   | Portland, ME | Boston, MA
2007-03-02 | plane | BOS          | SFO
2007-03-09 | plane | SFO          | BOS
2011-06-15 | train | Paris, France | Lyon, France | miles=290   # TGV
2013-07-04 | boat  | Dover, UK    | Calais, France
2015-09-01 | car   | 44.43,-110.59 | Denver, CO
"""


def parse(text, today=date(2026, 12, 21)):
    return parse_trip_file(text, today)


# --- happy path (T007) -------------------------------------------------------


def test_contract_example_parses_cleanly():
    lines, errors = parse(CONTRACT_EXAMPLE)
    assert errors == []
    assert [t.line_no for t in lines] == [3, 4, 5, 6, 7, 8, 9]
    first = lines[0]
    assert first.date == date(2006, 8, 12)
    assert first.mode is TransitMode.CAR
    assert (first.origin, first.destination) == ("Boston, MA", "Portland, ME")
    assert first.miles_override is None
    assert (lines[1].origin, lines[1].destination) == ("Portland, ME", "Boston, MA")
    tgv = lines[4]
    assert tgv.miles_override == 290
    assert tgv.destination == "Lyon, France"  # inline comment stripped
    assert lines[5].mode is TransitMode.BOAT


def test_version_directive_is_optional():
    lines, errors = parse("2010-01-01 | plane | BOS | SFO\n")
    assert errors == [] and len(lines) == 1


def test_comments_blank_lines_bom_and_crlf():
    text = "\ufeff#! trips v1\r\n\r\n   # indented comment\r\n2010-01-01 | plane | BOS | SFO\r\n\r\n"
    lines, errors = parse(text)
    assert errors == []
    assert len(lines) == 1 and lines[0].line_no == 4
    assert lines[0].destination == "SFO"


@pytest.mark.parametrize(
    "word,mode",
    [
        ("plane", TransitMode.PLANE), ("Flight", TransitMode.PLANE), ("FLY", TransitMode.PLANE),
        ("train", TransitMode.TRAIN), ("rail", TransitMode.TRAIN),
        ("boat", TransitMode.BOAT), ("ferry", TransitMode.BOAT), ("Ship", TransitMode.BOAT),
        ("car", TransitMode.CAR), ("drive", TransitMode.CAR),
    ],
)
def test_every_mode_spelling(word, mode):
    lines, errors = parse(f"2010-01-01 | {word} | BOS | SFO\n")
    assert errors == [] and lines[0].mode is mode


@pytest.mark.parametrize("opts", ["miles=212", "MILES=212.5", "  miles=212  "])
def test_miles_option(opts):
    lines, errors = parse(f"2010-01-01 | car | Boston, MA | Portland, ME | {opts}\n")
    assert errors == []
    assert lines[0].miles_override in (212, 212.5)


@pytest.mark.parametrize("opts", ["rt", "RT", "miles=5 | rt"])
def test_round_trip_option_is_rejected(opts):
    assert only_error(f"2010-01-01 | car | Boston, MA | Portland, ME | {opts}\n") == (
        "line 1: round trips are no longer supported; write the return journey as its own line"
    )


def test_every_round_trip_line_is_reported_in_one_run():
    text = (
        "#! trips v1\n"
        "2010-01-01 | car | Boston, MA | Portland, ME | rt\n"
        "2010-01-02 | plane | BOS | SFO\n"
        "2010-01-03 | plane | SFO | BOS | miles=10 | rt\n"
    )
    lines, errors = parse(text)
    assert [t.line_no for t in lines] == [3]
    assert [str(e) for e in errors] == [
        "line 2: round trips are no longer supported; write the return journey as its own line",
        "line 4: round trips are no longer supported; write the return journey as its own line",
    ]


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_v1_and_v2_headers_are_accepted(version):
    lines, errors = parse(f"#! trips {version}\n2010-01-01 | plane | BOS | SFO\n")
    assert errors == [] and len(lines) == 1


def test_places_are_trimmed_and_line_numbers_are_source_lines():
    lines, errors = parse("\n\n2010-01-01|car|   Boston,  MA   |Portland, ME\n")
    assert errors == []
    assert lines[0].line_no == 3
    assert lines[0].origin == "Boston,  MA"


# --- error catalogue (T019) --------------------------------------------------


def only_error(text):
    lines, errors = parse(text)
    assert lines == []
    assert len(errors) == 1, errors
    return str(errors[0])


def test_too_few_fields():
    assert only_error("2010-01-01 | plane | BOS\n") == (
        'line 1: expected "date | mode | origin | destination", found 3 field(s)'
    )


@pytest.mark.parametrize("bad", ["2010-13-01", "2011-06", "2011", "01/02/2010", "2010-1-5"])
def test_bad_dates_including_partial(bad):
    assert only_error(f"{bad} | plane | BOS | SFO\n") == f'line 1: invalid date "{bad}" (use YYYY-MM-DD)'


def test_future_date():
    assert only_error("2099-01-01 | plane | BOS | SFO\n") == "line 1: date 2099-01-01 is in the future"


def test_unknown_mode():
    assert only_error("2010-01-01 | bus | BOS | SFO\n") == (
        'line 1: unknown transit type "bus" (expected plane, train, boat or car)'
    )


def test_empty_origin_and_destination():
    lines, errors = parse("2010-01-01 | plane |  | SFO\n2010-01-01 | plane | BOS |  \n")
    assert [str(e) for e in errors] == ["line 1: origin is empty", "line 2: destination is empty"]


def test_unknown_option():
    assert only_error("2010-01-01 | plane | BOS | SFO | oneway\n") == (
        'line 1: unknown option "oneway" (expected miles=N)'
    )


@pytest.mark.parametrize("bad", ["0", "-5", "abc", ""])
def test_bad_miles(bad):
    assert only_error(f"2010-01-01 | plane | BOS | SFO | miles={bad}\n") == (
        f'line 1: miles must be a positive number, got "{bad}"'
    )


def test_duplicate_option():
    assert only_error("2010-01-01 | plane | BOS | SFO | miles=1 | miles=2\n") == (
        'line 1: option "miles" given more than once'
    )


def test_same_origin_and_destination_text():
    assert only_error("2010-01-01 | car | BOS | bos \n") == "line 1: origin and destination are the same place"


def test_unsupported_version_is_file_level():
    lines, errors = parse("#! trips v3\n2010-01-01 | plane | BOS | SFO\n")
    assert [(e.line_no, e.message) for e in errors] == [
        (None, 'unsupported trip file version "v3" (this tool reads v1 and v2)')
    ]


def test_no_trips_found_is_file_level():
    lines, errors = parse_trip_file("# nothing here\n\n", date(2026, 12, 21), source="trips.txt")
    assert lines == []
    assert [(e.line_no, e.message) for e in errors] == [(None, "no trips found in trips.txt")]


def test_all_errors_on_a_line_are_reported():
    _, errors = parse("2099-01-01 | bus | BOS | SFO\n")
    assert len(errors) == 2


def test_five_bad_lines_report_five_errors_in_one_call():
    text = (
        "2010-01-01 | bus | BOS | SFO\n"
        "2010-13-01 | plane | BOS | SFO\n"
        "2010-01-01 | plane | BOS | SFO\n"  # valid
        "2099-01-01 | plane | BOS | SFO\n"
        "2010-01-01 | plane | BOS\n"
        "2010-01-01 | plane | BOS | SFO | miles=-1\n"
    )
    lines, errors = parse(text)
    assert len(lines) == 1
    assert [e.line_no for e in errors] == [1, 2, 4, 5, 6]
