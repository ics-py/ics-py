import pytest

from ics import Calendar, Event, Todo


@pytest.mark.parametrize(
    "status", ["NEEDS-ACTION", "IN-PROCESS", "COMPLETED", "CANCELLED"]
)
def test_todo_status_round_trip(status):
    todo = Todo(status=status.lower())
    serialized = Calendar(todos=[todo]).serialize()
    assert f"STATUS:{status}" in serialized.splitlines()
    assert Calendar(serialized).todos[0].status == status


@pytest.mark.parametrize("status", ["TENTATIVE", "CONFIRMED"])
def test_event_status_is_invalid_for_todo(status):
    assert Event(status=status).status == status
    with pytest.raises(ValueError, match="status"):
        Todo().status = status


def test_task_status_is_invalid_for_event():
    with pytest.raises(ValueError, match="status"):
        Event(status="NEEDS-ACTION")
