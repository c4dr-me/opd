from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db, init_db
from app.api.routes import doctors, slots, tokens
from app.models import Doctor, TimeSlot, Token, TokenStatus
from app.schemas import SystemStats

# Initialize FastAPI app
app = FastAPI(
    title="OPD Token Allocation Engine",
    description="A token allocation system for hospital OPD with elastic capacity management",
    version="1.0.0"
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    init_db()


# Include routers
app.include_router(doctors.router, prefix="/api")
app.include_router(slots.router, prefix="/api")
app.include_router(tokens.router, prefix="/api")


@app.get("/")
def root():
    """Root endpoint"""
    return {
        "message": "OPD Token Allocation Engine API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/api/stats", response_model=SystemStats)
def get_stats(db: Session = Depends(get_db)):
    """Get system statistics"""
    total_doctors = db.query(Doctor).count()
    total_slots = db.query(TimeSlot).count()
    total_tokens = db.query(Token).count()
    active_tokens = db.query(Token).filter(Token.status == TokenStatus.ACTIVE).count()
    waitlisted_tokens = db.query(Token).filter(Token.status == TokenStatus.WAITLISTED).count()
    checked_in_tokens = db.query(Token).filter(Token.status == TokenStatus.CHECKED_IN).count()
    completed_tokens = db.query(Token).filter(Token.status == TokenStatus.COMPLETED).count()
    cancelled_tokens = db.query(Token).filter(Token.status == TokenStatus.CANCELLED).count()
    no_show_tokens = db.query(Token).filter(Token.status == TokenStatus.NO_SHOW).count()

    return SystemStats(
        total_doctors=total_doctors,
        total_slots=total_slots,
        total_tokens=total_tokens,
        active_tokens=active_tokens,
        waitlisted_tokens=waitlisted_tokens,
        checked_in_tokens=checked_in_tokens,
        completed_tokens=completed_tokens,
        cancelled_tokens=cancelled_tokens,
        no_show_tokens=no_show_tokens
    )

