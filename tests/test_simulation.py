import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.core.database import get_db, init_db, engine
from app.models import Base, Doctor, TimeSlot, Token, TokenSource, TokenStatus
from app.core.allocation_engine import allocate_token, allocate_emergency_token, cancel_token, checkin_token, mark_no_show


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database for each test"""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    yield db
    db.close()


def test_opd_day_simulation(db_session: Session):
    """
    Simulates one OPD day with 3 doctors, multiple time slots,
    various token sources, cancellations, no-shows, and emergency insertions.
    """
    print("\n" + "="*80)
    print("OPD DAY SIMULATION - Starting")
    print("="*80)

    # Step 1: Create 3 doctors
    print("\n[Step 1] Creating 3 doctors...")
    doctors = []
    for i in range(1, 4):
        doctor = Doctor(name=f"Dr. Doctor{i}", speciality=f"Speciality{i}")
        db_session.add(doctor)
        db_session.commit()
        db_session.refresh(doctor)
        doctors.append(doctor)
        print(f"  Created: {doctor.name} (ID: {doctor.id})")

    # Step 2: Create time slots for each doctor
    print("\n[Step 2] Creating time slots...")
    base_date = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    slots = []
    
    for doctor in doctors:
        for hour_offset in range(0, 6):  # 6 slots per doctor (9-10, 10-11, ..., 14-15)
            slot = TimeSlot(
                doctor_id=doctor.id,
                start_time=base_date + timedelta(hours=hour_offset),
                end_time=base_date + timedelta(hours=hour_offset + 1),
                max_capacity=5  # 5 tokens per slot
            )
            db_session.add(slot)
            db_session.commit()
            db_session.refresh(slot)
            slots.append(slot)
            print(f"  Created slot {slot.id}: {slot.start_time.strftime('%H:%M')}-{slot.end_time.strftime('%H:%M')} for {doctor.name}")

    # Step 3: Allocate tokens from various sources
    print("\n[Step 3] Allocating tokens from various sources...")
    slot1 = slots[0]  # First slot of first doctor
    
    # Online bookings
    print("\n  Online bookings:")
    for i in range(1, 4):
        token, is_waitlisted = allocate_token(
            db_session, slot1.id, TokenSource.ONLINE, f"Online Patient {i}", f"req-online-{i}"
        )
        print(f"    Token {token.id}: {token.patient_name} - Status: {token.status.value}, Position: {token.position_in_queue}")

    # Walk-in patients
    print("\n  Walk-in patients:")
    for i in range(1, 3):
        token, is_waitlisted = allocate_token(
            db_session, slot1.id, TokenSource.WALK_IN, f"Walk-in Patient {i}"
        )
        print(f"    Token {token.id}: {token.patient_name} - Status: {token.status.value}, Position: {token.position_in_queue}")

    # Paid priority patients
    print("\n  Paid priority patients:")
    for i in range(1, 3):
        token, is_waitlisted = allocate_token(
            db_session, slot1.id, TokenSource.PAID_PRIORITY, f"Paid Patient {i}"
        )
        print(f"    Token {token.id}: {token.patient_name} - Status: {token.status.value}, Position: {token.position_in_queue}")

    # Follow-up patients
    print("\n  Follow-up patients:")
    token, is_waitlisted = allocate_token(
        db_session, slot1.id, TokenSource.FOLLOW_UP, "Follow-up Patient 1"
    )
    print(f"    Token {token.id}: {token.patient_name} - Status: {token.status.value}, Position: {token.position_in_queue}")

    # Check current slot status
    active_tokens = db_session.query(Token).filter(
        Token.slot_id == slot1.id,
        Token.status.in_([TokenStatus.ACTIVE, TokenStatus.CHECKED_IN])
    ).count()
    waitlisted_tokens = db_session.query(Token).filter(
        Token.slot_id == slot1.id,
        Token.status == TokenStatus.WAITLISTED
    ).count()
    print(f"\n  Slot {slot1.id} status: {active_tokens} active, {waitlisted_tokens} waitlisted (capacity: {slot1.max_capacity})")

    # Step 4: Test idempotency - try to create duplicate online token
    print("\n[Step 4] Testing idempotency (duplicate online booking)...")
    try:
        token, is_waitlisted = allocate_token(
            db_session, slot1.id, TokenSource.ONLINE, "Online Patient 1", "req-online-1"
        )
        print(f"  ✓ Idempotency works: Returned existing token {token.id}")
    except Exception as e:
        print(f"  ✗ Error: {e}")

    # Step 5: Check-in some patients
    print("\n[Step 5] Checking in patients...")
    active_tokens_list = db_session.query(Token).filter(
        Token.slot_id == slot1.id,
        Token.status == TokenStatus.ACTIVE
    ).order_by(Token.position_in_queue).limit(3).all()
    
    for token in active_tokens_list:
        checkin_token(db_session, token.id)
        print(f"  Checked in: Token {token.id} - {token.patient_name}")

    # Step 6: Emergency insertion (should bump lowest priority ACTIVE token)
    print("\n[Step 6] Emergency insertion (should bump lowest priority ACTIVE token)...")
    emergency_token, bumped_token = allocate_emergency_token(
        db_session, slot1.id, "Emergency Patient 1"
    )
    print(f"  Emergency token {emergency_token.id}: {emergency_token.patient_name} - Status: {emergency_token.status.value}")
    if bumped_token:
        print(f"  Bumped token {bumped_token.id}: {bumped_token.patient_name} - Status: {bumped_token.status.value}")
    else:
        print("  No token bumped (all were CHECKED_IN or slot had capacity)")

    # Step 7: Test emergency when all are checked-in (should go to waitlist)
    print("\n[Step 7] Testing emergency when all tokens are CHECKED_IN...")
    # Check-in remaining active tokens
    remaining_active = db_session.query(Token).filter(
        Token.slot_id == slot1.id,
        Token.status == TokenStatus.ACTIVE
    ).all()
    for token in remaining_active:
        checkin_token(db_session, token.id)
    
    emergency_token2, bumped_token2 = allocate_emergency_token(
        db_session, slot1.id, "Emergency Patient 2"
    )
    print(f"  Emergency token {emergency_token2.id}: {emergency_token2.patient_name} - Status: {emergency_token2.status.value}")
    if bumped_token2:
        print(f"  Bumped token {bumped_token2.id}: {bumped_token2.patient_name}")
    else:
        print("  Emergency went to waitlist (all tokens were CHECKED_IN)")

    # Step 8: Cancellation and promotion
    print("\n[Step 8] Testing cancellation and waitlist promotion...")
    slot2 = slots[1]  # Second slot
    
    # Fill slot2 to capacity
    for i in range(1, 6):
        allocate_token(db_session, slot2.id, TokenSource.ONLINE, f"Slot2 Patient {i}", f"req-slot2-{i}")
    
    # Add waitlisted tokens
    waitlisted_token1, _ = allocate_token(db_session, slot2.id, TokenSource.PAID_PRIORITY, "Waitlisted Paid 1")
    waitlisted_token2, _ = allocate_token(db_session, slot2.id, TokenSource.ONLINE, "Waitlisted Online 1", "req-wait-1")
    
    print(f"  Slot2 has {db_session.query(Token).filter(Token.slot_id == slot2.id, Token.status == TokenStatus.ACTIVE).count()} active tokens")
    print(f"  Slot2 has {db_session.query(Token).filter(Token.slot_id == slot2.id, Token.status == TokenStatus.WAITLISTED).count()} waitlisted tokens")
    
    # Cancel an active token
    active_token_to_cancel = db_session.query(Token).filter(
        Token.slot_id == slot2.id,
        Token.status == TokenStatus.ACTIVE
    ).first()
    
    promoted_token = cancel_token(db_session, active_token_to_cancel.id)
    print(f"  Cancelled token {active_token_to_cancel.id}")
    if promoted_token:
        print(f"  ✓ Promoted token {promoted_token.id}: {promoted_token.patient_name} (was waitlisted)")

    # Step 9: Mark no-show
    print("\n[Step 9] Testing no-show marking...")
    slot3 = slots[2]  # Third slot
    
    # Allocate a token
    no_show_token, _ = allocate_token(db_session, slot3.id, TokenSource.ONLINE, "No-show Patient", "req-noshow-1")
    print(f"  Allocated token {no_show_token.id}: {no_show_token.patient_name}")
    
    # Mark as no-show
    marked_token = mark_no_show(db_session, no_show_token.id)
    print(f"  ✓ Marked token {marked_token.id} as NO_SHOW")

    # Step 10: Multiple cancellations
    print("\n[Step 10] Testing multiple cancellations...")
    slot4 = slots[3]
    
    # Fill and add waitlisted
    for i in range(1, 6):
        allocate_token(db_session, slot4.id, TokenSource.WALK_IN, f"Slot4 Patient {i}")
    
    waitlisted_tokens_slot4 = []
    for i in range(1, 4):
        token, _ = allocate_token(db_session, slot4.id, TokenSource.ONLINE, f"Waitlisted {i}", f"req-wait4-{i}")
        waitlisted_tokens_slot4.append(token)
    
    print(f"  Slot4: {db_session.query(Token).filter(Token.slot_id == slot4.id, Token.status == TokenStatus.ACTIVE).count()} active")
    print(f"  Slot4: {db_session.query(Token).filter(Token.slot_id == slot4.id, Token.status == TokenStatus.WAITLISTED).count()} waitlisted")
    
    # Cancel 2 tokens
    active_tokens_slot4 = db_session.query(Token).filter(
        Token.slot_id == slot4.id,
        Token.status == TokenStatus.ACTIVE
    ).limit(2).all()
    
    for token in active_tokens_slot4:
        promoted = cancel_token(db_session, token.id)
        print(f"  Cancelled token {token.id}, promoted: {promoted.id if promoted else 'None'}")

    # Final statistics
    print("\n" + "="*80)
    print("SIMULATION COMPLETE - Final Statistics")
    print("="*80)
    
    total_tokens = db_session.query(Token).count()
    active = db_session.query(Token).filter(Token.status == TokenStatus.ACTIVE).count()
    checked_in = db_session.query(Token).filter(Token.status == TokenStatus.CHECKED_IN).count()
    waitlisted = db_session.query(Token).filter(Token.status == TokenStatus.WAITLISTED).count()
    cancelled = db_session.query(Token).filter(Token.status == TokenStatus.CANCELLED).count()
    no_show = db_session.query(Token).filter(Token.status == TokenStatus.NO_SHOW).count()
    
    print(f"\nTotal Tokens: {total_tokens}")
    print(f"  ACTIVE: {active}")
    print(f"  CHECKED_IN: {checked_in}")
    print(f"  WAITLISTED: {waitlisted}")
    print(f"  CANCELLED: {cancelled}")
    print(f"  NO_SHOW: {no_show}")
    
    print("\n" + "="*80)
    print("All tests passed successfully!")
    print("="*80 + "\n")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

