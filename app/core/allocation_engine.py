from sqlalchemy.orm import Session
from typing import Optional, Tuple
from app.models import Token, TimeSlot, TokenSource, TokenStatus


PRIORITY_LEVELS = {
    TokenSource.EMERGENCY: 5,
    TokenSource.PAID_PRIORITY: 4,
    TokenSource.FOLLOW_UP: 3,
    TokenSource.ONLINE: 2,
    TokenSource.WALK_IN: 1,
}


def get_priority_level(source_type: TokenSource) -> int:
    """Get priority level for a token source"""
    return PRIORITY_LEVELS.get(source_type, 1)


def get_active_tokens_count(db: Session, slot_id: int) -> int:
    """Get count of active tokens (ACTIVE or CHECKED_IN) in a slot"""
    return db.query(Token).filter(
        Token.slot_id == slot_id,
        Token.status.in_([TokenStatus.ACTIVE, TokenStatus.CHECKED_IN])
    ).count()


def recalculate_positions(db: Session, slot_id: int):
    """Recalculate position_in_queue for all tokens in a slot"""
    slot = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if not slot:
        return

    # Get active tokens (ACTIVE and CHECKED_IN)
    active_tokens = db.query(Token).filter(
        Token.slot_id == slot_id,
        Token.status.in_([TokenStatus.ACTIVE, TokenStatus.CHECKED_IN])
    ).order_by(
        Token.priority_level.desc(),
        Token.created_at.asc()
    ).all()

    # Get waitlisted tokens
    waitlisted_tokens = db.query(Token).filter(
        Token.slot_id == slot_id,
        Token.status == TokenStatus.WAITLISTED
    ).order_by(
        Token.priority_level.desc(),
        Token.created_at.asc()
    ).all()

    # Active positions: 1..N
    for i, token in enumerate(active_tokens, start=1):
        token.position_in_queue = i

    # Waitlist positions: capacity+1..capacity+M
    for j, token in enumerate(waitlisted_tokens, start=1):
        token.position_in_queue = slot.max_capacity + j

    db.commit()


def allocate_token(
    db: Session,
    slot_id: int,
    source_type: TokenSource,
    patient_name: str,
    request_id: Optional[str] = None
) -> Tuple[Token, bool]:
    """
    Allocate a token to a slot.
    Returns: (Token, is_waitlisted)
    """
    if source_type == TokenSource.ONLINE and request_id:
        existing_token = db.query(Token).filter(Token.request_id == request_id).first()
        if existing_token:
            return existing_token, existing_token.status == TokenStatus.WAITLISTED

    slot = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if not slot:
        raise ValueError(f"Slot {slot_id} not found")

    priority_level = get_priority_level(source_type)
    active_count = get_active_tokens_count(db, slot_id)

    if active_count < slot.max_capacity:
        token = Token(
            slot_id=slot_id,
            source_type=source_type,
            priority_level=priority_level,
            patient_name=patient_name,
            status=TokenStatus.ACTIVE,
            position_in_queue=0, 
            request_id=request_id
        )
        db.add(token)
        db.commit()
        db.refresh(token)
        
        recalculate_positions(db, slot_id)
        db.refresh(token)
        
        return token, False
    else:
        token = Token(
            slot_id=slot_id,
            source_type=source_type,
            priority_level=priority_level,
            patient_name=patient_name,
            status=TokenStatus.WAITLISTED,
            position_in_queue=slot.max_capacity + 1,  
            request_id=request_id
        )
        db.add(token)
        db.commit()
        db.refresh(token)
        
        recalculate_positions(db, slot_id)
        db.refresh(token)
        
        return token, True


def allocate_emergency_token(
    db: Session,
    slot_id: int,
    patient_name: str
) -> Tuple[Token, Optional[Token]]:
    """
    Allocate an emergency token.
    Returns: (emergency_token, bumped_token_if_any)
    """
    slot = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if not slot:
        raise ValueError(f"Slot {slot_id} not found")

    active_count = get_active_tokens_count(db, slot_id)

    if active_count < slot.max_capacity:
        token = Token(
            slot_id=slot_id,
            source_type=TokenSource.EMERGENCY,
            priority_level=get_priority_level(TokenSource.EMERGENCY),
            patient_name=patient_name,
            status=TokenStatus.ACTIVE,
            position_in_queue=0,
            request_id=None
        )
        db.add(token)
        db.commit()
        db.refresh(token)
        
        recalculate_positions(db, slot_id)
        db.refresh(token)
        
        return token, None

    bumpable_token = db.query(Token).filter(
        Token.slot_id == slot_id,
        Token.status == TokenStatus.ACTIVE  
    ).order_by(
        Token.priority_level.asc(),  
        Token.created_at.asc()  
    ).first()

    if bumpable_token:
        bumpable_token.status = TokenStatus.WAITLISTED
        db.commit()

        emergency_token = Token(
            slot_id=slot_id,
            source_type=TokenSource.EMERGENCY,
            priority_level=get_priority_level(TokenSource.EMERGENCY),
            patient_name=patient_name,
            status=TokenStatus.ACTIVE,
            position_in_queue=0,
            request_id=None
        )
        db.add(emergency_token)
        db.commit()
        db.refresh(emergency_token)

        recalculate_positions(db, slot_id)
        db.refresh(emergency_token)
        db.refresh(bumpable_token)

        return emergency_token, bumpable_token
    else:
        emergency_token = Token(
            slot_id=slot_id,
            source_type=TokenSource.EMERGENCY,
            priority_level=get_priority_level(TokenSource.EMERGENCY),
            patient_name=patient_name,
            status=TokenStatus.WAITLISTED,
            position_in_queue=slot.max_capacity + 1,
            request_id=None
        )
        db.add(emergency_token)
        db.commit()
        db.refresh(emergency_token)

        recalculate_positions(db, slot_id)
        db.refresh(emergency_token)

        return emergency_token, None


def cancel_token(db: Session, token_id: int) -> Optional[Token]:
    """
    Cancel a token and promote waitlisted token if available.
    Returns: promoted_token if any
    """
    token = db.query(Token).filter(Token.id == token_id).first()
    if not token:
        raise ValueError(f"Token {token_id} not found")

    if token.status in [TokenStatus.CANCELLED, TokenStatus.COMPLETED]:
        raise ValueError(f"Token {token_id} is already {token.status.value}")

    slot_id = token.slot_id
    token.status = TokenStatus.CANCELLED
    db.commit()

    waitlisted_token = db.query(Token).filter(
        Token.slot_id == slot_id,
        Token.status == TokenStatus.WAITLISTED
    ).order_by(
        Token.priority_level.desc(),
        Token.created_at.asc()
    ).first()

    if waitlisted_token:
        waitlisted_token.status = TokenStatus.ACTIVE
        db.commit()
        db.refresh(waitlisted_token)

    recalculate_positions(db, slot_id)
    
    if waitlisted_token:
        db.refresh(waitlisted_token)
        return waitlisted_token
    
    return None


def checkin_token(db: Session, token_id: int) -> Token:
    """
    Check-in a patient (only for ACTIVE tokens).
    Returns: updated token
    """
    token = db.query(Token).filter(Token.id == token_id).first()
    if not token:
        raise ValueError(f"Token {token_id} not found")

    if token.status != TokenStatus.ACTIVE:
        raise ValueError(f"Only ACTIVE tokens can be checked in. Current status: {token.status.value}")

    token.status = TokenStatus.CHECKED_IN
    db.commit()
    db.refresh(token)

    return token


def mark_no_show(db: Session, token_id: int) -> Token:
    """
    Mark a token as no-show (only for ACTIVE or CHECKED_IN tokens).
    Returns: updated token
    """
    token = db.query(Token).filter(Token.id == token_id).first()
    if not token:
        raise ValueError(f"Token {token_id} not found")

    if token.status in [TokenStatus.CANCELLED, TokenStatus.COMPLETED, TokenStatus.NO_SHOW]:
        raise ValueError(f"Cannot mark token as no-show. Current status: {token.status.value}")

    was_active_or_checked_in = token.status in [TokenStatus.ACTIVE, TokenStatus.CHECKED_IN]
    slot_id = token.slot_id

    token.status = TokenStatus.NO_SHOW
    db.commit()
    db.refresh(token)

    if was_active_or_checked_in:
        waitlisted_token = db.query(Token).filter(
            Token.slot_id == slot_id,
            Token.status == TokenStatus.WAITLISTED
        ).order_by(
            Token.priority_level.desc(),
            Token.created_at.asc()
        ).first()

        if waitlisted_token:
            waitlisted_token.status = TokenStatus.ACTIVE
            db.commit()
            db.refresh(waitlisted_token)

        recalculate_positions(db, slot_id)

    return token

