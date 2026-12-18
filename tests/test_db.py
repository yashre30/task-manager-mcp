import pytest

from task_manager.db import TaskStore


@pytest.fixture
def store(tmp_path):
    return TaskStore(tmp_path / "test.db")


def test_add_and_get(store):
    task = store.add_task("Write report", priority="high", due_date="2030-01-01")
    assert task["id"]
    assert task["status"] == "todo"
    assert task["priority"] == "high"
    assert store.get_task(task["id"])["title"] == "Write report"


def test_rejects_empty_title(store):
    with pytest.raises(ValueError):
        store.add_task("   ")


def test_rejects_bad_priority_and_date(store):
    with pytest.raises(ValueError):
        store.add_task("x", priority="urgent")
    with pytest.raises(ValueError):
        store.add_task("x", due_date="31-12-2030")


def test_complete_is_idempotent(store):
    task = store.add_task("x")
    first = store.complete_task(task["id"])
    assert first["status"] == "done"
    assert first["completed_at"]

    second = store.complete_task(task["id"])
    assert second["completed_at"] == first["completed_at"]


def test_complete_missing_returns_none(store):
    assert store.complete_task(999) is None


def test_list_orders_open_high_priority_first(store):
    store.add_task("low", priority="low")          # id 1
    store.add_task("high", priority="high")        # id 2
    store.add_task("done one", priority="high")    # id 3
    store.complete_task(3)

    titles = [t["title"] for t in store.list_tasks()]
    assert titles == ["high", "low", "done one"]


def test_list_filters_by_status(store):
    store.add_task("open")
    done = store.add_task("closed")
    store.complete_task(done["id"])

    assert [t["title"] for t in store.list_tasks(status="done")] == ["closed"]


def test_search_matches_title_and_description(store):
    store.add_task("Buy milk")
    store.add_task("Call dentist", description="about milk allergy")
    store.add_task("Unrelated")

    titles = {t["title"] for t in store.search_tasks("milk")}
    assert titles == {"Buy milk", "Call dentist"}


def test_search_treats_wildcards_literally(store):
    store.add_task("100% done")
    store.add_task("other")

    assert [t["title"] for t in store.search_tasks("%")] == ["100% done"]


def test_delete(store):
    task = store.add_task("x")
    assert store.delete_task(task["id"]) is True
    assert store.delete_task(task["id"]) is False


def test_summary_counts_overdue(store):
    store.add_task("late", due_date="2000-01-01")
    store.add_task("future", due_date="2999-01-01")

    summary = store.summary()
    assert summary["todo"] == 2
    assert summary["done"] == 0
    assert summary["overdue"] == 1