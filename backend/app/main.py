import os, uuid, json
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from dotenv import load_dotenv
load_dotenv()

from .db import SessionLocal, User, Restaurant, Dish
from .auth import (
    get_db, hash_pw, verify_pw, make_token, current_user,
    user_from_token,
)
from . import tools, agent
from .mcp_server import mcp, current_user_ctx
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[STARTUP] running seed...", flush=True)
    try:
        from .seed import seed
        seed()
    except Exception as e:
        import traceback
        print("[STARTUP] seed failed:", e, flush=True)
        traceback.print_exc()

    async with mcp.session_manager.run():
        yield
app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.router.redirect_slashes = False
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


# ---------- Auth ----------
class SignupIn(BaseModel):
    email: str
    password: str
    name: str = ""
    city: str = ""
    address: str = ""
    diet: str = "nonveg"
    allergens: list[str] = []
    budget: float = 500

@app.post("/api/auth/signup")
def signup(body: SignupIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=body.email).first():
        raise HTTPException(400, "Email exists")
    u = User(
        email=body.email, password_hash=hash_pw(body.password),
        name=body.name, city=body.city, address=body.address,
        diet=body.diet, allergens=body.allergens, budget=body.budget,
    )
    db.add(u); db.commit(); db.refresh(u)
    return {"token": make_token(u.id), "user_id": u.id}

class LoginIn(BaseModel):
    email: str
    password: str

@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter_by(email=body.email).first()
    if not u or not verify_pw(body.password, u.password_hash):
        raise HTTPException(401, "Bad credentials")
    return {"token": make_token(u.id), "user_id": u.id}

# ---------- Eval token ----------
class EvalProfile(BaseModel):
    diet: str = "veg"
    allergens: list[str] = []
    city: str = "Bengaluru"
    budget: float = 500

@app.post("/api/eval/token")
def eval_token(body: EvalProfile, db: Session = Depends(get_db)):
    email = f"eval-{uuid.uuid4().hex[:10]}@twiggy.test"
    u = User(email=email, password_hash="x", name="Eval User",
             city=body.city, diet=body.diet,
             allergens=body.allergens, budget=body.budget)
    db.add(u); db.commit(); db.refresh(u)
    return {"token": make_token(u.id), "user_id": u.id}

# ---------- Commerce REST ----------
@app.get("/api/commerce/search")
def rest_search(cuisine: str | None = None,
                dish_keyword: str | None = None,
                max_price: float | None = None,
                min_rating: float | None = None,
                max_eta: int | None = None,
                min_spice: int | None = None,
                user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    return tools.search_restaurants(
        db, user, cuisine=cuisine, max_price=max_price,
        min_rating=min_rating, max_eta=max_eta,
        dish_keyword=dish_keyword, min_spice=min_spice)

@app.get("/api/commerce/menu/{rid}")
def rest_menu(rid: str, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    return tools.get_menu(db, user, rid)

@app.post("/api/commerce/cart/add")
def rest_add(dish_id: str, qty: int = 1,
             user: User = Depends(current_user),
             db: Session = Depends(get_db)):
    return tools.add_to_cart(db, user, dish_id, qty)

@app.post("/api/commerce/cart/remove")
def rest_remove(dish_id: str,
                user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    return tools.remove_from_cart(db, user, dish_id)

@app.post("/api/commerce/cart/clear")
def rest_clear(user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    return tools.clear_cart(db, user)

@app.get("/api/commerce/cart")
def rest_cart(user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    return tools.view_cart(db, user)

@app.post("/api/commerce/preview")
def rest_preview(force: bool = False,
                 user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return tools.preview_order(db, user, force=force)

@app.post("/api/commerce/order")
def rest_order(confirmation_id: str,
               user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    return tools.place_order(db, user, confirmation_id)

@app.get("/api/commerce/order/{oid}")
def rest_track(oid: int, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    return tools.track_order(db, user, oid)

@app.post("/api/commerce/order/{oid}/cancel")
def rest_cancel(oid: int, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    return tools.cancel_order(db, user, oid)

# ---------- Agent chat ----------
class ChatIn(BaseModel):
    history: list[dict]

@app.post("/api/chat")
def chat(body: ChatIn, user: User = Depends(current_user),
         db: Session = Depends(get_db)):
    return agent.run_agent(db, user, body.history)

# ---------- MCP mounted as middleware (no Mount = no path rewriting) ----------
mcp_app = mcp.streamable_http_app()

async def _send_401(send):
    await send({"type": "http.response.start", "status": 401,
                "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body",
                "body": b'{"error":"Unauthorized"}'})

@app.middleware("http")
async def mcp_middleware(request, call_next):
    if request.url.path.startswith("/mcp"):
        # Auth
        auth = request.headers.get("authorization", "")
        token = auth.replace("Bearer ", "").strip() if auth.startswith("Bearer ") else ""
        db = SessionLocal()
        try:
            user = user_from_token(token, db)
        except HTTPException:
            db.close()
            return JSONResponse({"error": "Unauthorized"}, status_code=401)

        reset = current_user_ctx.set(user)
        try:
            # Capture the sub-app's response
            response_start = {}
            response_body = []

            async def send_wrapper(message):
                if message["type"] == "http.response.start":
                    response_start["status"] = message["status"]
                    response_start["headers"] = message.get("headers", [])
                elif message["type"] == "http.response.body":
                    response_body.append(message.get("body", b""))

            new_scope = dict(request.scope)
            new_scope["path"] = "/mcp"
            new_scope["raw_path"] = b"/mcp"
            new_scope["root_path"] = ""
            # Bypass MCP DNS-rebinding check on Render/Cloudflare (fixes 421)
            new_scope["headers"] = [
                (k, v) if k.lower() != b"host" else (b"host", b"localhost:8000")
                for k, v in new_scope.get("headers", [])
            ]
            await mcp_app(new_scope, request.receive, send_wrapper)


            from starlette.responses import Response
            headers = {k.decode(): v.decode() for k, v in response_start.get("headers", [])}
            return Response(
                content=b"".join(response_body),
                status_code=response_start.get("status", 500),
                headers=headers,
            )
        finally:
            current_user_ctx.reset(reset)
            db.close()

    return await call_next(request)


@app.get("/health")
def health():
    return {"ok": True}


# ---------- Serve built frontend (single-service deploy) ----------
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")

if os.path.isdir(FRONTEND_DIST):
    _assets = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(_assets):
        app.mount("/assets", StaticFiles(directory=_assets), name="assets")

    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str):
        # Never intercept API/MCP/health paths
        if (full_path.startswith("api")
                or full_path.startswith("mcp")
                or full_path == "health"):
            return JSONResponse({"error": "Not found"}, status_code=404)
        index = os.path.join(FRONTEND_DIST, "index.html")
        if os.path.exists(index):
            return FileResponse(index)
        return JSONResponse({"error": "Frontend not built"}, status_code=500)