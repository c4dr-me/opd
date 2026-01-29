from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.models import Token, TokenSource, TokenStatus
from app.schemas import (
    TokenCreate, TokenResponse, TokenCheckIn, TokenNoShow, TokenCancel
)
from app.core.allocation_engine import (
    allocate_token, allocate_emergency_token, cancel_token,
    checkin_token, mark_no_show
)

router = APIRouter(prefix="/tokens", tags=["tokens"])


@router.post("", response_model=TokenResponse, status_code=201)
def create_token(token: TokenCreate, db: Session = Depends(get_db)):
    """Allocate a token (handles all source types including emergency)"""
    try:
        if token.source_type == TokenSource.EMERGENCY:
            emergency_token, bumped_token = allocate_emergency_token(
                db, token.slot_id, token.patient_name
            )
            return emergency_token
        else:
            allocated_token, is_waitlisted = allocate_token(
                db,
                token.slot_id,
                token.source_type,
                token.patient_name,
                token.request_id
            )
            return allocated_token
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/{token_id}", response_model=TokenResponse)
def get_token(token_id: int, db: Session = Depends(get_db)):
    """Get a specific token by ID"""
    token = db.query(Token).filter(Token.id == token_id).first()
    if not token:
        raise HTTPException(status_code=404, detail=f"Token {token_id} not found")
    return token


@router.get("", response_model=List[TokenResponse])
def list_tokens(
    slot_id: Optional[int] = Query(None, description="Filter by slot ID"),
    status: Optional[TokenStatus] = Query(None, description="Filter by status"),
    source_type: Optional[TokenSource] = Query(None, description="Filter by source type"),
    db: Session = Depends(get_db)
):
    """List all tokens with optional filters"""
    query = db.query(Token)
    if slot_id:
        query = query.filter(Token.slot_id == slot_id)
    if status:
        query = query.filter(Token.status == status)
    if source_type:
        query = query.filter(Token.source_type == source_type)
    tokens = query.order_by(Token.created_at.desc()).all()
    return tokens


@router.delete("/{token_id}", response_model=TokenCancel)
def cancel_token_endpoint(token_id: int, db: Session = Depends(get_db)):
    """Cancel a token (triggers reallocation if waitlisted tokens exist)"""
    try:
        promoted_token = cancel_token(db, token_id)
        message = f"Token {token_id} cancelled successfully"
        if promoted_token:
            message += f". Token {promoted_token.id} promoted from waitlist."
        return TokenCancel(message=message)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/{token_id}/checkin", response_model=TokenCheckIn)
def checkin_token_endpoint(token_id: int, db: Session = Depends(get_db)):
    """Check-in a patient (only for ACTIVE tokens)"""
    try:
        token = checkin_token(db, token_id)
        return TokenCheckIn(message=f"Token {token_id} checked in successfully")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/{token_id}/mark-no-show", response_model=TokenNoShow)
def mark_no_show_endpoint(token_id: int, db: Session = Depends(get_db)):
    """Mark a token as no-show"""
    try:
        token = mark_no_show(db, token_id)
        return TokenNoShow(message=f"Token {token_id} marked as no-show")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

