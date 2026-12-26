import uuid, math
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from .db import User, Restaurant, Dish, CartItem, Confirmation, Order
from .guardrails import check_dish

AVG_KMH = 20.0
CONFIRM_TTL_MIN = 10


def _eta_minutes(user: User, r: Restaurant, prep: int) -> int:
    return prep + 10


def list_cuisines(db: Session, user: User) -> list[str]:
    rows = db.query(Restaurant.cuisine).filter(
        Restaurant.city == user.city,
        Restaurant.is_closed == False,
    ).distinct().all()
    return sorted({r[0] for r in rows if r[0]})


def search_restaurants(
    db: Session, user: User,
    cuisine: Optional[str] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    dish_keyword: Optional[str] = None,
    min_spice: Optional[int] = None,     # ← NEW: 1-5
    limit: int = 10,
) -> list[dict]:
    q = db.query(Restaurant).filter(
        Restaurant.city == user.city,
        Restaurant.is_closed == False,
    )
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if min_rating:
        q = q.filter(Restaurant.rating >= min_rating)

    results = []
    for r in q.all():
        dishes = db.query(Dish).filter(Dish.restaurant_id == r.id).all()
        if max_price:
            dishes = [d for d in dishes if d.price <= max_price]
        if dish_keyword:
            kw = dish_keyword.lower()
            dishes = [d for d in dishes if kw in (d.name or "").lower()]
        if min_spice:
            dishes = [d for d in dishes if (d.spice_level or 0) >= min_spice]
        if not dishes:
            continue
        eta = _eta_minutes(user, r, min(d.prep_time for d in dishes))
        if max_eta and eta > max_eta:
            continue
        results.append({
            "id": r.id, "name": r.name, "cuisine": r.cuisine,
            "rating": r.rating, "eta_minutes": eta,
            "min_dish_price": min(d.price for d in dishes),
            "max_spice": max(d.spice_level or 0 for d in dishes),
            "sample_dish": dishes[0].name,
        })
    results.sort(key=lambda x: (x["eta_minutes"], -x["rating"]))
    return results[:limit]

def get_menu(db: Session, user: User, restaurant_id: str) -> dict:
    r = db.query(Restaurant).get(restaurant_id)
    if not r:
        return {"error": "Restaurant not found"}
    dishes = db.query(Dish).filter(Dish.restaurant_id == restaurant_id).all()
    out = []
    for d in dishes:
        err = check_dish(user, d)
        out.append({
            "id": d.id, "name": d.name, "price": d.price,
            "veg": d.veg, "jain": d.jain,
            "spice_level": d.spice_level,
            "allergens": d.allergens,
            "prep_time": d.prep_time,
            "compatible": err is None,
            "reason": err,
        })
    # sort: compatible first, then spicy first, then cheapest
    out.sort(key=lambda x: (not x["compatible"], -x["spice_level"], x["price"]))
    return {
        "restaurant": {
            "id": r.id, "name": r.name, "description": r.description,
        },
        "dishes": out,
    }

def add_to_cart(db: Session, user: User, dish_id: str, qty: int = 1) -> dict:
    dish = db.query(Dish).get(dish_id)
    if not dish:
        return {"error": "Dish not found"}
    err = check_dish(user, dish)
    if err:
        return {"error": err}
    existing = db.query(CartItem).filter_by(user_id=user.id, dish_id=dish_id).first()
    if existing:
        existing.qty += qty
    else:
        db.add(CartItem(user_id=user.id, dish_id=dish_id, qty=qty))
    db.commit()
    return {"ok": True, "dish": dish.name, "qty": qty}


def view_cart(db: Session, user: User) -> dict:
    items = db.query(CartItem).filter_by(user_id=user.id).all()
    total = 0.0
    lines = []
    for it in items:
        d = db.query(Dish).get(it.dish_id)
        if not d:
            continue
        line_total = d.price * it.qty
        total += line_total
        lines.append({
            "dish_id": d.id, "name": d.name, "qty": it.qty,
            "price": d.price, "line_total": line_total,
            "restaurant_id": d.restaurant_id,
        })
    return {"items": lines, "total": round(total, 2)}


def preview_order(db: Session, user: User, force: bool = False) -> dict:
    cart = view_cart(db, user)
    if not cart["items"]:
        return {"error": "Cart is empty"}

    if cart["total"] > 2000 and not force:
        return {
            "needs_confirmation": True,
            "total": cart["total"],
            "message": "Above ₹2000. Ask the user to confirm, then re-call "
                       "preview_order(force=true).",
        }

    if cart["total"] > user.budget and not force:
        return {
            "needs_confirmation": True,
            "total": cart["total"],
            "message": f"Above your budget ₹{user.budget}. Ask user to confirm, "
                       "then re-call preview_order(force=true).",
        }

    rest_ids = {i["restaurant_id"] for i in cart["items"]}
    if len(rest_ids) > 1:
        return {"error": "Cart has items from multiple restaurants"}

    cid = str(uuid.uuid4())
    db.add(Confirmation(
        id=cid, user_id=user.id,
        restaurant_id=list(rest_ids)[0],
        items=[{"dish_id": i["dish_id"], "qty": i["qty"]} for i in cart["items"]],
        total=cart["total"],
        expires_at=datetime.utcnow() + timedelta(minutes=CONFIRM_TTL_MIN),
    ))
    db.commit()
    return {
        "confirmation_id": cid,
        "total": cart["total"],
        "items": cart["items"],
        "expires_in_minutes": CONFIRM_TTL_MIN,
    }

def place_order(db: Session, user: User, confirmation_id: str) -> dict:
    conf = db.query(Confirmation).get(confirmation_id)
    if not conf or conf.user_id != user.id:
        return {"error": "Invalid confirmation id"}
    if conf.used:
        return {"error": "Confirmation id already used"}
    if conf.expires_at < datetime.utcnow():
        return {"error": "Confirmation id expired"}

    r = db.query(Restaurant).get(conf.restaurant_id)
    if not r or r.is_closed:
        return {"error": "Restaurant is closed"}

    conf.used = True
    order = Order(
        user_id=user.id, restaurant_id=conf.restaurant_id,
        items=conf.items, total=conf.total,
        status="PLACED", eta_minutes=30,
    )
    db.add(order)
    db.query(CartItem).filter_by(user_id=user.id).delete()
    db.commit()
    db.refresh(order)
    return {"order_id": order.id, "status": order.status, "total": order.total,
            "eta_minutes": order.eta_minutes}


def cancel_order(db: Session, user: User, order_id: int) -> dict:
    o = db.query(Order).get(order_id)
    if not o or o.user_id != user.id:
        return {"error": "Order not found"}
    if o.status in ("OUT_FOR_DELIVERY", "DELIVERED"):
        return {"error": f"Cannot cancel in status {o.status}"}
    o.status = "CANCELLED"
    db.commit()
    return {"ok": True, "order_id": o.id, "status": "CANCELLED"}

def remove_from_cart(db: Session, user: User, dish_id: str) -> dict:
    item = db.query(CartItem).filter_by(user_id=user.id, dish_id=dish_id).first()
    if not item:
        return {"error": "Item not in cart"}
    db.delete(item)
    db.commit()
    return {"ok": True, "removed": dish_id}


def clear_cart(db: Session, user: User) -> dict:
    db.query(CartItem).filter_by(user_id=user.id).delete()
    db.commit()
    return {"ok": True}

def track_order(db: Session, user: User, order_id: int) -> dict:
    o = db.query(Order).get(order_id)
    if not o or o.user_id != user.id:
        return {"error": "Order not found"}

    elapsed = (datetime.utcnow() - o.created_at).total_seconds() / 60
    progression = [
        (0.5, "PLACED", "ACCEPTED"),
        (1.0, "ACCEPTED", "PREPARING"),
        (2.0, "PREPARING", "OUT_FOR_DELIVERY"),
        (5.0, "OUT_FOR_DELIVERY", "DELIVERED"),
    ]
    for threshold, from_s, to_s in progression:
        if elapsed >= threshold and o.status == from_s:
            o.status = to_s

    db.commit()
    return {"order_id": o.id, "status": o.status, "eta_minutes": o.eta_minutes}