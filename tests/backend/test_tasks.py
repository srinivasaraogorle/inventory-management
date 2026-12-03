"""
Tests for task API endpoints.
"""
import pytest

from mock_data import tasks


@pytest.fixture(autouse=True)
def clear_tasks():
    """Tasks are held in process memory, so reset them between tests."""
    tasks.clear()
    yield
    tasks.clear()


def create_task(client, title="Check stock", priority="high", due_date="2025-10-08"):
    response = client.post("/api/tasks", json={"title": title, "priority": priority, "dueDate": due_date})
    assert response.status_code == 201
    return response.json()


class TestTaskEndpoints:
    """Test suite for task-related endpoints."""

    def test_get_tasks_starts_empty(self, client):
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        task = create_task(client)

        assert task["title"] == "Check stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2025-10-08"
        assert task["status"] == "pending"

    def test_task_ids_do_not_collide_with_frontend_mock_tasks(self, client):
        """The frontend's built-in tasks use integer ids, so API ids must differ."""
        first = create_task(client)
        second = create_task(client)

        assert first["id"] != second["id"]
        assert first["id"].startswith("task-")

    def test_get_tasks_newest_first(self, client):
        create_task(client, title="Older")
        create_task(client, title="Newer")

        titles = [t["title"] for t in client.get("/api/tasks").json()]
        assert titles == ["Newer", "Older"]

    def test_toggle_task(self, client):
        task_id = create_task(client)["id"]

        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "completed"
        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "pending"

    def test_delete_task(self, client):
        task_id = create_task(client)["id"]

        assert client.delete(f"/api/tasks/{task_id}").status_code == 200
        assert client.get("/api/tasks").json() == []

    @pytest.mark.parametrize("method", ["patch", "delete"])
    def test_nonexistent_task(self, client, method):
        response = getattr(client, method)("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    @pytest.mark.parametrize("payload", [
        {"title": "   ", "priority": "high", "dueDate": "2025-10-08"},
        {"title": "x", "priority": "urgent", "dueDate": "2025-10-08"},
        {"title": "x", "priority": "high", "dueDate": "not-a-date"},
    ])
    def test_create_task_validation(self, client, payload):
        assert client.post("/api/tasks", json=payload).status_code == 422
