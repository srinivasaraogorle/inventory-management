from datetime import date, datetime, timedelta
from itertools import count
from threading import Lock
from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Annotated, List, Literal, Optional
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders, restocking_orders, tasks

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc: RequestValidationError):
    """Report validation errors without echoing the rejected value"""
    # The default handler includes the input, and values such as NaN, Infinity or a lone
    # surrogate cannot be written as JSON, which turned a 422 into a 500
    detail = [{"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    unit_cost: float
    lead_time_days: int

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False
    purchase_order_id: Optional[str] = None

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

# Text that must still have content after surrounding whitespace is removed
NonBlankStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

def require_encodable(value: str) -> str:
    """Reject text, such as a lone surrogate, that cannot be written back out as JSON"""
    # Accepting it would store a record that makes every later response containing it fail
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Text contains invalid characters")
    return value

EncodableStr = Annotated[str, AfterValidator(require_encodable)]

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: EncodableStr
    supplier_name: NonBlankStr
    quantity: int = Field(gt=0)
    unit_cost: float = Field(gt=0, allow_inf_nan=False)
    expected_delivery_date: date
    notes: Optional[EncodableStr] = None

class Task(BaseModel):
    id: str
    title: str
    priority: str
    # camelCase to match the shape the frontend already uses for tasks
    dueDate: str
    status: str

class CreateTaskRequest(BaseModel):
    title: NonBlankStr
    priority: Literal["high", "medium", "low"] = "medium"
    dueDate: date

# Guards the "one purchase order per backlog item" check against concurrent requests
purchase_order_lock = Lock()

# A counter, not len(tasks) + 1, so ids are never reused after a delete. The "task-" prefix
# keeps them distinct from the integer ids of the tasks built into the frontend, which the UI
# tells apart by id alone.
task_numbers = count(1)
# Sync endpoints run in a thread pool, so finding a task and changing it must not interleave
task_lock = Lock()

class RestockingRecommendation(BaseModel):
    sku: str
    name: str
    trend: str
    current_demand: int
    forecasted_demand: int
    needed_quantity: int
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int

class RestockingRecommendations(BaseModel):
    budget: float
    total_cost: float
    remaining_budget: float
    max_budget: float
    items: List[RestockingRecommendation]

class RestockingOrderItem(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int
    expected_delivery: str

class RestockingOrder(BaseModel):
    id: str
    order_number: str
    status: str
    order_date: str
    lead_time_days: int
    expected_delivery: str
    budget: float
    total_cost: float
    items: List[RestockingOrderItem]

# Upper bound on budgets: far above any real order, and keeps the cents conversion from overflowing
MAX_BUDGET = 1e12

# FastAPI runs sync endpoints in a thread pool, so numbering and saving an order must not interleave
restocking_lock = Lock()

class CreateRestockingOrderRequest(BaseModel):
    budget: float = Field(ge=0, le=MAX_BUDGET, allow_inf_nan=False)

def to_cents(amount: float) -> int:
    """Convert a currency amount to whole cents, rounding fractions of a cent down."""
    # The small offset stops values such as 0.29 * 100 = 28.999999999999996 losing a cent
    return int(amount * 100 + 1e-6)

def build_recommendations(budget: float) -> dict:
    """Pick restock quantities that cover forecasted demand growth within a budget."""
    # Only items whose demand is forecast to rise need restocking
    growing = [f for f in demand_forecasts if f["forecasted_demand"] > f["current_demand"]]
    # Fastest relative growth first; SKU breaks ties so results are repeatable
    growing.sort(key=lambda f: (
        -(f["forecasted_demand"] - f["current_demand"]) / max(f["current_demand"], 1),
        f["item_sku"]
    ))

    # All money math is done in integer cents to avoid float rounding errors
    budget_cents = to_cents(budget)
    remaining_cents = budget_cents
    max_cents = 0
    items = []

    for forecast in growing:
        needed = forecast["forecasted_demand"] - forecast["current_demand"]
        unit_cents = to_cents(forecast["unit_cost"])
        max_cents += needed * unit_cents

        # Buy as much of the growth as the remaining budget allows. An unaffordable
        # item is skipped rather than ending the loop, so cheaper ones can still fit.
        quantity = min(needed, remaining_cents // unit_cents)
        if quantity == 0:
            continue

        line_cents = quantity * unit_cents
        remaining_cents -= line_cents
        items.append({
            "sku": forecast["item_sku"],
            "name": forecast["item_name"],
            "trend": forecast["trend"],
            "current_demand": forecast["current_demand"],
            "forecasted_demand": forecast["forecasted_demand"],
            "needed_quantity": needed,
            "quantity": quantity,
            "unit_cost": forecast["unit_cost"],
            "line_total": line_cents / 100,
            "lead_time_days": forecast["lead_time_days"]
        })

    return {
        "budget": budget_cents / 100,
        "total_cost": (budget_cents - remaining_cents) / 100,
        "remaining_budget": remaining_cents / 100,
        # Cost of covering all growth, used as the upper end of the budget slider
        "max_budget": max_cents / 100,
        "items": items
    }

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        po = find_purchase_order(item["id"])
        item_dict["has_purchase_order"] = po is not None
        item_dict["purchase_order_id"] = po["id"] if po else None
        result.append(item_dict)
    return result

def find_purchase_order(backlog_item_id: str) -> Optional[dict]:
    return next((po for po in purchase_orders if po["backlog_item_id"] == backlog_item_id), None)

@app.post("/api/purchase-orders", response_model=PurchaseOrder, status_code=201)
def create_purchase_order(request: CreatePurchaseOrderRequest):
    """Create a purchase order for a backlog item"""
    if not any(item["id"] == request.backlog_item_id for item in backlog_items):
        raise HTTPException(status_code=404, detail="Backlog item not found")

    with purchase_order_lock:
        if find_purchase_order(request.backlog_item_id):
            raise HTTPException(status_code=409, detail="A purchase order already exists for this backlog item")

        order = {
            **request.model_dump(mode="json"),
            "id": f"PO-{len(purchase_orders) + 1:04d}",
            "status": "Pending",
            "created_date": datetime.now().replace(microsecond=0).isoformat()
        }
        purchase_orders.append(order)
    return order

@app.get("/api/purchase-orders/{backlog_item_id}", response_model=PurchaseOrder)
def get_purchase_order(backlog_item_id: str):
    """Get the purchase order for a backlog item"""
    order = find_purchase_order(backlog_item_id)
    if not order:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return order

def find_task(task_id: str) -> dict:
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """Get tasks, newest first"""
    return tasks

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a pending task"""
    task = {**request.model_dump(mode="json"), "id": f"task-{next(task_numbers)}", "status": "pending"}
    tasks.insert(0, task)
    return task

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Switch a task between pending and completed"""
    with task_lock:
        task = find_task(task_id)
        task["status"] = "completed" if task["status"] == "pending" else "pending"
    return task

@app.delete("/api/tasks/{task_id}", response_model=Task)
def delete_task(task_id: str):
    """Delete a task and return it"""
    with task_lock:
        task = find_task(task_id)
        tasks.remove(task)
    return task

@app.get("/api/restocking/recommendations", response_model=RestockingRecommendations)
def get_restocking_recommendations(budget: float = Query(ge=0, le=MAX_BUDGET, allow_inf_nan=False)):
    """Recommend items to restock within the given budget"""
    return build_recommendations(budget)

@app.get("/api/restocking/orders", response_model=List[RestockingOrder])
def get_restocking_orders():
    """Get submitted restocking orders, newest first"""
    return list(reversed(restocking_orders))

@app.post("/api/restocking/orders", response_model=RestockingOrder, status_code=201)
def create_restocking_order(request: CreateRestockingOrderRequest):
    """Submit a restocking order for the items recommended at this budget"""
    # Items and prices are recomputed here so the client cannot supply its own
    recommendation = build_recommendations(request.budget)
    if not recommendation["items"]:
        raise HTTPException(status_code=400, detail="Budget is too small to order any items")

    ordered_at = datetime.now().replace(microsecond=0)

    def delivery_date(days: int) -> str:
        return (ordered_at + timedelta(days=days)).isoformat()

    items = [
        {
            **{key: item[key] for key in ("sku", "name", "quantity", "unit_cost", "line_total", "lead_time_days")},
            "expected_delivery": delivery_date(item["lead_time_days"])
        }
        for item in recommendation["items"]
    ]
    # The order is complete only when its slowest item arrives
    lead_time_days = max(item["lead_time_days"] for item in items)
    with restocking_lock:
        number = len(restocking_orders) + 1

        order = {
            "id": str(number),
            "order_number": f"RST-{number:04d}",
            "status": "Submitted",
            "order_date": ordered_at.isoformat(),
            "lead_time_days": lead_time_days,
            "expected_delivery": delivery_date(lead_time_days),
            "budget": recommendation["budget"],
            "total_cost": recommendation["total_cost"],
            "items": items
        }
        restocking_orders.append(order)
    return order

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports():
    """Get quarterly performance reports"""
    # Calculate quarterly statistics from orders
    quarters = {}

    for order in orders:
        order_date = order.get('order_date', '')
        # Determine quarter
        if '2025-01' in order_date or '2025-02' in order_date or '2025-03' in order_date:
            quarter = 'Q1-2025'
        elif '2025-04' in order_date or '2025-05' in order_date or '2025-06' in order_date:
            quarter = 'Q2-2025'
        elif '2025-07' in order_date or '2025-08' in order_date or '2025-09' in order_date:
            quarter = 'Q3-2025'
        elif '2025-10' in order_date or '2025-11' in order_date or '2025-12' in order_date:
            quarter = 'Q4-2025'
        else:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Calculate averages and fulfillment rate
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort by quarter
    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends():
    """Get month-over-month trends"""
    months = {}

    for order in orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month = order_date[:7]  # Gets YYYY-MM

        if month not in months:
            months[month] = {
                'month': month,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month]['order_count'] += 1
        months[month]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
