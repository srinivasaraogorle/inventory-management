"""
Tests for error handling: bad input must not crash the API.
"""
import threading

import pytest

import main
from mock_data import tasks


@pytest.fixture(autouse=True)
def clear_tasks():
    tasks.clear()
    yield
    tasks.clear()


class TestUnserializableInput:
    """Values that cannot be echoed back in a JSON error must still give a 422."""

    @pytest.mark.parametrize("url,body", [
        ("/api/restocking/orders", '{"budget": NaN}'),
        ("/api/restocking/orders", '{"budget": 1e400}'),
        ("/api/purchase-orders",
         '{"backlog_item_id":"1","supplier_name":"A","quantity":1,"unit_cost":1e400,"expected_delivery_date":"2025-10-20"}'),
        ("/api/tasks", '{"title":"\\ud800","priority":"high","dueDate":"2025-10-08"}'),
    ])
    def test_returns_422(self, client, url, body):
        response = client.post(url, content=body, headers={"Content-Type": "application/json"})
        assert response.status_code == 422
        assert response.json()["detail"]


class TestUnencodableNotes:
    def test_rejected_without_storing_an_order(self, client):
        body = ('{"backlog_item_id":"1","supplier_name":"A","quantity":1,"unit_cost":1,'
                '"expected_delivery_date":"2025-10-20","notes":"\\ud800"}')
        before = list(main.purchase_orders)
        try:
            response = client.post("/api/purchase-orders", content=body, headers={"Content-Type": "application/json"})
            assert response.status_code == 422
            assert main.purchase_orders == before
        finally:
            main.purchase_orders[:] = before


class TestUnencodableBacklogId:
    def test_returns_422(self, client):
        body = ('{"backlog_item_id":"\\ud800","supplier_name":"A","quantity":1,"unit_cost":1,'
                '"expected_delivery_date":"2025-10-20"}')
        response = client.post("/api/purchase-orders", content=body, headers={"Content-Type": "application/json"})
        assert response.status_code == 422


class TestConcurrentDelete:
    def test_overlapping_deletes_do_not_crash(self, client, monkeypatch):
        task_id = client.post("/api/tasks", json={"title": "x", "dueDate": "2025-10-08"}).json()["id"]
        real_find = main.find_task
        # Holds both requests between "find" and "remove" unless the endpoint serializes them
        barrier = threading.Barrier(2)

        def slow_find(found_id):
            task = real_find(found_id)
            try:
                barrier.wait(timeout=0.5)
            except threading.BrokenBarrierError:
                pass
            return task

        monkeypatch.setattr(main, "find_task", slow_find)
        statuses = []

        def delete():
            try:
                statuses.append(client.delete(f"/api/tasks/{task_id}").status_code)
            except Exception:
                statuses.append(500)

        threads = [threading.Thread(target=delete) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(statuses) == [200, 404]
