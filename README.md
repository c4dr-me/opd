# OPD Token Allocation Engine

A comprehensive token allocation system for hospital Outpatient Department (OPD) that supports elastic capacity management with dynamic reallocation, prioritization, and real-world edge case handling.

## Features

- **Priority-based token allocation** with 5 priority levels
- **Dynamic reallocation** on cancellations and no-shows
- **Emergency handling** with smart bumping logic
- **Idempotency** for online bookings to prevent duplicates
- **Check-in flow** to protect patients already present
- **Multiple token sources**: Online, Walk-in, Paid Priority, Follow-up, Emergency
- **Comprehensive status tracking**: ACTIVE, CHECKED_IN, WAITLISTED, CANCELLED, COMPLETED, NO_SHOW

## Technology Stack

- **FastAPI** - Modern Python web framework
- **SQLAlchemy** - ORM for database operations
- **SQLite** - Lightweight database (can be upgraded to PostgreSQL for production)
- **Pydantic** - Data validation
- **Pytest** - Testing framework

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd medoc
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Run the application:
```bash
cd medoc
fastapi dev app.main:app
```

The API will be available at `http://localhost:8000`
API documentation (Swagger UI) at `http://localhost:8000/docs`

## Project Structure

```
medoc/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app entry point
│   ├── models/                 # Database models
│   │   ├── __init__.py
│   │   └── models.py           # SQLAlchemy models (Doctor, TimeSlot, Token, Enums)
│   ├── schemas/                # Pydantic schemas
│   │   ├── __init__.py
│   │   └── schemas.py           # Request/Response validation schemas
│   ├── core/                   # Core business logic
│   │   ├── __init__.py
│   │   ├── database.py         # Database setup and session management
│   │   └── allocation_engine.py # Core allocation algorithm
│   └── api/                    # API routes
│       ├── __init__.py
│       └── routes/
│           ├── __init__.py
│           ├── doctors.py     # Doctor endpoints
│           ├── slots.py        # Slot endpoints
│           └── tokens.py      # Token endpoints
├── tests/
│   ├── __init__.py
│   └── test_simulation.py     # OPD day simulation
├── requirements.txt
├── README.md
└── .gitignore
```

## Prioritization Logic

The system uses a priority-based allocation algorithm with the following priority levels:

| Priority Level | Source Type | Description |
|---------------|-------------|-------------|
| 5 | EMERGENCY | Highest priority - immediate allocation |
| 4 | PAID_PRIORITY | Paid priority patients |
| 3 | FOLLOW_UP | Follow-up appointments |
| 2 | ONLINE | Online bookings |
| 1 | WALK_IN | Walk-in patients (lowest priority) |

### Allocation Rules

1. **Direct Allocation**: If a slot has available capacity, tokens are allocated directly based on priority (higher priority gets earlier position).

2. **Waitlist**: When a slot is full, new tokens are added to the waitlist, sorted by:
   - Priority level (DESC)
   - Creation time (ASC)

3. **Position Calculation**: Each token has a `position_in_queue`:
   - Active tokens: positions 1 to max_capacity
   - Waitlisted tokens: positions max_capacity + 1 onwards

4. **Emergency Handling**:
   - Emergency tokens are always allocated immediately
   - If slot is full, the lowest priority **ACTIVE** token is bumped to waitlist
   - **CHECKED_IN** tokens are protected from bumping
   - If all tokens are CHECKED_IN, emergency goes to waitlist with highest priority

5. **Cancellation & Promotion**:
   - When a token is cancelled, the highest priority waitlisted token is automatically promoted
   - Positions are recalculated only for tokens in the affected slot (optimized)

6. **Idempotency**:
   - Online bookings include a `request_id` field
   - If a token with the same `request_id` exists, the existing token is returned
   - Prevents duplicate tokens from API retries

## Token Status Flow

```
ACTIVE → CHECKED_IN (via check-in endpoint)
ACTIVE → CANCELLED (via cancellation)
ACTIVE → NO_SHOW (via mark-no-show endpoint)
CHECKED_IN → COMPLETED (after consultation)
WAITLISTED → ACTIVE (on promotion)
```

### Status Descriptions

- **ACTIVE**: Token is allocated and patient is expected
- **CHECKED_IN**: Patient has checked in and is present (protected from bumping)
- **WAITLISTED**: Token is waiting for a slot to become available
- **CANCELLED**: Token was cancelled
- **COMPLETED**: Consultation completed
- **NO_SHOW**: Patient did not show up (distinct from COMPLETED)

## API Endpoints

### Doctors

- `POST /api/doctors` - Create a new doctor
- `GET /api/doctors` - List all doctors
- `GET /api/doctors/{doctor_id}` - Get doctor details

### Time Slots

- `POST /api/slots` - Create a new time slot
- `GET /api/slots` - List all slots (optional: `?doctor_id=X`)
- `GET /api/slots/{slot_id}` - Get slot details with all tokens

### Tokens

- `POST /api/tokens` - Allocate a token (handles all source types)
- `GET /api/tokens` - List tokens (optional filters: `?slot_id=X&status=ACTIVE&source_type=ONLINE`)
- `GET /api/tokens/{token_id}` - Get token details
- `DELETE /api/tokens/{token_id}` - Cancel token (triggers reallocation)
- `POST /api/tokens/{token_id}/checkin` - Check-in patient (only ACTIVE tokens)
- `POST /api/tokens/{token_id}/mark-no-show` - Mark token as no-show

### Statistics

- `GET /api/stats` - Get system-wide statistics

## API Examples

### Create a Doctor
```bash
curl -X POST "http://localhost:8000/api/doctors" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Dr. John Doe",
    "speciality": "Cardiology"
  }'
```

### Create a Time Slot
```bash
curl -X POST "http://localhost:8000/api/slots" \
  -H "Content-Type: application/json" \
  -d '{
    "doctor_id": 1,
    "start_time": "2024-01-15T09:00:00",
    "end_time": "2024-01-15T10:00:00",
    "max_capacity": 5
  }'
```

### Allocate an Online Token
```bash
curl -X POST "http://localhost:8000/api/tokens" \
  -H "Content-Type: application/json" \
  -d '{
    "slot_id": 1,
    "source_type": "ONLINE",
    "patient_name": "John Smith",
    "request_id": "req-12345"
  }'
```

### Allocate an Emergency Token
```bash
curl -X POST "http://localhost:8000/api/tokens" \
  -H "Content-Type: application/json" \
  -d '{
    "slot_id": 1,
    "source_type": "EMERGENCY",
    "patient_name": "Emergency Patient"
  }'
```

### Check-in a Patient
```bash
curl -X POST "http://localhost:8000/api/tokens/1/checkin"
```

### Cancel a Token
```bash
curl -X DELETE "http://localhost:8000/api/tokens/1"
```

## Edge Cases Handling

### 1. Slot Overflow
- **Scenario**: More tokens requested than slot capacity
- **Handling**: Tokens are added to waitlist, automatically promoted when cancellations occur
- **Implementation**: `allocate_token()` checks capacity and sets status to WAITLISTED

### 2. Emergency During Full Slot
- **Scenario**: Emergency token requested when slot is full
- **Handling**: 
  - Bumps lowest priority ACTIVE token to waitlist
  - If multiple tokens have same priority, oldest is bumped
  - If all tokens are CHECKED_IN, emergency goes to waitlist with highest priority
- **Implementation**: `allocate_emergency_token()` implements smart bumping logic

### 3. Multiple Cancellations
- **Scenario**: Multiple tokens cancelled in sequence
- **Handling**: Each cancellation triggers promotion of highest priority waitlisted token
- **Implementation**: `cancel_token()` processes sequentially, promotes waitlisted tokens

### 4. No-Shows
- **Scenario**: Patient doesn't show up
- **Handling**: 
  - Marked as NO_SHOW (distinct from COMPLETED)
  - If was active/checked-in, promotes waitlisted token
- **Implementation**: `mark_no_show()` handles status change and promotion

### 5. Idempotency
- **Scenario**: Online booking API retries due to network issues
- **Handling**: 
  - `request_id` field prevents duplicate tokens
  - If `request_id` exists, returns existing token
- **Implementation**: `allocate_token()` checks for existing `request_id` before creating

### 6. Check-in Protection
- **Scenario**: Emergency arrives when all slots are full
- **Handling**: CHECKED_IN tokens are protected from bumping, ensuring fairness
- **Implementation**: `allocate_emergency_token()` only bumps ACTIVE tokens, not CHECKED_IN

### 7. Concurrent Requests
- **Scenario**: Multiple API requests modifying same slot simultaneously
- **Handling**: Database transactions ensure consistency
- **Implementation**: SQLAlchemy session management with commit/rollback

### 8. Invalid Slot/Token
- **Scenario**: Request references non-existent slot or token
- **Handling**: Proper HTTP error codes (404 Not Found, 400 Bad Request)
- **Implementation**: Validation in endpoints with appropriate exceptions

### 9. Position Recalculation
- **Scenario**: After cancellation or promotion, positions need updating
- **Handling**: Optimized recalculation only for tokens in affected slot
- **Implementation**: `recalculate_positions()` orders by priority DESC, created_at ASC

## Failure Handling

### Error Scenarios

1. **Database Errors**:
   - Connection failures: Handled by SQLAlchemy connection pooling
   - Transaction failures: Automatic rollback on exceptions
   - Constraint violations: Caught and returned as 400 Bad Request

2. **Validation Errors**:
   - Invalid input data: Pydantic validation returns 422 Unprocessable Entity
   - Invalid status transitions: Custom validation returns 400 Bad Request

3. **Business Logic Errors**:
   - Slot not found: 404 Not Found
   - Token not found: 404 Not Found
   - Invalid operation: 400 Bad Request with descriptive message

### Retry Logic

- **Idempotency**: Online bookings can be safely retried using `request_id`
- **Database Transactions**: Automatic retry on transient failures (handled by SQLAlchemy)

### Transaction Management

- All allocation operations use database transactions
- Changes are committed atomically
- Rollback on any error ensures data consistency

## Simulation Guide

The simulation test (`tests/test_simulation.py`) demonstrates a complete OPD day with:

1. **3 Doctors** with multiple time slots each
2. **Various Token Sources**: Online, Walk-in, Paid Priority, Follow-up, Emergency
3. **Real-world Scenarios**:
   - Idempotency testing
   - Check-in flow
   - Emergency bumping
   - Emergency when all checked-in
   - Cancellation and promotion
   - No-show handling
   - Multiple cancellations

### Running the Simulation

```bash
# Run the simulation test
pytest tests/test_simulation.py -v -s

# Or run directly
python tests/test_simulation.py
```

### Simulation Output

The simulation prints detailed output showing:
- Token allocations
- Status changes
- Position updates
- Promotions
- Final statistics


## Future Enhancements

### Celery Integration

For production scalability, consider integrating Celery for:

1. **Background Processing**:
   - Bulk token allocations
   - Batch cancellations
   - Scheduled reallocations

2. **Scheduled Tasks**:
   - Auto-marking no-shows after slot end time
   - Sending reminders to patients
   - Generating daily reports

3. **Async Operations**:
   - Long-running allocation operations
   - Complex reallocation scenarios
   - Integration with external systems

### Additional Features

- **Notification System**: SMS/Email notifications for token allocation, reminders
- **Analytics Dashboard**: Real-time metrics, trends, capacity utilization
- **Multi-tenant Support**: Support for multiple hospitals/clinics
- **Advanced Scheduling**: Recurring appointments, block scheduling
- **Integration APIs**: Integration with hospital management systems
- **Mobile App Support**: Mobile-optimized endpoints
- **Queue Display**: Real-time queue display for patients
- **Payment Integration**: Handle paid priority payments

## Testing

See [TESTING.md](TESTING.md) for detailed testing instructions using pytest, curl, or Swagger UI.

## Database

The system uses SQLite by default. For production, consider upgrading to PostgreSQL:

1. Update `SQLALCHEMY_DATABASE_URL` in `app/database.py`
2. Install PostgreSQL adapter: `pip install psycopg2-binary`
3. Update connection string format



