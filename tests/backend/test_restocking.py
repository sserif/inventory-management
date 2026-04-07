"""Tests for restocking recommendation and order endpoints."""
import sys
from pathlib import Path

server_path = Path(__file__).parent.parent.parent / "server"
sys.path.insert(0, str(server_path))

from main import restocking_orders


def setup_function():
    """Clear restocking orders before each test."""
    restocking_orders.clear()


def test_get_recommendations_returns_items(client):
    """Recommendations endpoint returns items sorted by demand gap."""
    response = client.get("/api/restocking/recommendations?budget=100000")
    assert response.status_code == 200
    data = response.json()
    assert "recommendations" in data
    assert "summary" in data
    assert len(data["recommendations"]) > 0

    # Verify sorted by demand gap descending
    gaps = [r["demand_gap"] for r in data["recommendations"]]
    assert gaps == sorted(gaps, reverse=True)


def test_get_recommendations_respects_budget(client):
    """Small budget should limit the number of items returned."""
    response = client.get("/api/restocking/recommendations?budget=100")
    assert response.status_code == 200
    data = response.json()
    summary = data["summary"]
    assert summary["total_cost"] <= 100
    assert summary["budget_remaining"] >= 0


def test_get_recommendations_default_budget(client):
    """Default budget of 50000 is used when not specified."""
    response = client.get("/api/restocking/recommendations")
    assert response.status_code == 200
    data = response.json()
    assert data["summary"]["total_cost"] + data["summary"]["budget_remaining"] == 50000


def test_recommendations_have_required_fields(client):
    """Each recommendation has all required fields."""
    response = client.get("/api/restocking/recommendations?budget=100000")
    data = response.json()
    required_fields = [
        "item_sku", "item_name", "current_demand", "forecasted_demand",
        "demand_gap", "unit_cost", "restock_quantity", "total_cost",
        "category", "lead_time_days", "trend"
    ]
    for rec in data["recommendations"]:
        for field in required_fields:
            assert field in rec, f"Missing field: {field}"


def test_recommendations_exclude_decreasing_demand(client):
    """Items with forecasted < current demand should not appear."""
    response = client.get("/api/restocking/recommendations?budget=100000")
    data = response.json()
    for rec in data["recommendations"]:
        assert rec["demand_gap"] > 0


def test_unmatched_sku_gets_default_cost(client):
    """Items without inventory match get default unit cost of 25.0."""
    response = client.get("/api/restocking/recommendations?budget=100000")
    data = response.json()
    # WDG-001 is not in inventory, should have default cost
    wdg = next((r for r in data["recommendations"] if r["item_sku"] == "WDG-001"), None)
    if wdg:
        assert wdg["unit_cost"] == 25.0
        assert wdg["category"] == "General"


def test_matched_sku_gets_inventory_cost(client):
    """PSU-501 exists in inventory and should use its actual cost."""
    response = client.get("/api/restocking/recommendations?budget=100000")
    data = response.json()
    psu = next((r for r in data["recommendations"] if r["item_sku"] == "PSU-501"), None)
    if psu:
        assert psu["unit_cost"] == 18.99
        assert psu["category"] == "Power Supplies"
        assert psu["lead_time_days"] == 10


def test_create_restocking_order(client):
    """POST creates a restocking order with correct fields."""
    order_data = {
        "items": [
            {"item_sku": "WDG-001", "item_name": "Industrial Widget Type A",
             "restock_quantity": 150, "unit_cost": 25.0, "total_cost": 3750.0,
             "category": "General", "lead_time_days": 14}
        ],
        "total_cost": 3750.0
    }
    response = client.post("/api/restocking/orders", json=order_data)
    assert response.status_code == 200
    order = response.json()
    assert order["order_number"].startswith("RST-2026-")
    assert order["status"] == "Submitted"
    assert order["total_cost"] == 3750.0
    assert order["lead_time_days"] == 14
    assert "submitted_date" in order
    assert "expected_delivery" in order


def test_get_restocking_orders(client):
    """GET returns previously submitted orders."""
    # First create an order
    order_data = {
        "items": [{"item_sku": "X", "item_name": "Test", "restock_quantity": 1,
                    "unit_cost": 10.0, "total_cost": 10.0, "category": "General",
                    "lead_time_days": 14}],
        "total_cost": 10.0
    }
    client.post("/api/restocking/orders", json=order_data)

    response = client.get("/api/restocking/orders")
    assert response.status_code == 200
    orders = response.json()
    assert len(orders) >= 1
    assert orders[0]["status"] == "Submitted"


def test_restocking_order_sequential_numbers(client):
    """Multiple orders get sequential order numbers."""
    order_data = {
        "items": [{"item_sku": "A", "item_name": "A", "restock_quantity": 1,
                    "unit_cost": 1.0, "total_cost": 1.0, "category": "General",
                    "lead_time_days": 7}],
        "total_cost": 1.0
    }
    r1 = client.post("/api/restocking/orders", json=order_data).json()
    r2 = client.post("/api/restocking/orders", json=order_data).json()
    assert r1["order_number"] == "RST-2026-0001"
    assert r2["order_number"] == "RST-2026-0002"
