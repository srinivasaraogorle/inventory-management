"""
Tests for restocking API endpoints.
"""
from datetime import datetime, timedelta

import pytest

from mock_data import restocking_orders


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Submitted orders are held in process memory, so reset them between tests."""
    restocking_orders.clear()
    yield
    restocking_orders.clear()


def get_recommendations(client, budget):
    response = client.get(f"/api/restocking/recommendations?budget={budget}")
    assert response.status_code == 200
    return response.json()


class TestRestockingRecommendations:
    """Test suite for budget-based restocking recommendations."""

    def test_zero_budget_recommends_nothing(self, client):
        data = get_recommendations(client, 0)

        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["remaining_budget"] == 0
        assert data["max_budget"] > 0

    def test_max_budget_covers_all_demand_growth(self, client):
        max_budget = get_recommendations(client, 0)["max_budget"]
        data = get_recommendations(client, max_budget)
        forecasts = client.get("/api/demand").json()

        growth = {
            f["item_sku"]: f["forecasted_demand"] - f["current_demand"]
            for f in forecasts
            if f["forecasted_demand"] > f["current_demand"]
        }
        assert {i["sku"]: i["quantity"] for i in data["items"]} == growth
        assert abs(data["total_cost"] - max_budget) < 0.01
        assert data["remaining_budget"] == 0

    def test_items_ranked_by_growth_percentage(self, client):
        data = get_recommendations(client, 1000000)

        percentages = [
            (i["forecasted_demand"] - i["current_demand"]) / i["current_demand"]
            for i in data["items"]
        ]
        assert percentages == sorted(percentages, reverse=True)
        assert data["items"][0]["sku"] == "WDG-001"

    def test_falling_demand_is_excluded(self, client):
        data = get_recommendations(client, 1000000)

        assert "MTR-304" not in [i["sku"] for i in data["items"]]

    def test_partial_quantity_when_budget_is_short(self, client):
        # WDG-001 costs 45.00, so 100.00 buys 2 of the 150 needed
        data = get_recommendations(client, 100)
        first = data["items"][0]

        assert first["sku"] == "WDG-001"
        assert first["quantity"] == 2
        assert first["needed_quantity"] == 150

    def test_leftover_budget_goes_to_cheaper_items(self, client):
        # After 2 x WDG-001 there is 10.00 left, too little for GSK-203 (12.00)
        # but enough for one FLT-405 (8.50)
        data = get_recommendations(client, 100)

        assert [i["sku"] for i in data["items"]] == ["WDG-001", "FLT-405"]
        assert data["total_cost"] == 98.5
        assert data["remaining_budget"] == 1.5

    def test_exact_budget_is_not_lost_to_float_rounding(self, client):
        max_budget = get_recommendations(client, 0)["max_budget"]
        data = get_recommendations(client, max_budget)

        assert all(i["quantity"] == i["needed_quantity"] for i in data["items"])

    @pytest.mark.parametrize("budget", [1, 99.99, 500, 2500, 7777.77])
    def test_total_never_exceeds_budget(self, client, budget):
        data = get_recommendations(client, budget)

        assert data["total_cost"] <= budget
        assert abs(sum(i["line_total"] for i in data["items"]) - data["total_cost"]) < 0.01

    @pytest.mark.parametrize("query", ["", "?budget=-1", "?budget=abc", "?budget=inf", "?budget=1e308"])
    def test_invalid_budget_is_rejected(self, client, query):
        response = client.get(f"/api/restocking/recommendations{query}")

        assert response.status_code == 422


class TestRestockingOrders:
    """Test suite for submitting and listing restocking orders."""

    def test_no_orders_initially(self, client):
        response = client.get("/api/restocking/orders")

        assert response.status_code == 200
        assert response.json() == []

    def test_create_order_matches_recommendations(self, client):
        recommended = get_recommendations(client, 5000)
        response = client.post("/api/restocking/orders", json={"budget": 5000})

        assert response.status_code == 201
        order = response.json()
        assert order["order_number"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert order["budget"] == 5000
        assert order["total_cost"] == recommended["total_cost"]
        assert [(i["sku"], i["quantity"]) for i in order["items"]] == [
            (i["sku"], i["quantity"]) for i in recommended["items"]
        ]

    def test_order_lead_time_is_longest_item_lead_time(self, client):
        order = client.post("/api/restocking/orders", json={"budget": 1000000}).json()
        ordered_at = datetime.fromisoformat(order["order_date"])

        assert order["lead_time_days"] == max(i["lead_time_days"] for i in order["items"])
        assert datetime.fromisoformat(order["expected_delivery"]) == ordered_at + timedelta(
            days=order["lead_time_days"]
        )
        for item in order["items"]:
            assert datetime.fromisoformat(item["expected_delivery"]) == ordered_at + timedelta(
                days=item["lead_time_days"]
            )

    def test_orders_listed_newest_first(self, client):
        client.post("/api/restocking/orders", json={"budget": 100})
        client.post("/api/restocking/orders", json={"budget": 200})

        data = client.get("/api/restocking/orders").json()

        assert [o["order_number"] for o in data] == ["RST-0002", "RST-0001"]

    def test_order_with_nothing_affordable_is_rejected(self, client):
        response = client.post("/api/restocking/orders", json={"budget": 1})

        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert client.get("/api/restocking/orders").json() == []

    @pytest.mark.parametrize("body", [{}, {"budget": -5}, {"budget": "abc"}, {"budget": 1e308}])
    def test_invalid_order_body_is_rejected(self, client, body):
        response = client.post("/api/restocking/orders", json=body)

        assert response.status_code == 422

    def test_restocking_orders_do_not_change_customer_orders(self, client):
        before = len(client.get("/api/orders").json())
        client.post("/api/restocking/orders", json={"budget": 5000})

        assert len(client.get("/api/orders").json()) == before
