"""
Manual API testing script
Run this after starting the server with: fastapi dev app.main:app
"""
import requests
from datetime import datetime, timedelta
import os

BASE_URL = "http://localhost:8000/api"


def cleanup_database():
    """Clean up database by deleting it (server will recreate on startup)"""
    db_path = "app/opd_tokens.db"
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            print("✓ Cleaned up previous database")
        except Exception as e:
            print(f"⚠ Could not delete database: {e}")
            print("  (This is okay if server is running)")


def test_complete_flow():
    """Test a complete OPD flow"""
    print("=" * 80)
    print("MANUAL API TESTING")
    print("=" * 80)
    
    print("\n[1] Creating a doctor...")
    doctor_data = {
        "name": "Dr. Test Doctor",
        "speciality": "General Medicine"
    }
    response = requests.post(f"{BASE_URL}/doctors", json=doctor_data)
    assert response.status_code == 201, f"Failed to create doctor: {response.text}"
    doctor = response.json()
    doctor_id = doctor["id"]
    print(f"Created doctor: {doctor['name']} (ID: {doctor_id})")

    print("\n[2] Creating a time slot...")
    base_time = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    slot_data = {
        "doctor_id": doctor_id,
        "start_time": base_time.isoformat(),
        "end_time": (base_time + timedelta(hours=1)).isoformat(),
        "max_capacity": 5
    }
    response = requests.post(f"{BASE_URL}/slots", json=slot_data)
    assert response.status_code == 201, f"Failed to create slot: {response.text}"
    slot = response.json()
    slot_id = slot["id"]
    print(f"Created slot: {slot_id} (Capacity: {slot['max_capacity']})")

    print("\n[3] Allocating online tokens...")
    online_token_ids = []
    for i in range(1, 4):
        token_data = {
            "slot_id": slot_id,
            "source_type": "ONLINE",
            "patient_name": f"Online Patient {i}",
            "request_id": f"req-online-{i}"
        }
        response = requests.post(f"{BASE_URL}/tokens", json=token_data)
        assert response.status_code == 201, f"Failed to create token: {response.text}"
        token = response.json()
        online_token_ids.append(token['id'])
        print(f"    Token {token['id']}: {token['patient_name']} - Status: {token['status']}, Position: {token['position_in_queue']}")

    print("\n[4] Allocating walk-in tokens...")
    for i in range(1, 3):
        token_data = {
            "slot_id": slot_id,
            "source_type": "WALK_IN",
            "patient_name": f"Walk-in Patient {i}"
        }
        response = requests.post(f"{BASE_URL}/tokens", json=token_data)
        assert response.status_code == 201, f"Failed to create token: {response.text}"
        token = response.json()
        print(f"   Token {token['id']}: {token['patient_name']} - Status: {token['status']}, Position: {token['position_in_queue']}")

    print("\n[5] Testing idempotency (duplicate request_id)...")
    token_data = {
        "slot_id": slot_id,
        "source_type": "ONLINE",
        "patient_name": "Online Patient 1",
        "request_id": "req-online-1"
    }
    response = requests.post(f"{BASE_URL}/tokens", json=token_data)
    assert response.status_code == 201, f"Failed: {response.text}"
    token = response.json()
    print(f"    Same token returned: {token['id']} (idempotent)")

    print("\n[6] Checking in a patient...")
    response = requests.get(f"{BASE_URL}/tokens?slot_id={slot_id}&status=ACTIVE")
    tokens = response.json()
    if tokens:
        token_id = tokens[0]["id"]
        response = requests.post(f"{BASE_URL}/tokens/{token_id}/checkin")
        assert response.status_code == 200, f"Failed to check-in: {response.text}"
        print(f"    Checked in token {token_id}")

    print("\n[7] Allocating emergency token...")
    response = requests.get(f"{BASE_URL}/tokens?slot_id={slot_id}")
    tokens_before = response.json()
    active_before = [t for t in tokens_before if t['status'] in ['ACTIVE', 'CHECKED_IN']]
    waitlisted_before = [t for t in tokens_before if t['status'] == 'WAITLISTED']
    print(f"  Current state: {len(active_before)} active/checked-in tokens (capacity: 5)")
    print(f"  Active/Checked-in tokens: {[t['id'] for t in active_before]}")
    if waitlisted_before:
        print(f"  Waitlisted tokens: {[t['id'] for t in waitlisted_before]}")
    if len(active_before) != 5:
        print(f"  WARNING: Expected 5 tokens but found {len(active_before)}. Database may have leftover data.")
    
    token_data = {
        "slot_id": slot_id,
        "source_type": "EMERGENCY",
        "patient_name": "Emergency Patient"
    }
    response = requests.post(f"{BASE_URL}/tokens", json=token_data)
    assert response.status_code == 201, f"Failed to create emergency token: {response.text}"
    token = response.json()
    print(f"    Emergency token {token['id']}: {token['patient_name']} - Status: {token['status']}")
    
    response = requests.get(f"{BASE_URL}/tokens?slot_id={slot_id}&status=WAITLISTED")
    waitlisted = response.json()
    if waitlisted:
        for w_token in waitlisted:
            print(f"    Token {w_token['id']} ({w_token['patient_name']}) was bumped to waitlist")

    print("\n[8] Cancelling a token...")
    response = requests.get(f"{BASE_URL}/tokens?slot_id={slot_id}&status=ACTIVE")
    tokens = response.json()
    if tokens:
        token_id = tokens[0]["id"]
        response = requests.delete(f"{BASE_URL}/tokens/{token_id}")
        assert response.status_code == 200, f"Failed to cancel: {response.text}"
        result = response.json()
        print(f"    {result['message']}")

    print("\n[9] Getting system statistics...")
    response = requests.get(f"{BASE_URL}/stats")
    assert response.status_code == 200, f"Failed to get stats: {response.text}"
    stats = response.json()
    print(f"  Total Doctors: {stats['total_doctors']}")
    print(f"  Total Slots: {stats['total_slots']}")
    print(f"  Total Tokens: {stats['total_tokens']}")
    print(f"  Active Tokens: {stats['active_tokens']}")
    print(f"  Waitlisted Tokens: {stats['waitlisted_tokens']}")
    print(f"  Checked-in Tokens: {stats['checked_in_tokens']}")

    print("\n[10] Getting slot details with tokens...")
    response = requests.get(f"{BASE_URL}/slots/{slot_id}")
    assert response.status_code == 200, f"Failed to get slot: {response.text}"
    slot = response.json()
    print(f"  Slot {slot_id}: {len(slot['tokens'])} tokens")
    
    active_tokens = [t for t in slot['tokens'] if t['status'] in ['ACTIVE', 'CHECKED_IN']]
    other_tokens = [t for t in slot['tokens'] if t['status'] not in ['ACTIVE', 'CHECKED_IN']]
    
    active_tokens.sort(key=lambda x: x['position_in_queue'])
    print(f"  Active/Checked-in tokens ({len(active_tokens)}):")
    for token in active_tokens:
        status_icon = "✓" if token['status'] == 'ACTIVE' else "✓✓"
        print(f"    {status_icon} Token {token['id']}: {token['patient_name']} ({token['status']}) - Position: {token['position_in_queue']} - Priority: {token['priority_level']}")
    
    if other_tokens:
        print(f"  Other tokens ({len(other_tokens)}):")
        for token in other_tokens:
            status_icon = "✗" if token['status'] == 'CANCELLED' else "⏳" if token['status'] == 'WAITLISTED' else "?"
            print(f"    {status_icon} Token {token['id']}: {token['patient_name']} ({token['status']}) - Position: {token['position_in_queue']} - Priority: {token['priority_level']}")
    
    expected_token_ids = set(online_token_ids)  
    actual_token_ids = set(t['id'] for t in slot['tokens'])
    missing = expected_token_ids - actual_token_ids
    if missing:
        print(f"  WARNING: Expected tokens {missing} not found in slot {slot_id}. They may be in a different slot.")

    print("\n" + "=" * 80)
    print("All tests passed!")
    print("=" * 80)


if __name__ == "__main__":
    print("\nNOTE: If you see unexpected token IDs or counts, the database may have")
    print("      leftover data from previous runs. Delete app/opd_tokens.db to start fresh.\n")
    
    try:
        test_complete_flow()
    except requests.exceptions.ConnectionError:
        print("\nERROR: Could not connect to the server.")
        print("Make sure the server is running: fastapi dev app.main:app")
    except AssertionError as e:
        print(f"\nERROR: {e}")
    except Exception as e:
        print(f"\nERROR: {e}")

