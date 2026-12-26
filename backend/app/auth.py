import os
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, Header
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from .db import SessionLocal, User

SECRET = os.getenv("JWT_SECRET", "change-me")
print(f"[AUTH] boot SECRET len={len(SECRET)}", flush=True)
ALGO = "HS256"
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_pw(p: str) -> str:
    return pwd.hash(p)


def verify_pw(p: str, h: str) -> bool:
    return pwd.verify(p, h)


def make_token(user_id: int) -> str:
    payload = {"sub": str(user_id), "exp": datetime.utcnow() + timedelta(days=30)}
    token = jwt.encode(payload, SECRET, algorithm=ALGO)
    print(f"[AUTH] make_token uid={user_id} len={len(token)}", flush=True)
    return token


def user_from_token(token: str, db: Session) -> User:
    print(f"[AUTH] user_from_token token len={len(token)}", flush=True)
    try:
        payload = jwt.decode(token, SECRET, algorithms=[ALGO])
        uid = int(payload["sub"])
        print(f"[AUTH] decode OK uid={uid}", flush=True)
    except JWTError as e:
        print(f"[AUTH] JWTError: {e}", flush=True)
        raise HTTPException(401, "Invalid token")
    except (KeyError, ValueError) as e:
        print(f"[AUTH] payload err: {e}", flush=True)
        raise HTTPException(401, "Invalid token")
    user = db.query(User).get(uid)
    if not user:
        print(f"[AUTH] User {uid} not found in DB", flush=True)
        raise HTTPException(401, "User not found")
    print(f"[AUTH] user found: {user.email}", flush=True)
    return user


def current_user(
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing bearer token")
    return user_from_token(authorization.split(" ", 1)[1], db)