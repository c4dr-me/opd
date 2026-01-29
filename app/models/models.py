from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum, UniqueConstraint, func
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime
import enum

Base = declarative_base()


class TokenSource(enum.Enum):
    EMERGENCY = "EMERGENCY"
    PAID_PRIORITY = "PAID_PRIORITY"
    FOLLOW_UP = "FOLLOW_UP"
    ONLINE = "ONLINE"
    WALK_IN = "WALK_IN"


class TokenStatus(enum.Enum):
    ACTIVE = "ACTIVE"
    CHECKED_IN = "CHECKED_IN"
    WAITLISTED = "WAITLISTED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"


class Doctor(Base):
    __tablename__ = "doctors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    speciality = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now())

    slots = relationship("TimeSlot", back_populates="doctor", cascade="all, delete-orphan")


class TimeSlot(Base):
    __tablename__ = "time_slots"

    id = Column(Integer, primary_key=True, index=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    max_capacity = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=func.now())

    doctor = relationship("Doctor", back_populates="slots")
    tokens = relationship("Token", back_populates="slot", cascade="all, delete-orphan")


class Token(Base):
    __tablename__ = "tokens"

    id = Column(Integer, primary_key=True, index=True)
    slot_id = Column(Integer, ForeignKey("time_slots.id"), nullable=False)
    source_type = Column(SQLEnum(TokenSource), nullable=False)
    priority_level = Column(Integer, nullable=False)  # 5=Emergency, 4=Paid, 3=Follow-up, 2=Online, 1=Walk-in
    patient_name = Column(String, nullable=False)
    status = Column(SQLEnum(TokenStatus), nullable=False, default=TokenStatus.ACTIVE)
    position_in_queue = Column(Integer, nullable=False)
    request_id = Column(String, unique=True, nullable=True)  # For idempotency (online bookings)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    slot = relationship("TimeSlot", back_populates="tokens")

    __table_args__ = (
        UniqueConstraint('request_id', name='uq_token_request_id'),
    )

