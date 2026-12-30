from datetime import datetime

import pytest

from ics import Calendar, Timezone
from ics.contentline import string_to_container


@pytest.mark.parametrize(
    "kind, offset, until",
    [
        ("STANDARD", "+0100", "19240916T020000Z"),
        ("DAYLIGHT", "-0430", "19240916T073000Z"),
    ],
)
def test_observance_utc_until(kind, offset, until):
    source = f"""BEGIN:VTIMEZONE
TZID:Example
BEGIN:{kind}
DTSTART:19230916T030000
RRULE:FREQ=YEARLY;UNTIL={until};BYMONTH=9;BYMONTHDAY=16
TZOFFSETFROM:{offset}
TZOFFSETTO:+0000
END:{kind}
END:VTIMEZONE"""
    container = string_to_container(source)
    zone = Timezone.from_container(container)
    assert list(zone.observances[0].rrule) == [
        datetime(1923, 9, 16, 3),
        datetime(1924, 9, 16, 3),
    ]
    assert f"UNTIL={until}" in container.serialize()
    output = zone.serialize()
    assert "DTSTART:19230916T030000" in output
    assert f"UNTIL={until}" in output
    assert Timezone.from_container(string_to_container(output)) == zone


def test_calendar_with_historical_observance():
    source = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Example//Calendar//EN
BEGIN:VTIMEZONE
TZID:Example
BEGIN:STANDARD
DTSTART:19230916T030000
RRULE:FREQ=YEARLY;UNTIL=19240921T020000Z;BYMONTH=9;BYMONTHDAY=16,17,18,19
TZOFFSETFROM:+0100
TZOFFSETTO:+0000
END:STANDARD
END:VTIMEZONE
BEGIN:VEVENT
UID:example
DTSTAMP:19240921T020000Z
DTSTART;TZID=Example:19240921T030000
END:VEVENT
END:VCALENDAR"""
    calendar = Calendar(source)
    assert "UNTIL=19240921T020000Z" in calendar.serialize()
