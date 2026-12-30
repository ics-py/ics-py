import pytest

from ics import Timezone
from ics.contentline import string_to_container


@pytest.mark.parametrize("kind", ["STANDARD", "DAYLIGHT"])
@pytest.mark.parametrize("extra", ["", "RDATE:20010101T000000\n"])
def test_observance_without_rrule_keeps_dtstart(kind, extra):
    source = f"""BEGIN:VTIMEZONE
TZID:Example
BEGIN:{kind}
DTSTART:20000101T000000
TZOFFSETFROM:+0800
TZOFFSETTO:+0800
{extra}END:{kind}
END:VTIMEZONE"""
    zone = Timezone.from_container(string_to_container(source))
    output = zone.serialize()
    assert output.splitlines().count("DTSTART:20000101T000000") == 1
    assert "RDATE:20000101T000000" not in output
    if extra:
        assert extra.strip() in output
    assert Timezone.from_container(string_to_container(output)) == zone
