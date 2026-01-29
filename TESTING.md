# Testing Guide

This guide explains how to test the OPD Token Allocation Engine.

## Prerequisites

### Step 1: Install Dependencies

Make sure you have installed all dependencies:
```bash
pip install -r requirements.txt
```

If you're using a virtual environment (recommended):
```bash
# Create virtual environment
python -m venv venv

# Activate it
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Verify Installation

Check if pytest is installed:
```bash
python -m pytest --version
```

## 1. Running the Simulation Test

The simulation test (`tests/test_simulation.py`) simulates a complete OPD day with 3 doctors, multiple scenarios, and edge cases.

### Run the simulation:
```bash
pytest tests/test_simulation.py -v -s

# Run with detailed output showing all print statements
python -m pytest tests/test_simulation.py -v -s --tb=short

# Run all tests in the tests directory
python -m pytest tests/ -v
```

### What the simulation tests:
-  Creating doctors and time slots
-  Token allocation from various sources (Online, Walk-in, Paid Priority, Follow-up, Emergency)
-  Idempotency (duplicate online booking prevention)
-  Check-in flow
-  Emergency bumping logic
-  Emergency when all tokens are checked-in
-  Cancellation and waitlist promotion
-  No-show handling
-  Multiple cancellations

## 2. Testing the API Manually

### Prerequisites

Start the server first:
```bash
cd medoc
fastapi dev app.main:app
```

The API will be available at `http://localhost:8000`

### Option A: Using Swagger UI (Recommended)

1. Open your browser and go to: `http://localhost:8000/docs`
2. You'll see an interactive API documentation
3. Click on any endpoint to expand it
4. Click "Try it out" to test the endpoint
5. Fill in the required parameters and click "Execute"

### Option B: Using curl

#### Create a Doctor
```bash
curl -X POST "http://localhost:8000/api/doctors" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Dr. John Doe",
    "speciality": "Cardiology"
  }'
```

#### Create a Time Slot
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

#### Allocate an Online Token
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

#### Allocate an Emergency Token
```bash
curl -X POST "http://localhost:8000/api/tokens" \
  -H "Content-Type: application/json" \
  -d '{
    "slot_id": 1,
    "source_type": "EMERGENCY",
    "patient_name": "Emergency Patient"
  }'
```

#### Check-in a Patient
```bash
curl -X POST "http://localhost:8000/api/tokens/1/checkin"
```

#### Cancel a Token
```bash
curl -X DELETE "http://localhost:8000/api/tokens/1"
```

#### Mark No-Show
```bash
curl -X POST "http://localhost:8000/api/tokens/1/mark-no-show"
```

#### Get System Statistics
```bash
curl -X GET "http://localhost:8000/api/stats"
```

#### List All Tokens
```bash
curl -X GET "http://localhost:8000/api/tokens"
```

#### List Tokens with Filters
```bash
# Filter by slot
curl -X GET "http://localhost:8000/api/tokens?slot_id=1"

# Filter by status
curl -X GET "http://localhost:8000/api/tokens?status=ACTIVE"

# Filter by source type
curl -X GET "http://localhost:8000/api/tokens?source_type=ONLINE"
```

## 3. Testing Scenarios

### Scenario 1: Basic Token Allocation
1. Create a doctor
2. Create a time slot (capacity: 5)
3. Allocate 3 online tokens
4. Allocate 2 walk-in tokens
5. Check that all tokens are ACTIVE
6. Verify positions are correct

### Scenario 2: Waitlist and Promotion
1. Create a slot with capacity 3
2. Allocate 5 tokens (3 will be active, 2 waitlisted)
3. Cancel one active token
4. Verify a waitlisted token is promoted

### Scenario 3: Emergency Bumping
1. Fill a slot to capacity
2. Check-in some patients
3. Allocate an emergency token
4. Verify it bumps the lowest priority ACTIVE token (not CHECKED_IN)

### Scenario 4: Idempotency
1. Allocate an online token with request_id "req-123"
2. Try to allocate another token with the same request_id
3. Verify the same token is returned (not a duplicate)

### Scenario 5: Check-in Protection
1. Fill a slot to capacity
2. Check-in all active tokens
3. Try to allocate an emergency token
4. Verify emergency goes to waitlist (all tokens are CHECKED_IN and protected)

## 4. Running All Tests

```bash
# Run all tests with coverage
python -m pytest tests/ -v --cov=app --cov-report=html

# Run tests and show coverage in terminal
python -m pytest tests/ -v --cov=app --cov-report=term-missing
```

## 5. Testing Edge Cases

The simulation test already covers most edge cases, but you can manually test:

- **Invalid slot ID**: Try to allocate token to non-existent slot
- **Invalid token ID**: Try to cancel non-existent token
- **Invalid status transition**: Try to check-in a CANCELLED token
- **Slot overflow**: Allocate more tokens than capacity
- **Concurrent requests**: Test with multiple simultaneous requests


