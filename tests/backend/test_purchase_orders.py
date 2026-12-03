"""
Tests for purchase order API endpoints.
"""
import pytest

from mock_data import purchase_orders


@pytest.fixture(autouse=True)
def reset_purchase_orders():
    """Purchase orders are held in process memory, so restore them between tests."""
    original = list(purchase_orders)
    purchase_orders.clear()
    yield
    purchase_orders[:] = original


def payload(**overrides):
    data = {
        "backlog_item_id": "1",
        "supplier_name": "Acme Supply",
        "quantity": 350,
        "unit_cost": 12.5,
        "expected_delivery_date": "2025-10-20",
    }
    data.update(overrides)
    return data


def backlog_item(client, item_id="1"):
    return next(i for i in client.get("/api/backlog").json() if i["id"] == item_id)


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        response = client.post("/api/purchase-orders", json=payload(notes="Rush"))
        assert response.status_code == 201

        order = response.json()
        assert order["id"]
        assert order["backlog_item_id"] == "1"
        assert order["supplier_name"] == "Acme Supply"
        assert order["quantity"] == 350
        assert order["unit_cost"] == 12.5
        assert order["expected_delivery_date"] == "2025-10-20"
        assert order["status"] == "Pending"
        assert order["created_date"]
        assert order["notes"] == "Rush"

    def test_backlog_reflects_purchase_order(self, client):
        assert backlog_item(client)["purchase_order_id"] is None

        order_id = client.post("/api/purchase-orders", json=payload()).json()["id"]

        item = backlog_item(client)
        assert item["has_purchase_order"] is True
        assert item["purchase_order_id"] == order_id

    def test_get_purchase_order_by_backlog_item(self, client):
        created = client.post("/api/purchase-orders", json=payload()).json()

        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 200
        assert response.json() == created

    def test_get_nonexistent_purchase_order(self, client):
        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_unknown_backlog_item(self, client):
        response = client.post("/api/purchase-orders", json=payload(backlog_item_id="999"))
        assert response.status_code == 404

    def test_duplicate_purchase_order_rejected(self, client):
        assert client.post("/api/purchase-orders", json=payload()).status_code == 201
        assert client.post("/api/purchase-orders", json=payload()).status_code == 409

    @pytest.mark.parametrize("overrides", [
        {"supplier_name": "  "},
        {"quantity": 0},
        {"unit_cost": 0},
        {"expected_delivery_date": "soon"},
    ])
    def test_create_purchase_order_validation(self, client, overrides):
        response = client.post("/api/purchase-orders", json=payload(**overrides))
        assert response.status_code == 422
