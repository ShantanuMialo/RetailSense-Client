import os
import uuid
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import VARCHAR, Column, Integer, Boolean, String, Float, DateTime, Date, func, ForeignKey, and_, distinct, Time,UUID
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
import datetime

# to manual db setup
import psycopg2
from sqlalchemy.engine.url import make_url

Base = declarative_base()


class Organizations(Base):
    __tablename__ = 'organizations'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    organization_key = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False)
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag


class Stores(Base):
    __tablename__ = 'stores'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    store_key = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False)
    organization_id = Column(Integer, ForeignKey('organizations.id'))
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)

class Devices(Base):
    __tablename__ = 'devices'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    device_key = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False)
    ip_address = Column(VARCHAR(500))
    store_id = Column(Integer, ForeignKey('stores.id'))
    status = Column(Boolean, default=True)  # True for online, False for offline
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag


class Camera(Base):
    __tablename__ = 'camera'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    name = Column(String)
    ip_address = Column(String)
    device_id = Column(Integer, ForeignKey('devices.id')) #for syncing the camera details to the device
    rtsp_url = Column(String)
    store_id = Column(Integer, ForeignKey('stores.id'))
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag
    current_camera_status = Column(Boolean)
    
class Zone(Base):
    __tablename__ = 'zone'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    roi = Column(VARCHAR(50))
    camera_id = Column(Integer, ForeignKey('camera.id'))
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag

class ZoneBehaviours(Base):
    __tablename__ = 'zone_behaviours'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    code = Column(VARCHAR(50))


class ZoneBehaviourAssignment(Base):
    __tablename__ = 'zone_behaviour_assignment'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    zone_id = Column(Integer, ForeignKey('zone.id'))
    behaviour_id = Column(Integer, ForeignKey('zone_behaviours.id'))
    config = Column(JSONB)
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag


class ZoneTags(Base):
    __tablename__ = 'zone_tags'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    
class ZoneTagAssignment(Base):
    __tablename__ = 'zone_tag_assignment'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    zone_id = Column(Integer, ForeignKey('zone.id'))
    tag_id = Column(Integer, ForeignKey('zone_tags.id'))
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag


class Events(Base):
    __tablename__ = 'events'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    zone_id = Column(Integer, ForeignKey('zone.id'))
    store_id = Column(Integer, ForeignKey('stores.id'))
    camera_id = Column(Integer, ForeignKey('camera.id'))
    behaviour_id = Column(Integer, ForeignKey('zone_behaviours.id'))
    track_id = Column(Integer)
    event_type = Column(VARCHAR(50))  # e.g., 'entry', 'exit', 'dwell'
    event_date = Column(DateTime, default=datetime.datetime.now)
    event_time = Column(Time)
    image_paths = Column(String)
    event_metadata = Column(JSONB)  # Additional metadata for the event
    reference_no = Column(String) # for finding unique person across different events occurs in a timestamp
    unique_reference_no = Column(String) # for finding unique person across different events occurs in different timestamp [finding unique person across different timestamp]
    is_embeddings_saved = Column(Boolean, default=False) # whether the person embeddings for the event has been saved or not
    
    name = Column(VARCHAR(50))
    code = Column(VARCHAR(50))
    description = Column(VARCHAR(500))
    created_by = Column(Integer, ForeignKey('user.user_id'))
    created_at = Column(DateTime, default=datetime.datetime.now)
    modified_by = Column(Integer, ForeignKey('user.user_id'))
    modified_at = Column(DateTime, default=datetime.datetime.now)
    is_deleted = Column(Boolean, default=False)  # Soft delete flag

class EventsPersonEmbeddings(Base):
    __tablename__ = 'events_person_embeddings'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    event_id = Column(Integer)
    embedding = Column(String)
    
class PersonType(Base):
    __tablename__ = 'person_type'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    
    person_type_name = Column(String)
    embedding = Column(String)
    image_path = Column(String)

class User(Base):
    __tablename__ = 'user'
    __table_args__ = {'extend_existing': True}
    user_id = Column(Integer, primary_key=True)
    username = Column(String(200))
    password = Column(String(500))
    name = Column(String(500))
    designation = Column(String(500))
    session_time = Column(Integer)#in minutes
    last_login = Column(DateTime)
    user_dashboard = Column(String) # for widgets

class Role(Base):
    __tablename__ = 'role'
    __table_args__ = {'extend_existing': True}
    role_id = Column(Integer, primary_key=True)
    role_name = Column(String(200), default='Super Admin')

class UserRoleMapping(Base):
    __tablename__ = 'user_role_mapping'
    __table_args__ = {'extend_existing': True}
    user_role_mapping_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.user_id'))
    role_id = Column(Integer, ForeignKey('role.role_id'))

class AccessLevel(Base):
    __tablename__ = 'access_level'
    __table_args__ = {'extend_existing': True}
    access_level_id = Column(Integer, primary_key=True)
    access_level_name = Column(String(50))

class Access(Base):
    __tablename__ = 'access'
    __table_args__ = {'extend_existing': True}
    access_id = Column(Integer, primary_key=True)
    role_id = Column(Integer, ForeignKey('role.role_id'))#unique roles have the unique organization_id
    organization_id = Column(Integer, ForeignKey('organizations.id'))#SAME role_id rows have SAME organization_id 
    store_id = Column(Integer) #role_id may have multiple access with multiple permissions with multiple access_levels
                                #one role_id may have access to multiple stores
                                #multiple role_id may have access to same stores
    access_level = Column(ARRAY(Integer))#multiple access_levels_id
    permission = Column(ARRAY(Integer)) #0-all, 1-read, 2-write, 3-delete
    
###############       Face Recognition Tables       ###############

class RegisteredUsers(Base):
    __tablename__ = 'registered_users'
    
    register_id = Column(Integer, primary_key=True)
    employee_id = Column(String)
    name = Column(String)
    mobile = Column(String)
    email = Column(String)
    blacklist = Column(Boolean, default=False)
    
    delete_status = Column(Integer, default=0)
    created_time = Column(DateTime)
    last_updated_time = Column(DateTime)

    store_id = Column(Integer, ForeignKey('stores.id'))
    
class RegisteredImages(Base):
    __tablename__ = 'registered_images'
    image_id = Column(Integer, primary_key=True)
    register_id = Column(Integer, ForeignKey('registered_users.register_id'))
    image_path = Column(String)

attr_dict = {'__tablename__': 'embeddings',
             'embedding_id': Column(Integer, primary_key=True),
             'embedding_class': Column(Integer),
             'register_id': Column(Integer, ForeignKey('registered_users.register_id'))
             }

for i in range(0, 512):
    attr_dict['vector{}'.format(i)] = Column(Float)

Embeddings = type('embeddings', (Base,), attr_dict)

class FeedbackQuestions(Base):
    __tablename__ = 'feedback_questions'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    rating_id = Column(Integer)
    question = Column(String)

class FeedbackAnswers(Base):
    __tablename__ = 'feedback_answers'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    store_id = Column(Integer, ForeignKey('stores.id'))
    rating_id = Column(Integer)
    question_ids = Column(String)
    timestamp = Column(DateTime, default=datetime.datetime.now)
    
    is_open_feedback = Column(Boolean, default=False)
    customer_feedback = Column(String, default=None) # full text feedback from customer
    customer_feedback_summary = Column(String, default=None) # summary of the feedback from llm
    customer_feedback_sentiment = Column(Integer, default=None) # star rating out of 5 stars from llm

    audio_filename = Column(String, default=None) # filename of the audio feedback from customer
    is_processed = Column(Boolean, default=False) # whether the feedback has been processed by whisperX & llm or not

class CameraLogs(Base):
    __tablename__ = 'camera_logs'
    __table_args__ = {'extend_existing': True}
    
    id = Column(Integer, primary_key=True)
    camera_id = Column(Integer)
    store_id = Column(Integer)
    offline_timestamp = Column(DateTime)
    online_timestamp = Column(DateTime)
    duration = Column(Float)
    camera_status = Column(Boolean)

DATABASE_URL = os.getenv('DATABASE_URL')
# print('DATABASE_URL', DATABASE_URL)

if not DATABASE_URL:
    engine = create_engine('sqlite:///data/database.db', echo=False)
else:
    engine = create_engine(DATABASE_URL, echo=False)

# database_path = 'postgresql://harristeeter:harristeeter123@192.168.20.135:5433/retailsense_server_new'

# if database_path:
#     # Parse DB URL
#     url = make_url(database_path)
#     db_name = url.database
#     tmp_url = url.set(database='postgres')

#     # Connect to default 'postgres' DB to check/create target DB
#     conn = psycopg2.connect(
#         dbname='postgres',
#         user=url.username,
#         password=url.password,
#         host=url.host,
#         port=url.port
#     )
#     conn.autocommit = True
#     cur = conn.cursor()
#     cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (db_name,))
#     exists = cur.fetchone()
#     if not exists:
#         cur.execute(f'CREATE DATABASE "{db_name}"')
#     cur.close()
#     conn.close()
#     engine = create_engine(database_path, echo=False)

Base.metadata.create_all(engine)
