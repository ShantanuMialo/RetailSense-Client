"""
test_crud_apis.py
-----------------
Test cases for all CRUD APIs defined in crud_apis_v1.py.
Uses the `requests` library to call each endpoint.

Run:
    python test_crud_apis.py
    python test_crud_apis.py --base-url http://192.168.1.10:5000
"""

import argparse
import json
import requests

# ─── Config ───────────────────────────────────────────────────────────────────
DEFAULT_BASE_URL = "http://localhost:5000"
PREFIX = "/crudtest/v1"

# ─── Helpers ──────────────────────────────────────────────────────────────────

def url(base: str, path: str) -> str:
    return f"{base}{PREFIX}{path}"


def print_result(label: str, response: requests.Response):
    try:
        body = response.json()
    except Exception:
        body = response.text
    status = response.status_code
    ok = "✅" if status < 400 else "❌"
    print(f"{ok}  [{status}] {label}")
    print(f"    Response: {json.dumps(body, indent=6, default=str)}\n")


def print_section(title: str):
    print("\n" + "═" * 70)
    print(f"  {title}")
    print("═" * 70)


# ═════════════════════════════════════════════════════════════════════════════
#  1. ORGANIZATIONS
# ═════════════════════════════════════════════════════════════════════════════

def test_organizations(base: str):
    print_section("1. ORGANIZATIONS")

    # CREATE
    resp = requests.post(url(base, "/organizations/create"), json={
        "name": "Test Org",
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE organization (all fields)", resp)
    org_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/organizations/create"), json={})
    print_result("CREATE organization (no fields — all optional)", resp)

    resp = requests.post(url(base, "/organizations/create"), json={
        "name": "Partial Org"
    })
    print_result("CREATE organization (name only)", resp)
    soft_org_id = resp.json().get("id") if resp.status_code == 201 else None

    # READ — all optional filters
    resp = requests.get(url(base, "/organizations/read"))
    print_result("READ organizations (no filter → all records)", resp)

    resp = requests.get(url(base, "/organizations/read"), params={"name": "Test Org"})
    print_result("READ organizations (filter by name)", resp)

    resp = requests.get(url(base, "/organizations/read"), params={"id": org_id})
    print_result("READ organizations (filter by id)", resp)

    resp = requests.get(url(base, "/organizations/read"), params={"is_deleted": False})
    print_result("READ organizations (filter by is_deleted=False)", resp)

    # UPDATE
    if org_id:
        resp = requests.put(url(base, f"/organizations/update/{org_id}"), json={
            "name": "Updated Org Name",
            "modified_by": 2
        })
        print_result(f"UPDATE organization id={org_id} (name + modified_by)", resp)

        resp = requests.put(url(base, f"/organizations/update/{org_id}"), json={})
        print_result(f"UPDATE organization id={org_id} (empty body — no-op)", resp)

    resp = requests.put(url(base, "/organizations/update/999999"), json={"name": "Ghost"})
    print_result("UPDATE organization id=999999 (not found)", resp)

    # DELETE — soft
    if soft_org_id:
        resp = requests.delete(url(base, f"/organizations/delete/{soft_org_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE organization id={soft_org_id} soft_delete", resp)

    # DELETE — hard
    if org_id:
        resp = requests.delete(url(base, f"/organizations/delete/{org_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE organization id={org_id} hard_delete", resp)

    # DELETE — invalid type
    resp = requests.delete(url(base, "/organizations/delete/1"),
                           params={"delete_type": "invalid_type"})
    print_result("DELETE organization invalid delete_type", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  2. STORES
# ═════════════════════════════════════════════════════════════════════════════

def test_stores(base: str):
    print_section("2. STORES")

    resp = requests.post(url(base, "/stores/create"), json={
        "name": "Test Store",
        "organization_id": 1,
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE store (all fields)", resp)
    store_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/stores/create"), json={})
    print_result("CREATE store (no fields)", resp)

    resp = requests.post(url(base, "/stores/create"), json={"name": "Soft Store"})
    print_result("CREATE store (name only)", resp)
    soft_store_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/stores/read"))
    print_result("READ stores (no filter)", resp)

    resp = requests.get(url(base, "/stores/read"), params={"name": "Test Store"})
    print_result("READ stores (filter by name)", resp)

    resp = requests.get(url(base, "/stores/read"), params={"organization_id": 1})
    print_result("READ stores (filter by organization_id)", resp)

    if store_id:
        resp = requests.put(url(base, f"/stores/update/{store_id}"), json={
            "name": "Updated Store", "organization_id": 2
        })
        print_result(f"UPDATE store id={store_id}", resp)

    if soft_store_id:
        resp = requests.delete(url(base, f"/stores/delete/{soft_store_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE store id={soft_store_id} soft_delete", resp)

    if store_id:
        resp = requests.delete(url(base, f"/stores/delete/{store_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE store id={store_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  3. DEVICES
# ═════════════════════════════════════════════════════════════════════════════

def test_devices(base: str):
    print_section("3. DEVICES")

    resp = requests.post(url(base, "/devices/create"), json={
        "name": "Device A",
        "ip_address": "192.168.1.10",
        "store_id": 1,
        "status": True,
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE device (all fields)", resp)
    device_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/devices/create"), json={})
    print_result("CREATE device (no fields)", resp)

    resp = requests.post(url(base, "/devices/create"), json={"name": "Soft Device"})
    print_result("CREATE device (name only)", resp)
    soft_device_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/devices/read"))
    print_result("READ devices (no filter)", resp)

    resp = requests.get(url(base, "/devices/read"), params={"ip_address": "192.168.1.10"})
    print_result("READ devices (filter by ip_address)", resp)

    resp = requests.get(url(base, "/devices/read"), params={"status": True, "store_id": 1})
    print_result("READ devices (filter by status + store_id)", resp)

    if device_id:
        resp = requests.put(url(base, f"/devices/update/{device_id}"), json={
            "name": "Device A Updated", "status": False
        })
        print_result(f"UPDATE device id={device_id}", resp)

    if soft_device_id:
        resp = requests.delete(url(base, f"/devices/delete/{soft_device_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE device id={soft_device_id} soft_delete", resp)

    if device_id:
        resp = requests.delete(url(base, f"/devices/delete/{device_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE device id={device_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  4. CAMERA
# ═════════════════════════════════════════════════════════════════════════════

def test_camera(base: str):
    print_section("4. CAMERA")

    resp = requests.post(url(base, "/camera/create"), json={
        "name": "Cam 01",
        "ip_address": "192.168.1.20",
        "device_id": 1,
        "rtsp_url": "rtsp://192.168.1.20/stream",
        "store_id": 1,
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False,
        "current_camera_status": True
    })
    print_result("CREATE camera (all fields)", resp)
    cam_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/camera/create"), json={})
    print_result("CREATE camera (no fields)", resp)

    resp = requests.post(url(base, "/camera/create"), json={"name": "Soft Cam"})
    print_result("CREATE camera (name only)", resp)
    soft_cam_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/camera/read"))
    print_result("READ cameras (no filter)", resp)

    resp = requests.get(url(base, "/camera/read"), params={"store_id": 1})
    print_result("READ cameras (filter by store_id)", resp)

    resp = requests.get(url(base, "/camera/read"), params={"current_camera_status": True})
    print_result("READ cameras (filter by current_camera_status)", resp)

    if cam_id:
        resp = requests.put(url(base, f"/camera/update/{cam_id}"), json={
            "rtsp_url": "rtsp://192.168.1.20/stream2",
            "current_camera_status": False
        })
        print_result(f"UPDATE camera id={cam_id}", resp)

    if soft_cam_id:
        resp = requests.delete(url(base, f"/camera/delete/{soft_cam_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE camera id={soft_cam_id} soft_delete", resp)

    if cam_id:
        resp = requests.delete(url(base, f"/camera/delete/{cam_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE camera id={cam_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  5. ZONE
# ═════════════════════════════════════════════════════════════════════════════

def test_zone(base: str):
    print_section("5. ZONE")

    resp = requests.post(url(base, "/zone/create"), json={
        "name": "Zone A",
        "roi": "100,200,300,400",
        "camera_id": 1,
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE zone (all fields)", resp)
    zone_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/zone/create"), json={})
    print_result("CREATE zone (no fields)", resp)

    resp = requests.post(url(base, "/zone/create"), json={"name": "Soft Zone"})
    print_result("CREATE zone (name only)", resp)
    soft_zone_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/zone/read"))
    print_result("READ zones (no filter)", resp)

    resp = requests.get(url(base, "/zone/read"), params={"camera_id": 1})
    print_result("READ zones (filter by camera_id)", resp)

    resp = requests.get(url(base, "/zone/read"), params={"name": "Zone A"})
    print_result("READ zones (filter by name)", resp)

    if zone_id:
        resp = requests.put(url(base, f"/zone/update/{zone_id}"), json={
            "name": "Zone A Updated", "roi": "110,210,310,410"
        })
        print_result(f"UPDATE zone id={zone_id}", resp)

    if soft_zone_id:
        resp = requests.delete(url(base, f"/zone/delete/{soft_zone_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE zone id={soft_zone_id} soft_delete", resp)

    if zone_id:
        resp = requests.delete(url(base, f"/zone/delete/{zone_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE zone id={zone_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  6. ZONE_BEHAVIOURS
# ═════════════════════════════════════════════════════════════════════════════

def test_zone_behaviours(base: str):
    print_section("6. ZONE_BEHAVIOURS")

    resp = requests.post(url(base, "/zone_behaviours/create"), json={
        "name": "Intrusion Detection",
        "code": "INTRUSION"
    })
    print_result("CREATE zone_behaviour (all fields)", resp)
    zb_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/zone_behaviours/create"), json={})
    print_result("CREATE zone_behaviour (no fields)", resp)

    resp = requests.post(url(base, "/zone_behaviours/create"), json={"name": "Loitering"})
    print_result("CREATE zone_behaviour (name only)", resp)
    soft_zb_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/zone_behaviours/read"))
    print_result("READ zone_behaviours (no filter)", resp)

    resp = requests.get(url(base, "/zone_behaviours/read"), params={"code": "INTRUSION"})
    print_result("READ zone_behaviours (filter by code)", resp)

    if zb_id:
        resp = requests.put(url(base, f"/zone_behaviours/update/{zb_id}"), json={
            "name": "Updated Intrusion", "code": "INTRUSION_V2"
        })
        print_result(f"UPDATE zone_behaviour id={zb_id}", resp)

    # ZoneBehaviours has NO soft-delete column — soft_delete is a no-op
    if soft_zb_id:
        resp = requests.delete(url(base, f"/zone_behaviours/delete/{soft_zb_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE zone_behaviour id={soft_zb_id} soft_delete (no-op expected)", resp)

    if zb_id:
        resp = requests.delete(url(base, f"/zone_behaviours/delete/{zb_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE zone_behaviour id={zb_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  7. ZONE_BEHAVIOUR_ASSIGNMENT
# ═════════════════════════════════════════════════════════════════════════════

def test_zone_behaviour_assignment(base: str):
    print_section("7. ZONE_BEHAVIOUR_ASSIGNMENT")

    resp = requests.post(url(base, "/zone_behaviour_assignment/create"), json={
        "zone_id": 1,
        "behaviour_id": 1,
        "config": {"threshold": 5, "duration": 10},
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE zone_behaviour_assignment (all fields)", resp)
    zba_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/zone_behaviour_assignment/create"), json={})
    print_result("CREATE zone_behaviour_assignment (no fields)", resp)

    resp = requests.post(url(base, "/zone_behaviour_assignment/create"), json={"zone_id": 2})
    print_result("CREATE zone_behaviour_assignment (zone_id only)", resp)
    soft_zba_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/zone_behaviour_assignment/read"))
    print_result("READ zone_behaviour_assignments (no filter)", resp)

    resp = requests.get(url(base, "/zone_behaviour_assignment/read"), params={"zone_id": 1})
    print_result("READ zone_behaviour_assignments (filter by zone_id)", resp)

    resp = requests.get(url(base, "/zone_behaviour_assignment/read"),
                        params={"zone_id": 1, "behaviour_id": 1})
    print_result("READ zone_behaviour_assignments (filter by zone_id + behaviour_id)", resp)

    if zba_id:
        resp = requests.put(url(base, f"/zone_behaviour_assignment/update/{zba_id}"), json={
            "config": {"threshold": 10, "duration": 20}
        })
        print_result(f"UPDATE zone_behaviour_assignment id={zba_id}", resp)

    if soft_zba_id:
        resp = requests.delete(url(base, f"/zone_behaviour_assignment/delete/{soft_zba_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE zone_behaviour_assignment id={soft_zba_id} soft_delete", resp)

    if zba_id:
        resp = requests.delete(url(base, f"/zone_behaviour_assignment/delete/{zba_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE zone_behaviour_assignment id={zba_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  8. ZONE_TAGS
# ═════════════════════════════════════════════════════════════════════════════

def test_zone_tags(base: str):
    print_section("8. ZONE_TAGS")

    resp = requests.post(url(base, "/zone_tags/create"), json={"name": "Entry Tag"})
    print_result("CREATE zone_tag (name)", resp)
    zt_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/zone_tags/create"), json={})
    print_result("CREATE zone_tag (no fields)", resp)

    resp = requests.post(url(base, "/zone_tags/create"), json={"name": "Soft Tag"})
    print_result("CREATE zone_tag (name only, for soft delete test)", resp)
    soft_zt_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/zone_tags/read"))
    print_result("READ zone_tags (no filter)", resp)

    resp = requests.get(url(base, "/zone_tags/read"), params={"name": "Entry Tag"})
    print_result("READ zone_tags (filter by name)", resp)

    if zt_id:
        resp = requests.put(url(base, f"/zone_tags/update/{zt_id}"), json={"name": "Exit Tag"})
        print_result(f"UPDATE zone_tag id={zt_id}", resp)

    # ZoneTags has NO soft-delete column — no-op
    if soft_zt_id:
        resp = requests.delete(url(base, f"/zone_tags/delete/{soft_zt_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE zone_tag id={soft_zt_id} soft_delete (no-op expected)", resp)

    if zt_id:
        resp = requests.delete(url(base, f"/zone_tags/delete/{zt_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE zone_tag id={zt_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  9. ZONE_TAG_ASSIGNMENT
# ═════════════════════════════════════════════════════════════════════════════

def test_zone_tag_assignment(base: str):
    print_section("9. ZONE_TAG_ASSIGNMENT")

    resp = requests.post(url(base, "/zone_tag_assignment/create"), json={
        "zone_id": 1,
        "tag_id": 1,
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE zone_tag_assignment (all fields)", resp)
    zta_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/zone_tag_assignment/create"), json={})
    print_result("CREATE zone_tag_assignment (no fields)", resp)

    resp = requests.post(url(base, "/zone_tag_assignment/create"), json={"zone_id": 2, "tag_id": 2})
    print_result("CREATE zone_tag_assignment (zone_id + tag_id only)", resp)
    soft_zta_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/zone_tag_assignment/read"))
    print_result("READ zone_tag_assignments (no filter)", resp)

    resp = requests.get(url(base, "/zone_tag_assignment/read"), params={"zone_id": 1})
    print_result("READ zone_tag_assignments (filter by zone_id)", resp)

    resp = requests.get(url(base, "/zone_tag_assignment/read"), params={"tag_id": 1})
    print_result("READ zone_tag_assignments (filter by tag_id)", resp)

    if zta_id:
        resp = requests.put(url(base, f"/zone_tag_assignment/update/{zta_id}"), json={"tag_id": 3})
        print_result(f"UPDATE zone_tag_assignment id={zta_id}", resp)

    if soft_zta_id:
        resp = requests.delete(url(base, f"/zone_tag_assignment/delete/{soft_zta_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE zone_tag_assignment id={soft_zta_id} soft_delete", resp)

    if zta_id:
        resp = requests.delete(url(base, f"/zone_tag_assignment/delete/{zta_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE zone_tag_assignment id={zta_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  10. EVENTS
# ═════════════════════════════════════════════════════════════════════════════

def test_events(base: str):
    print_section("10. EVENTS")

    resp = requests.post(url(base, "/events/create"), json={
        "zone_id": 1,
        "store_id": 1,
        "camera_id": 1,
        "behaviour_id": 1,
        "track_id": 42,
        "event_type": "entry",
        "event_date": "2024-01-15T10:30:00",
        "event_time": "10:30:00",
        "image_paths": "/images/event_001.jpg",
        "event_metadata": {"confidence": 0.95},
        "reference_no": "EVT-001",
        "name": "Entry Event",
        "code": "ENT",
        "description": "Person entered zone A",
        "created_by": 1,
        "modified_by": 1,
        "is_deleted": False
    })
    print_result("CREATE event (all fields)", resp)
    event_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/events/create"), json={})
    print_result("CREATE event (no fields)", resp)

    resp = requests.post(url(base, "/events/create"), json={
        "event_type": "exit", "store_id": 1
    })
    print_result("CREATE event (event_type + store_id only)", resp)
    soft_event_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/events/read"))
    print_result("READ events (no filter)", resp)

    resp = requests.get(url(base, "/events/read"), params={"event_type": "entry"})
    print_result("READ events (filter by event_type)", resp)

    resp = requests.get(url(base, "/events/read"), params={"store_id": 1, "zone_id": 1})
    print_result("READ events (filter by store_id + zone_id)", resp)

    resp = requests.get(url(base, "/events/read"), params={"reference_no": "EVT-001"})
    print_result("READ events (filter by reference_no)", resp)

    if event_id:
        resp = requests.put(url(base, f"/events/update/{event_id}"), json={
            "description": "Updated description",
            "event_metadata": {"confidence": 0.99}
        })
        print_result(f"UPDATE event id={event_id}", resp)

    if soft_event_id:
        resp = requests.delete(url(base, f"/events/delete/{soft_event_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE event id={soft_event_id} soft_delete", resp)

    if event_id:
        resp = requests.delete(url(base, f"/events/delete/{event_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE event id={event_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  11. PERSON_TYPE
# ═════════════════════════════════════════════════════════════════════════════

def test_person_type(base: str):
    print_section("11. PERSON_TYPE")

    resp = requests.post(url(base, "/person_type/create"), json={
        "person_type_name": "Employee",
        "embedding": "0.1,0.2,0.3",
        "image_path": "/images/employee.jpg"
    })
    print_result("CREATE person_type (all fields)", resp)
    pt_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/person_type/create"), json={})
    print_result("CREATE person_type (no fields)", resp)

    resp = requests.post(url(base, "/person_type/create"), json={"person_type_name": "Visitor"})
    print_result("CREATE person_type (person_type_name only)", resp)
    soft_pt_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/person_type/read"))
    print_result("READ person_types (no filter)", resp)

    resp = requests.get(url(base, "/person_type/read"), params={"person_type_name": "Employee"})
    print_result("READ person_types (filter by person_type_name)", resp)

    if pt_id:
        resp = requests.put(url(base, f"/person_type/update/{pt_id}"), json={
            "person_type_name": "Staff", "image_path": "/images/staff.jpg"
        })
        print_result(f"UPDATE person_type id={pt_id}", resp)

    # PersonType has NO soft-delete column — no-op
    if soft_pt_id:
        resp = requests.delete(url(base, f"/person_type/delete/{soft_pt_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE person_type id={soft_pt_id} soft_delete (no-op expected)", resp)

    if pt_id:
        resp = requests.delete(url(base, f"/person_type/delete/{pt_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE person_type id={pt_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  12. USER
# ═════════════════════════════════════════════════════════════════════════════

def test_user(base: str):
    print_section("12. USER")

    resp = requests.post(url(base, "/user/create"), json={
        "username": "john.doe",
        "password": "SecurePass@123",
        "name": "John Doe",
        "designation": "Manager",
        "session_time": 60,
        "user_dashboard": "default"
    })
    print_result("CREATE user (all fields, password hidden in logs)", resp)
    user_id = resp.json().get("user_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/user/create"), json={})
    print_result("CREATE user (no fields)", resp)

    resp = requests.post(url(base, "/user/create"), json={"username": "soft.user"})
    print_result("CREATE user (username only)", resp)
    soft_user_id = resp.json().get("user_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/user/read"))
    print_result("READ users (no filter — password excluded)", resp)

    resp = requests.get(url(base, "/user/read"), params={"username": "john.doe"})
    print_result("READ users (filter by username)", resp)

    resp = requests.get(url(base, "/user/read"), params={"designation": "Manager"})
    print_result("READ users (filter by designation)", resp)

    if user_id:
        resp = requests.put(url(base, f"/user/update/{user_id}"), json={
            "name": "Johnathan Doe", "designation": "Senior Manager"
        })
        print_result(f"UPDATE user id={user_id}", resp)

    # User has NO soft-delete column — no-op
    if soft_user_id:
        resp = requests.delete(url(base, f"/user/delete/{soft_user_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE user id={soft_user_id} soft_delete (no-op expected)", resp)

    if user_id:
        resp = requests.delete(url(base, f"/user/delete/{user_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE user id={user_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  13. ROLE
# ═════════════════════════════════════════════════════════════════════════════

def test_role(base: str):
    print_section("13. ROLE")

    resp = requests.post(url(base, "/role/create"), json={"role_name": "Admin"})
    print_result("CREATE role (role_name)", resp)
    role_id = resp.json().get("role_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/role/create"), json={})
    print_result("CREATE role (no fields → default Super Admin)", resp)

    resp = requests.post(url(base, "/role/create"), json={"role_name": "Soft Role"})
    print_result("CREATE role (for soft delete test)", resp)
    soft_role_id = resp.json().get("role_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/role/read"))
    print_result("READ roles (no filter)", resp)

    resp = requests.get(url(base, "/role/read"), params={"role_name": "Admin"})
    print_result("READ roles (filter by role_name)", resp)

    if role_id:
        resp = requests.put(url(base, f"/role/update/{role_id}"), json={"role_name": "Super Admin"})
        print_result(f"UPDATE role id={role_id}", resp)

    # Role has NO soft-delete column — no-op
    if soft_role_id:
        resp = requests.delete(url(base, f"/role/delete/{soft_role_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE role id={soft_role_id} soft_delete (no-op expected)", resp)

    if role_id:
        resp = requests.delete(url(base, f"/role/delete/{role_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE role id={role_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  14. USER_ROLE_MAPPING
# ═════════════════════════════════════════════════════════════════════════════

def test_user_role_mapping(base: str):
    print_section("14. USER_ROLE_MAPPING")

    resp = requests.post(url(base, "/user_role_mapping/create"), json={
        "user_id": 1, "role_id": 1
    })
    print_result("CREATE user_role_mapping (user_id + role_id)", resp)
    urm_id = resp.json().get("user_role_mapping_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/user_role_mapping/create"), json={})
    print_result("CREATE user_role_mapping (no fields)", resp)

    resp = requests.post(url(base, "/user_role_mapping/create"), json={"user_id": 2})
    print_result("CREATE user_role_mapping (user_id only)", resp)
    soft_urm_id = resp.json().get("user_role_mapping_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/user_role_mapping/read"))
    print_result("READ user_role_mappings (no filter)", resp)

    resp = requests.get(url(base, "/user_role_mapping/read"), params={"user_id": 1})
    print_result("READ user_role_mappings (filter by user_id)", resp)

    resp = requests.get(url(base, "/user_role_mapping/read"), params={"role_id": 1})
    print_result("READ user_role_mappings (filter by role_id)", resp)

    if urm_id:
        resp = requests.put(url(base, f"/user_role_mapping/update/{urm_id}"), json={"role_id": 2})
        print_result(f"UPDATE user_role_mapping id={urm_id}", resp)

    # UserRoleMapping has NO soft-delete column — no-op
    if soft_urm_id:
        resp = requests.delete(url(base, f"/user_role_mapping/delete/{soft_urm_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE user_role_mapping id={soft_urm_id} soft_delete (no-op expected)", resp)

    if urm_id:
        resp = requests.delete(url(base, f"/user_role_mapping/delete/{urm_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE user_role_mapping id={urm_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  15. ACCESS_LEVEL
# ═════════════════════════════════════════════════════════════════════════════

def test_access_level(base: str):
    print_section("15. ACCESS_LEVEL")

    resp = requests.post(url(base, "/access_level/create"), json={"access_level_name": "Full Access"})
    print_result("CREATE access_level (name)", resp)
    al_id = resp.json().get("access_level_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/access_level/create"), json={})
    print_result("CREATE access_level (no fields)", resp)

    resp = requests.post(url(base, "/access_level/create"), json={"access_level_name": "Read Only"})
    print_result("CREATE access_level (Read Only)", resp)
    soft_al_id = resp.json().get("access_level_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/access_level/read"))
    print_result("READ access_levels (no filter)", resp)

    resp = requests.get(url(base, "/access_level/read"), params={"access_level_name": "Full Access"})
    print_result("READ access_levels (filter by name)", resp)

    if al_id:
        resp = requests.put(url(base, f"/access_level/update/{al_id}"), json={
            "access_level_name": "Admin Access"
        })
        print_result(f"UPDATE access_level id={al_id}", resp)

    # AccessLevel has NO soft-delete column — no-op
    if soft_al_id:
        resp = requests.delete(url(base, f"/access_level/delete/{soft_al_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE access_level id={soft_al_id} soft_delete (no-op expected)", resp)

    if al_id:
        resp = requests.delete(url(base, f"/access_level/delete/{al_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE access_level id={al_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  16. ACCESS
# ═════════════════════════════════════════════════════════════════════════════

def test_access(base: str):
    print_section("16. ACCESS")

    resp = requests.post(url(base, "/access/create"), json={
        "role_id": 1,
        "organization_id": 1,
        "store_id": 1,
        "access_level": [1, 2],
        "permission": [0]
    })
    print_result("CREATE access (all fields)", resp)
    acc_id = resp.json().get("access_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/access/create"), json={})
    print_result("CREATE access (no fields)", resp)

    resp = requests.post(url(base, "/access/create"), json={"role_id": 2, "store_id": 2})
    print_result("CREATE access (role_id + store_id only)", resp)
    soft_acc_id = resp.json().get("access_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/access/read"))
    print_result("READ access (no filter)", resp)

    resp = requests.get(url(base, "/access/read"), params={"role_id": 1})
    print_result("READ access (filter by role_id)", resp)

    resp = requests.get(url(base, "/access/read"), params={"organization_id": 1, "store_id": 1})
    print_result("READ access (filter by organization_id + store_id)", resp)

    if acc_id:
        resp = requests.put(url(base, f"/access/update/{acc_id}"), json={
            "permission": [1, 2], "access_level": [1]
        })
        print_result(f"UPDATE access id={acc_id}", resp)

    # Access has NO soft-delete column — no-op
    if soft_acc_id:
        resp = requests.delete(url(base, f"/access/delete/{soft_acc_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE access id={soft_acc_id} soft_delete (no-op expected)", resp)

    if acc_id:
        resp = requests.delete(url(base, f"/access/delete/{acc_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE access id={acc_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  17. REGISTERED_USERS
# ═════════════════════════════════════════════════════════════════════════════

def test_registered_users(base: str):
    print_section("17. REGISTERED_USERS")

    resp = requests.post(url(base, "/registered_users/create"), json={
        "employee_id": "EMP001",
        "name": "Alice Smith",
        "mobile": "9876543210",
        "email": "alice@example.com",
        "blacklist": False,
        "store_id": 1
    })
    print_result("CREATE registered_user (all fields)", resp)
    ru_id = resp.json().get("register_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/registered_users/create"), json={})
    print_result("CREATE registered_user (no fields)", resp)

    resp = requests.post(url(base, "/registered_users/create"), json={
        "name": "Bob Jones", "store_id": 1
    })
    print_result("CREATE registered_user (name + store_id)", resp)
    soft_ru_id = resp.json().get("register_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/registered_users/read"))
    print_result("READ registered_users (no filter)", resp)

    resp = requests.get(url(base, "/registered_users/read"), params={"store_id": 1})
    print_result("READ registered_users (filter by store_id)", resp)

    resp = requests.get(url(base, "/registered_users/read"), params={"blacklist": False})
    print_result("READ registered_users (filter by blacklist=False)", resp)

    resp = requests.get(url(base, "/registered_users/read"), params={"email": "alice@example.com"})
    print_result("READ registered_users (filter by email)", resp)

    if ru_id:
        resp = requests.put(url(base, f"/registered_users/update/{ru_id}"), json={
            "blacklist": True, "mobile": "1234567890"
        })
        print_result(f"UPDATE registered_user id={ru_id}", resp)

    # RegisteredUsers soft-delete column is delete_status (integer)
    if soft_ru_id:
        resp = requests.delete(url(base, f"/registered_users/delete/{soft_ru_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE registered_user id={soft_ru_id} soft_delete (delete_status→1)", resp)

    if ru_id:
        resp = requests.delete(url(base, f"/registered_users/delete/{ru_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE registered_user id={ru_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  18. REGISTERED_IMAGES
# ═════════════════════════════════════════════════════════════════════════════

def test_registered_images(base: str):
    print_section("18. REGISTERED_IMAGES")

    resp = requests.post(url(base, "/registered_images/create"), json={
        "register_id": 1,
        "image_path": "/images/registered/alice_01.jpg"
    })
    print_result("CREATE registered_image (all fields)", resp)
    ri_id = resp.json().get("image_id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/registered_images/create"), json={})
    print_result("CREATE registered_image (no fields)", resp)

    resp = requests.post(url(base, "/registered_images/create"), json={"register_id": 2})
    print_result("CREATE registered_image (register_id only)", resp)
    soft_ri_id = resp.json().get("image_id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/registered_images/read"))
    print_result("READ registered_images (no filter)", resp)

    resp = requests.get(url(base, "/registered_images/read"), params={"register_id": 1})
    print_result("READ registered_images (filter by register_id)", resp)

    if ri_id:
        resp = requests.put(url(base, f"/registered_images/update/{ri_id}"), json={
            "image_path": "/images/registered/alice_updated.jpg"
        })
        print_result(f"UPDATE registered_image id={ri_id}", resp)

    # RegisteredImages has NO soft-delete column — no-op
    if soft_ri_id:
        resp = requests.delete(url(base, f"/registered_images/delete/{soft_ri_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE registered_image id={soft_ri_id} soft_delete (no-op expected)", resp)

    if ri_id:
        resp = requests.delete(url(base, f"/registered_images/delete/{ri_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE registered_image id={ri_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  19. FEEDBACK_QUESTIONS
# ═════════════════════════════════════════════════════════════════════════════

def test_feedback_questions(base: str):
    print_section("19. FEEDBACK_QUESTIONS")

    resp = requests.post(url(base, "/feedback_questions/create"), json={
        "rating_id": 1,
        "question": "How satisfied are you with our service?"
    })
    print_result("CREATE feedback_question (all fields)", resp)
    fq_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/feedback_questions/create"), json={})
    print_result("CREATE feedback_question (no fields)", resp)

    resp = requests.post(url(base, "/feedback_questions/create"), json={
        "question": "Would you recommend us?"
    })
    print_result("CREATE feedback_question (question only)", resp)
    soft_fq_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/feedback_questions/read"))
    print_result("READ feedback_questions (no filter)", resp)

    resp = requests.get(url(base, "/feedback_questions/read"), params={"rating_id": 1})
    print_result("READ feedback_questions (filter by rating_id)", resp)

    if fq_id:
        resp = requests.put(url(base, f"/feedback_questions/update/{fq_id}"), json={
            "question": "How would you rate our service? (Updated)"
        })
        print_result(f"UPDATE feedback_question id={fq_id}", resp)

    # FeedbackQuestions has NO soft-delete column — no-op
    if soft_fq_id:
        resp = requests.delete(url(base, f"/feedback_questions/delete/{soft_fq_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE feedback_question id={soft_fq_id} soft_delete (no-op expected)", resp)

    if fq_id:
        resp = requests.delete(url(base, f"/feedback_questions/delete/{fq_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE feedback_question id={fq_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  20. FEEDBACK_ANSWERS
# ═════════════════════════════════════════════════════════════════════════════

def test_feedback_answers(base: str):
    print_section("20. FEEDBACK_ANSWERS")

    resp = requests.post(url(base, "/feedback_answers/create"), json={
        "store_id": 1,
        "rating_id": 5,
        "question_ids": "1,2,3",
        "is_open_feedback": True,
        "customer_feedback": "Great service overall!",
        "customer_feedback_summary": "Positive experience",
        "customer_feedback_sentiment": 5,
        "audio_filename": "feedback_001.wav",
        "is_processed": False
    })
    print_result("CREATE feedback_answer (all fields)", resp)
    fa_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/feedback_answers/create"), json={})
    print_result("CREATE feedback_answer (no fields)", resp)

    resp = requests.post(url(base, "/feedback_answers/create"), json={
        "store_id": 1, "rating_id": 3
    })
    print_result("CREATE feedback_answer (store_id + rating_id only)", resp)
    soft_fa_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/feedback_answers/read"))
    print_result("READ feedback_answers (no filter)", resp)

    resp = requests.get(url(base, "/feedback_answers/read"), params={"store_id": 1})
    print_result("READ feedback_answers (filter by store_id)", resp)

    resp = requests.get(url(base, "/feedback_answers/read"), params={"rating_id": 5})
    print_result("READ feedback_answers (filter by rating_id)", resp)

    resp = requests.get(url(base, "/feedback_answers/read"),
                        params={"is_open_feedback": True, "is_processed": False})
    print_result("READ feedback_answers (filter by is_open_feedback + is_processed)", resp)

    if fa_id:
        resp = requests.put(url(base, f"/feedback_answers/update/{fa_id}"), json={
            "is_processed": True,
            "customer_feedback_summary": "Updated summary"
        })
        print_result(f"UPDATE feedback_answer id={fa_id}", resp)

    # FeedbackAnswers has NO soft-delete column — no-op
    if soft_fa_id:
        resp = requests.delete(url(base, f"/feedback_answers/delete/{soft_fa_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE feedback_answer id={soft_fa_id} soft_delete (no-op expected)", resp)

    if fa_id:
        resp = requests.delete(url(base, f"/feedback_answers/delete/{fa_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE feedback_answer id={fa_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  21. CAMERA_LOGS
# ═════════════════════════════════════════════════════════════════════════════

def test_camera_logs(base: str):
    print_section("21. CAMERA_LOGS")

    resp = requests.post(url(base, "/camera_logs/create"), json={
        "camera_id": 1,
        "store_id": 1,
        "offline_timestamp": "2024-01-15T08:00:00",
        "online_timestamp": "2024-01-15T08:05:00",
        "duration": 300.0,
        "camera_status": False
    })
    print_result("CREATE camera_log (all fields)", resp)
    cl_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.post(url(base, "/camera_logs/create"), json={})
    print_result("CREATE camera_log (no fields)", resp)

    resp = requests.post(url(base, "/camera_logs/create"), json={
        "camera_id": 2, "store_id": 1
    })
    print_result("CREATE camera_log (camera_id + store_id only)", resp)
    soft_cl_id = resp.json().get("id") if resp.status_code == 201 else None

    resp = requests.get(url(base, "/camera_logs/read"))
    print_result("READ camera_logs (no filter)", resp)

    resp = requests.get(url(base, "/camera_logs/read"), params={"camera_id": 1})
    print_result("READ camera_logs (filter by camera_id)", resp)

    resp = requests.get(url(base, "/camera_logs/read"), params={"store_id": 1, "camera_status": False})
    print_result("READ camera_logs (filter by store_id + camera_status)", resp)

    if cl_id:
        resp = requests.put(url(base, f"/camera_logs/update/{cl_id}"), json={
            "duration": 360.0, "camera_status": True,
            "online_timestamp": "2024-01-15T08:06:00"
        })
        print_result(f"UPDATE camera_log id={cl_id}", resp)

    # CameraLogs has NO soft-delete column — no-op
    if soft_cl_id:
        resp = requests.delete(url(base, f"/camera_logs/delete/{soft_cl_id}"),
                               params={"delete_type": "soft_delete"})
        print_result(f"DELETE camera_log id={soft_cl_id} soft_delete (no-op expected)", resp)

    if cl_id:
        resp = requests.delete(url(base, f"/camera_logs/delete/{cl_id}"),
                               params={"delete_type": "hard_delete"})
        print_result(f"DELETE camera_log id={cl_id} hard_delete", resp)


# ═════════════════════════════════════════════════════════════════════════════
#  MAIN — run all tests
# ═════════════════════════════════════════════════════════════════════════════

def run_all(base_url: str):
    print(f"\n{'█' * 70}")
    print(f"  CRUD API TEST SUITE")
    print(f"  Base URL : {base_url}{PREFIX}")
    print(f"{'█' * 70}")

    tests = [
        test_organizations,
        # test_stores,
        # test_devices,
        # test_camera,
        # test_zone,
        # test_zone_behaviours,
        # test_zone_behaviour_assignment,
        # test_zone_tags,
        # test_zone_tag_assignment,
        # test_events,
        # test_person_type,
        # test_user,
        # test_role,
        # test_user_role_mapping,
        # test_access_level,
        # test_access,
        # test_registered_users,
        # test_registered_images,
        # test_feedback_questions,
        # test_feedback_answers,
        # test_camera_logs,
    ]

    passed = 0
    failed = 0

    for test_fn in tests:
        try:
            test_fn(base_url)
            passed += 1
        except requests.exceptions.ConnectionError:
            print(f"\n❌  CONNECTION ERROR — is the server running at {base_url} ?")
            failed += 1
            break
        except Exception as exc:
            print(f"\n❌  UNEXPECTED ERROR in {test_fn.__name__}: {exc}")
            failed += 1

    print("\n" + "═" * 70)
    print(f"  TEST SUITE COMPLETE  |  Sections run: {passed}  |  Errors: {failed}")
    print("═" * 70 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CRUD API Test Suite")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Flask server base URL (default: {DEFAULT_BASE_URL})"
    )
    args = parser.parse_args()
    run_all(args.base_url)