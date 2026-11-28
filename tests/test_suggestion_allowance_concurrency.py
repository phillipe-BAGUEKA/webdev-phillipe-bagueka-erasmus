"""Two real PostgreSQL connections competing for the last AI attempt."""

from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from threading import Event
from time import monotonic

import pytest
from django.db import connection, connections, transaction

from src.data.models import SuggestionAllowance, User
from src.data.suggestion_allowances import take_allowance
from tests.concurrency_helpers import database_identity

pytestmark = pytest.mark.django_db(transaction=True)
NOW = datetime(2030, 1, 7, 5, tzinfo=timezone.utc)


def wait_for_user_lock(pid: int, other_pids: set[int]) -> None:
    """Observe an actual PostgreSQL lock wait, including a queued peer."""
    deadline = monotonic() + 5
    poll = Event()
    while monotonic() < deadline:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_blocking_pids(pid), wait_event_type, query "
                "FROM pg_stat_activity WHERE pid = %s AND datname = current_database()",
                [pid],
            )
            state = cursor.fetchone()
        if (state and other_pids.intersection(state[0])
                and state[1] == "Lock" and "FOR UPDATE" in state[2]
                and "data_user" in state[2]):
            return
        poll.wait(0.01)
    raise AssertionError("PostgreSQL did not show both requests waiting for the user lock.")


@pytest.mark.parametrize("label", ["AC-35-OpenAI-concurrent-last-attempt"])
def test_two_connections_cannot_both_take_tenth_allowance(label: str) -> None:
    observer_pid = database_identity()
    student = User.objects.create_user("ai-concurrent@tests.example")
    SuggestionAllowance.objects.create(user=student, hour=NOW, attempts=9)
    ready = [Event(), Event()]
    worker_pids: dict[int, int] = {}

    def request(index: int) -> bool:
        worker_connection = connections["default"]
        try:
            pid = database_identity()
            worker_pids[index] = pid
            with worker_connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '10s'")
                cursor.execute("SET statement_timeout = '12s'")
            ready[index].set()
            return take_allowance(student.pk, NOW)
        finally:
            worker_connection.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        with transaction.atomic():
            User.objects.select_for_update().get(pk=student.pk)
            futures = [executor.submit(request, index) for index in (0, 1)]
            assert all(event.wait(15) for event in ready)
            assert len({observer_pid, *worker_pids.values()}) == 3
            for index in (0, 1):
                wait_for_user_lock(
                    worker_pids[index], {observer_pid, worker_pids[1 - index]},
                )
        done, pending = wait(futures, timeout=15)
        assert not pending
        errors = [future.exception() for future in done if future.exception()]
        assert not errors
        assert sorted(future.result() for future in futures) == [False, True]
    assert SuggestionAllowance.objects.get(user=student, hour=NOW).attempts == 10
