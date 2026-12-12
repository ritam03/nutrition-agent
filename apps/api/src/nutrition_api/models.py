"""Database tables (PRD "Core data model").

Notes:
- users.id is the Supabase auth user id; we never store email or phone here.
- Every child row cascades on user delete, so "delete my data" is one DELETE.
- The foods table lives in the built food database (nutrition_fooddb), searched in memory.
  log_items and profile/plan items keep the food id plus a copy of the nutrients at the
  time, so later data fixes never rewrite a user's history.
- Every table gets row-level security in the migration: Supabase exposes the public schema
  over its REST API, and RLS with no policies keeps it reachable only through this API.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _uuid() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def _user_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)  # Supabase auth user id
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(10))
    height_cm: Mapped[float] = mapped_column(Float)
    language: Mapped[str] = mapped_column(String(5))
    consent_terms_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consent_disclaimer_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consent_voice_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    keep_audio: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now(),
                                                 onupdate=func.now())


class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    type: Mapped[str] = mapped_column(String(10))  # lose | gain | maintain
    target_kg: Mapped[float | None] = mapped_column(Float)
    target_date: Mapped[date | None] = mapped_column(Date)
    pace: Mapped[str | None] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active|achieved|replaced
    # Engine output when the goal was set, with its audit trail (E13).
    targets: Mapped[dict | None] = mapped_column(JSON)
    engine_version: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = _created()


class FoodProfile(Base):
    __tablename__ = "food_profiles"
    __table_args__ = (UniqueConstraint("user_id", "version"),)

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    version: Mapped[int] = mapped_column(Integer)
    # The validated FoodProfile document (schemas.FoodProfileIn), minus meal items.
    data: Mapped[dict] = mapped_column(JSON)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = _created()

    items: Mapped[list["ProfileMealItem"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="ProfileMealItem.id")


class ProfileMealItem(Base):
    __tablename__ = "profile_meal_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("food_profiles.id", ondelete="CASCADE"), index=True)
    slot: Mapped[str] = mapped_column(String(20))
    day_type: Mapped[str] = mapped_column(String(10), default="all")  # all|weekday|weekend
    food_text: Mapped[str] = mapped_column(String(200))
    food_id: Mapped[str | None] = mapped_column(String(40))
    quantity: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(20))
    grams: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)

    profile: Mapped[FoodProfile] = relationship(back_populates="items")


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("user_id", "version"),)

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | superseded
    targets: Mapped[dict] = mapped_column(JSON)  # kcal, protein, fibre, water + audit
    pace_mode: Mapped[str] = mapped_column(String(12), default="gentle")  # gentle | full
    engine_version: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()

    items: Mapped[list["PlanItem"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="PlanItem.id")


class PlanItem(Base):
    __tablename__ = "plan_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"),
                                               index=True)
    day_type: Mapped[str] = mapped_column(String(10), default="all")
    slot: Mapped[str] = mapped_column(String(20))
    time: Mapped[str | None] = mapped_column(String(5))  # HH:MM
    food_id: Mapped[str] = mapped_column(String(40))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    grams: Mapped[float] = mapped_column(Float)
    change_tag: Mapped[str | None] = mapped_column(String(20))  # portion|cooking|swap|add|remove
    reason: Mapped[str | None] = mapped_column(Text)
    is_option: Mapped[bool] = mapped_column(Boolean, default=False)
    option_group: Mapped[int | None] = mapped_column(Integer)

    plan: Mapped[Plan] = relationship(back_populates="items")


class MealLog(Base):
    __tablename__ = "meal_logs"

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    date: Mapped[date] = mapped_column(Date, index=True)
    slot: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(10))  # tap|voice|text|assumed
    status: Mapped[str] = mapped_column(String(10))  # logged|partial|assumed
    raw_text: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now(),
                                                 onupdate=func.now())

    items: Mapped[list["LogItem"]] = relationship(
        back_populates="log", cascade="all, delete-orphan", order_by="LogItem.id")


class LogItem(Base):
    __tablename__ = "log_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    log_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_logs.id", ondelete="CASCADE"),
                                              index=True)
    food_id: Mapped[str] = mapped_column(String(40))
    food_name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    grams: Mapped[float] = mapped_column(Float)
    # Copy of the nutrients at log time, computed by the engine from the foods table.
    kcal: Mapped[float] = mapped_column(Float)
    protein_g: Mapped[float] = mapped_column(Float)
    carbs_g: Mapped[float] = mapped_column(Float)
    fat_g: Mapped[float] = mapped_column(Float)
    fibre_g: Mapped[float] = mapped_column(Float)
    sugar_g: Mapped[float] = mapped_column(Float)
    sodium_mg: Mapped[float] = mapped_column(Float)
    estimated: Mapped[bool] = mapped_column(Boolean, default=False)

    log: Mapped[MealLog] = relationship(back_populates="items")


class WeighIn(Base):
    __tablename__ = "weigh_ins"
    __table_args__ = (UniqueConstraint("user_id", "date"),)

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    date: Mapped[date] = mapped_column(Date)
    weight_kg: Mapped[float] = mapped_column(Float)
    waist_cm: Mapped[float | None] = mapped_column(Float)
    trend_kg: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = _created()


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    type: Mapped[str] = mapped_column(String(12))  # interview|log|review|chat
    status: Mapped[str] = mapped_column(String(12), default="open",
                                        server_default="open")  # open | complete
    transcript: Mapped[str] = mapped_column(Text, default="")  # voice (M7)
    # Chat turns: [{"role": "user"|"agent", "text": ...}]
    messages: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    extracted: Mapped[dict | None] = mapped_column(JSON)  # agent state, e.g. InterviewState
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now(),
                                                 onupdate=func.now())


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    type: Mapped[str] = mapped_column(String(30))
    trigger: Mapped[dict] = mapped_column(JSON)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    response: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    reason: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = _created()


class UserFood(Base):
    """Foods a user confirmed that aren't in the database (F3 'unknown foods')."""

    __tablename__ = "user_foods"

    id: Mapped[uuid.UUID] = _uuid()
    user_id: Mapped[uuid.UUID] = _user_fk()
    name: Mapped[str] = mapped_column(String(200))
    per_100g: Mapped[dict] = mapped_column(JSON)  # nutrients, estimated from ingredients
    ingredients: Mapped[list | None] = mapped_column(JSON)  # [[food_id, grams], ...]
    serving_grams: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = _created()
