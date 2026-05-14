import random
from datetime import datetime, timedelta
import uuid

from database_config import Database

db = Database()


def random_bboxes():
    boxes = []
    for _ in range(1): #random.randint(2, 4)
        x1 = random.randint(0, 1500)
        y1 = random.randint(0, 800)
        x2 = x1 + random.randint(50, 400)
        y2 = y1 + random.randint(50, 400)
        boxes.append([x1, y1, x2, y2])
    return str(boxes)


def generate_duration_event_time(base_date):
    """
    Generates realistic from_time, to_time, duration
    """

    # pick a realistic start time
    # hour = random.choices(
    #     population=list(range(24)),
    #     weights=[1]*10 + [3]*6 + [6]*6 + [2]*2  # same traffic pattern
    # )[0]
    hour = random.randint(10, 20)  # only between 10 AM to 8 PM

    minute = random.randint(0, 59)
    second = random.randint(0, 59)

    from_time = base_date.replace(hour=hour, minute=minute, second=second)

    # 🎯 realistic dwell duration (in seconds)
    duration_sec = random.uniform(20, 200)# 20, 300
    # 20 sec to 5 min

    to_time = from_time + timedelta(seconds=duration_sec)

    return from_time, to_time, duration_sec


def generate_duration_events(db, store_id, zone_id, camera_id, behaviour_id, days=90):
    now = datetime.now()
    start_date = now #- timedelta(days=days)

    total_inserted = 0

    for day in range(days):
        base_date = start_date + timedelta(days=day)

        # vary events per day
        if base_date.weekday() < 5:
            events_today = random.randint(40, 80)#
        else:
            events_today = random.randint(80, 100)#

        for _ in range(events_today):

            from_time, to_time, duration = generate_duration_event_time(base_date)

            reference_id = str(uuid.uuid4())
            track_id = random.randint(1000, 9999)

            metadata_json = {
                "from_time": from_time.isoformat(),
                "to_time": to_time.isoformat(),
                "duration": round(duration, 6),  # keep precision
                "processing_flag": 2,
                "bboxes": random_bboxes()
            }

            image_paths = str([f"img_{uuid.uuid4().hex}.jpg"])

            ev_payload = {
                "zone_id": zone_id,
                "camera_id": camera_id,
                "behaviour_id": behaviour_id,
                "track_id": track_id,
                "event_type": "dwell",
                "event_timestamp": from_time.isoformat(),  # start time as event time
                "images": image_paths,
                "metadata_json": metadata_json,
                "reference_no": reference_id,
            }

            flag = db.add_event(store_id, ev_payload)

            if flag:
                total_inserted += 1

        print(f"📅 {base_date.date()} -> {events_today} duration events")

    print(f"\n✅ Total duration events inserted: {total_inserted}")

generate_duration_events(
    db=db,
    store_id=4,
    camera_id=6,
    zone_id=3,
    behaviour_id=2,  # e.g. dwell behaviour
    days=1
)

generate_duration_events(
    db=db,
    store_id=4,
    camera_id=7,
    zone_id=4,
    behaviour_id=2,  # e.g. dwell behaviour
    days=1
)

generate_duration_events(
    db=db,
    store_id=4,
    camera_id=8,
    zone_id=5,
    behaviour_id=2,  # e.g. dwell behaviour
    days=1
)

generate_duration_events(
    db=db,
    store_id=4,
    camera_id=9,
    zone_id=6,
    behaviour_id=2,  # e.g. dwell behaviour
    days=1
)