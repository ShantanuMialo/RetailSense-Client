import random
from datetime import datetime, timedelta
import uuid
from database_config import Database

db = Database()


# ----------------------------
# Helpers
# ----------------------------

def random_bbox():
    x1 = random.randint(0, 1500)
    y1 = random.randint(0, 800)
    x2 = x1 + random.randint(50, 400)
    y2 = y1 + random.randint(50, 400)
    return [float(x1), float(y1), float(x2), float(y2)]


def random_bboxes():
    boxes = []
    for _ in range(1): #random.randint(2, 5)
        boxes.append([
            random.randint(0, 1500),
            random.randint(0, 800),
            random.randint(300, 1900),
            random.randint(300, 1080)
        ])
    return str(boxes)


def random_age():
    return random.randint(18, 60)


def random_gender():
    return random.choice([0, 1])  # ✅ strictly 0 or 1


# ----------------------------
# Time Distribution
# ----------------------------

# def generate_time_for_day(base_date):
#     hour_weights = {
#         **{h: 1 for h in range(0, 10)},
#         **{h: 3 for h in range(10, 16)},
#         **{h: 6 for h in range(16, 22)},
#         **{h: 2 for h in range(22, 24)}
#     }

#     hours = list(hour_weights.keys())
#     weights = list(hour_weights.values())

#     hour = random.choices(hours, weights=weights)[0]
#     minute = random.randint(0, 59)
#     second = random.randint(0, 59)

#     return base_date.replace(hour=hour, minute=minute, second=second)

def generate_time_for_day(base_date):
    hour = random.randint(10, 20)  # only between 10 AM to 8 PM
    minute = random.randint(0, 59)
    second = random.randint(0, 59)

    return base_date.replace(hour=hour, minute=minute, second=second)

def get_daily_event_count(day_index, base_date):
    weekday = base_date.weekday()

    if weekday < 5:
        base = random.randint(60, 120)
    else:
        base = random.randint(120, 220)

    trend_factor = 1 + (day_index / 180)
    noise = random.uniform(0.8, 1.2)

    return int(base * trend_factor * noise)


# ----------------------------
# Main Generator
# ----------------------------

def generate_events(db, store_id, zone_id, camera_id, days=90):
    now = datetime.now()
    start_date = now# - timedelta(days=days)

    total_inserted = 0

    for day in range(days):
        base_date = start_date + timedelta(days=day)
        events_today = get_daily_event_count(day, base_date)

        for _ in range(events_today):

            event_time = generate_time_for_day(base_date)

            # shared identifiers
            reference_id = str(uuid.uuid4())
            track_id = random.randint(1000, 9999)

            # direction logic
            if 10 <= event_time.hour <= 16:
                direction = 0 if random.random() < 0.6 else 1
            elif 17 <= event_time.hour <= 22:
                direction = 1 if random.random() < 0.7 else 0
            else:
                direction = random.choice([0, 1])

            # demographic data
            age = random_age()
            gender = random_gender()

            metadata_json = {
                "direction": direction,
                "age": age,
                "age_average": age,   # ✅ same as age
                "gender": gender,     # ✅ 0 or 1 only
                "first_bbox": random_bbox(),
                "bboxes": random_bboxes(),
                "processing_flag": 2
            }

            image_paths = str([f"img_{uuid.uuid4().hex}.jpg"])

            # ✅ create paired rows
            for behaviour_id in [1, 5]:
                if behaviour_id == 1:
                    keys_to_remove = {'age', 'age_average', 'gender'}
                    metadata_json_ = {k: v for k, v in metadata_json.items() if k not in keys_to_remove}
                elif behaviour_id == 5:
                    keys_to_remove = {'direction', 'first_bbox'}
                    metadata_json_ = {k: v for k, v in metadata_json.items() if k not in keys_to_remove}

                ev_payload = {
                    "zone_id": zone_id,
                    "camera_id": camera_id,
                    "behaviour_id": behaviour_id,
                    "track_id": track_id,
                    "event_type": "footfall",
                    "event_timestamp": event_time.isoformat(),
                    "images": image_paths,
                    "metadata_json": metadata_json_,
                    "reference_no": reference_id,
                }

                flag = db.add_event(store_id, ev_payload)

                if flag:
                    total_inserted += 1

        print(f"📅 {base_date.date()} -> {events_today} events (x2 rows)")

    print(f"\n✅ Total rows inserted: {total_inserted}")


# ----------------------------
# Run
# ----------------------------

generate_events(
    db=db,
    store_id=4,
    camera_id=5,
    zone_id=8,
    days=1
)
