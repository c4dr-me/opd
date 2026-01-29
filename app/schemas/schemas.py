from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from app.models import TokenSource, TokenStatus


class DoctorBase(BaseModel):
    name: str
    speciality: str


class DoctorCreate(DoctorBase):
    pass


class DoctorResponse(DoctorBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TimeSlotBase(BaseModel):
    doctor_id: int
    start_time: datetime
    end_time: datetime
    max_capacity: int = Field(gt=0, description="Maximum capacity must be greater than 0")


class TimeSlotCreate(TimeSlotBase):
    pass


class TimeSlotResponse(TimeSlotBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TimeSlotDetail(TimeSlotResponse):
    tokens: List['TokenResponse'] = []

    class Config:
        from_attributes = True


class TokenBase(BaseModel):
    slot_id: int
    source_type: TokenSource
    patient_name: str
    request_id: Optional[str] = None  


class TokenCreate(TokenBase):
    pass


class TokenResponse(BaseModel):
    id: int
    slot_id: int
    source_type: TokenSource
    priority_level: int
    patient_name: str
    status: TokenStatus
    position_in_queue: int
    request_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TokenCheckIn(BaseModel):
    message: str


class TokenNoShow(BaseModel):
    message: str


class TokenCancel(BaseModel):
    message: str


class SystemStats(BaseModel):
    total_doctors: int
    total_slots: int
    total_tokens: int
    active_tokens: int
    waitlisted_tokens: int
    checked_in_tokens: int
    completed_tokens: int
    cancelled_tokens: int
    no_show_tokens: int

