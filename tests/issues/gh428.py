"""VTODO categories use the same list of text values as VEVENT (#428)."""

import pytest

from ics import Calendar, Todo


def test_todo_categories_round_trip():
    todo = Todo(categories=["Work", "Follow up"])
    calendar = Calendar(todos=[todo])

    restored = Calendar(calendar.serialize()).todos[0]
    assert restored.categories == ["Work", "Follow up"]


def test_todo_categories_from_content_lines():
    calendar = Calendar(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:test\r\n"
        "BEGIN:VTODO\r\n"
        "UID:task-1\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "CATEGORIES:Home,Family\\, friends\r\n"
        "CATEGORIES:Travel\r\n"
        "END:VTODO\r\n"
        "END:VCALENDAR\r\n"
    )
    assert calendar.todos[0].categories == ["Home", "Family, friends", "Travel"]


def test_todo_categories_default_to_independent_lists():
    first, second = Todo(), Todo()
    first.categories.append("Work")
    assert second.categories == []
    assert "CATEGORIES" not in second.serialize()


def _calendar_with_todo_line(line):
    return Calendar(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:test\r\n"
        "BEGIN:VTODO\r\n"
        "UID:task-1\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        f"{line}\r\n"
        "END:VTODO\r\n"
        "END:VCALENDAR\r\n"
    )


def test_todo_categories_with_mixed_case_value_type():
    calendar = _calendar_with_todo_line(
        "CATEGORIES;VALUE=TeXt;LANGUAGE=fr:Voyage,Maison"
    )
    assert calendar.todos[0].categories == ["Voyage", "Maison"]
    serialized = calendar.serialize()
    assert "CATEGORIES;LANGUAGE=fr:Voyage,Maison" in serialized
    assert Calendar(serialized).todos[0].categories == ["Voyage", "Maison"]


@pytest.mark.parametrize(
    "line", ["PRIORITY;VALUE=\u0131nteger:2", "CATEGORIES;VALUE=DATE:A"]
)
def test_todo_rejects_invalid_value_type(line):
    with pytest.raises(ValueError, match="can't convert"):
        _calendar_with_todo_line(line)
