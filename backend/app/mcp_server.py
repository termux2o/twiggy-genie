import json
from contextvars import ContextVar
from mcp.server.fastmcp import FastMCP
from .db import SessionLocal
from .auth import user_from_token  # noqa: F401 (kept for middleware)
from . import tools

current_user_ctx: ContextVar = ContextVar("current_user", default=None)
mcp = FastMCP("twiggy-genie")


def _db_and_user():
    user = current_user_ctx.get()
    if not user:
        raise RuntimeError("Unauthenticated MCP request")
    return SessionLocal(), user


@mcp.tool()
def list_cuisines() -> str:
    """List all available cuisines in the user's city."""
    db, user = _db_and_user()
    return json.dumps(tools.list_cuisines(db, user))


@mcp.tool()
def search_restaurants(
    cuisine: str | None = None,
    dish_keyword: str | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    max_eta: int | None = None,
    min_spice: int | None = None,
) -> str:
    """Search open restaurants. Use dish_keyword to match dish names."""
    db, user = _db_and_user()
    return json.dumps(tools.search_restaurants(
        db, user, cuisine=cuisine, max_price=max_price,
        min_rating=min_rating, max_eta=max_eta,
        dish_keyword=dish_keyword, min_spice=min_spice))


@mcp.tool()
def get_menu(restaurant_id: str) -> str:
    """Get dishes for a restaurant, with compatibility flags for the user."""
    db, user = _db_and_user()
    return json.dumps(tools.get_menu(db, user, restaurant_id))


@mcp.tool()
def add_to_cart(dish_id: str, qty: int = 1) -> str:
    """Add a dish to the user's cart (guardrails apply)."""
    db, user = _db_and_user()
    return json.dumps(tools.add_to_cart(db, user, dish_id, qty))


@mcp.tool()
def view_cart() -> str:
    """View current cart contents."""
    db, user = _db_and_user()
    return json.dumps(tools.view_cart(db, user))


@mcp.tool()
def preview_order(force: bool = False) -> str:
    """Validate cart and return confirmation id. Use force=true after user
    confirms a >₹2000 order."""
    db, user = _db_and_user()
    return json.dumps(tools.preview_order(db, user, force=force))


@mcp.tool()
def place_order(confirmation_id: str) -> str:
    """Place an order. Requires a valid confirmation id from preview_order."""
    db, user = _db_and_user()
    return json.dumps(tools.place_order(db, user, confirmation_id))


@mcp.tool()
def track_order(order_id: int) -> str:
    """Track an order's status."""
    db, user = _db_and_user()
    return json.dumps(tools.track_order(db, user, order_id))


@mcp.tool()
def cancel_order(order_id: int) -> str:
    """Cancel an order if still cancellable."""
    db, user = _db_and_user()
    return json.dumps(tools.cancel_order(db, user, order_id))


@mcp.tool()
def remove_from_cart(dish_id: str) -> str:
    """Remove one dish from the cart."""
    db, user = _db_and_user()
    return json.dumps(tools.remove_from_cart(db, user, dish_id))


@mcp.tool()
def clear_cart() -> str:
    """Empty the cart."""
    db, user = _db_and_user()
    return json.dumps(tools.clear_cart(db, user))