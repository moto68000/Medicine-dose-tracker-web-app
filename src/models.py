"""
SQLAlchemy ORM models and Pydantic schemas for Medicine Dose Tracker.
"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()


# ==============================================================================
# SQLAlchemy ORM Models
# ==============================================================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    medicines = relationship("Medicine", back_populates="user", cascade="all, delete-orphan")
    dose_logs = relationship("DoseLog", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("ReminderNotification", back_populates="user", cascade="all, delete-orphan")


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), default="Tablet")  # Tablet, Capsule, Syrup, Drops, Injection, Inhaler
    dosage_amount = Column(String(100), nullable=False)  # e.g. "500", "1", "10"
    dosage_unit = Column(String(50), nullable=False)  # e.g. "mg", "tablet", "ml", "drops", "puffs"
    frequency = Column(String(100), nullable=False)  # e.g. "Every 8 hours", "Once daily", "Twice a day", "3 times a day", "As needed"
    times_of_day = Column(String(255), default="08:00")  # Comma-separated times e.g. "08:00, 16:00, 22:00"
    inventory_count = Column(Integer, default=30)  # Remaining pills/units
    low_inventory_alert = Column(Integer, default=5)
    instructions = Column(Text, nullable=True)  # e.g. "Take after meal with a full glass of water"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="medicines")
    dose_logs = relationship("DoseLog", back_populates="medicine", cascade="all, delete-orphan")
    notifications = relationship("ReminderNotification", back_populates="medicine", cascade="all, delete-orphan")


class DoseLog(Base):
    __tablename__ = "dose_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_time = Column(String(50), nullable=True)  # e.g. "2026-08-21 08:00"
    taken_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(50), default="taken")  # "taken", "missed", "skipped"
    dosage_logged = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)

    user = relationship("User", back_populates="dose_logs")
    medicine = relationship("Medicine", back_populates="dose_logs")


class ReminderNotification(Base):
    __tablename__ = "reminder_notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=True)
    message = Column(Text, nullable=False)
    channel = Column(String(50), default="in_app")  # "in_app", "email_simulated"
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="notifications")
    medicine = relationship("Medicine", back_populates="notifications")


# ==============================================================================
# Pydantic Schemas
# ==============================================================================

class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    created_at: datetime

    class Config:
        from_attributes = True


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class MedicineCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    category: str = "Tablet"
    dosage_amount: str = Field(..., min_length=1, max_length=50)
    dosage_unit: str = Field(..., min_length=1, max_length=50)
    frequency: str = Field(..., min_length=1, max_length=100)
    times_of_day: Optional[str] = "08:00"
    inventory_count: int = Field(30, ge=0)
    low_inventory_alert: int = Field(5, ge=0)
    instructions: Optional[str] = None
    is_active: bool = True


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    dosage_amount: Optional[str] = None
    dosage_unit: Optional[str] = None
    frequency: Optional[str] = None
    times_of_day: Optional[str] = None
    inventory_count: Optional[int] = None
    low_inventory_alert: Optional[int] = None
    instructions: Optional[str] = None
    is_active: Optional[bool] = None


class MedicineOut(BaseModel):
    id: int
    user_id: int
    name: str
    category: str
    dosage_amount: str
    dosage_unit: str
    frequency: str
    times_of_day: str
    inventory_count: int
    low_inventory_alert: int
    instructions: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DoseLogCreate(BaseModel):
    medicine_id: int
    scheduled_time: Optional[str] = None
    status: str = "taken"
    notes: Optional[str] = None


class DoseLogOut(BaseModel):
    id: int
    user_id: int
    medicine_id: int
    medicine_name: Optional[str] = None
    dosage_logged: Optional[str] = None
    scheduled_time: Optional[str]
    taken_at: datetime
    status: str
    notes: Optional[str]

    class Config:
        from_attributes = True


class ReminderOut(BaseModel):
    id: int
    medicine_id: Optional[int]
    message: str
    channel: str
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AdherenceStatsOut(BaseModel):
    total_active_medicines: int
    doses_taken_today: int
    total_doses_logged: int
    adherence_percentage: float
    low_inventory_warnings: List[str]
