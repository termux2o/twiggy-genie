import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Boolean,
    DateTime, ForeignKey, Text, JSON
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    name = Column(String, default="")
    address = Column(String, default="")
    city = Column(String, default="")
    diet = Column(String, default="nonveg")        # veg | nonveg | jain | eggetarian
    allergens = Column(JSON, default=list)
    budget = Column(Float, default=500)

class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String, primary_key=True)          # ← was Integer
    name = Column(String)
    cuisine = Column(String)
    city = Column(String)
    rating = Column(Float)
    latitude = Column(Float, default=0)
    longitude = Column(Float, default=0)
    description = Column(Text, default="")
    is_closed = Column(Boolean, default=False)


class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String, primary_key=True)          # ← was Integer
    restaurant_id = Column(String, ForeignKey("restaurants.id"))   # ← was Integer
    name = Column(String)
    price = Column(Float)
    veg = Column(Boolean, default=True)
    jain = Column(Boolean, default=False)
    spice_level = Column(Integer, default=1)
    allergens = Column(JSON, default=list)
    prep_time = Column(Integer, default=15)
    description = Column(Text, default="")
class CartItem(Base):
    __tablename__ = "cart_items"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    dish_id = Column(String, ForeignKey("dishes.id"))    # ← String
    qty = Column(Integer, default=1)


class Confirmation(Base):
    __tablename__ = "confirmations"
    id = Column(String, primary_key=True)
    user_id = Column(Integer)
    restaurant_id = Column(String)                       # ← String
    items = Column(JSON)
    total = Column(Float)
    expires_at = Column(DateTime)
    used = Column(Boolean, default=False)


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    restaurant_id = Column(String)                       # ← String
    items = Column(JSON)
    total = Column(Float)
    status = Column(String, default="PLACED")
    created_at = Column(DateTime, default=datetime.utcnow)
    eta_minutes = Column(Integer, default=30)

Base.metadata.create_all(bind=engine)