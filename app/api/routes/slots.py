from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from app.core.database import get_db
from app.models import TimeSlot, Doctor
from app.schemas import TimeSlotCreate, TimeSlotResponse, TimeSlotDetail

router = APIRouter(prefix="/slots", tags=["slots"])


@router.post("", response_model=TimeSlotResponse, status_code=201)
def create_slot(slot: TimeSlotCreate, db: Session = Depends(get_db)):
    """Create a new time slot"""
    doctor = db.query(Doctor).filter(Doctor.id == slot.doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=404, detail=f"Doctor {slot.doctor_id} not found")

    if slot.start_time >= slot.end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")

    db_slot = TimeSlot(**slot.dict())
    db.add(db_slot)
    db.commit()
    db.refresh(db_slot)
    return db_slot


@router.get("", response_model=List[TimeSlotResponse])
def list_slots(
    doctor_id: Optional[int] = Query(None, description="Filter by doctor ID"),
    db: Session = Depends(get_db)
):
    """List all time slots, optionally filtered by doctor"""
    query = db.query(TimeSlot)
    if doctor_id:
        query = query.filter(TimeSlot.doctor_id == doctor_id)
    slots = query.all()
    return slots


@router.get("/{slot_id}", response_model=TimeSlotDetail)
def get_slot(slot_id: int, db: Session = Depends(get_db)):
    """Get a specific slot by ID with all tokens"""
    slot = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail=f"Slot {slot_id} not found")
    return slot

