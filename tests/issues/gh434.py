import datetime

import pytest

from ics import Calendar, Event


@pytest.mark.parametrize(
    "transparent,line",
    [(True, "TRANSP:TRANSPARENT"), (False, "TRANSP:OPAQUE")],
)
def test_transparent_serializes_as_transp(transparent, line):
    event = Event(
        summary="x",
        begin=datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc),
        transparent=transparent,
    )
    serialized = Calendar(events=[event]).serialize()
    assert line in serialized.splitlines()
    assert list(Calendar(serialized).events)[0].transparent is transparent


def test_transparent_none_omits_transp():
    event = Event(
        summary="x",
        begin=datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc),
        transparent=None,
    )
    serialized = Calendar(events=[event]).serialize()
    assert not any(line.startswith("TRANSP") for line in serialized.splitlines())


def test_transp_parses_to_transparent():
    text = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//x//y//EN\r\n"
        "BEGIN:VEVENT\r\nUID:1\r\nDTSTAMP:20260101T000000Z\r\n"
        "DTSTART:20260101T000000Z\r\nSUMMARY:x\r\nTRANSP:OPAQUE\r\n"
        "END:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    event = list(Calendar(text).events)[0]
    assert event.transparent is False
    assert list(event.extra) == []
