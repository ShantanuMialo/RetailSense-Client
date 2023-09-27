import os

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import VARCHAR, Column, Integer, Boolean, String, Float, DateTime, Date, func, ForeignKey, and_, distinct, Time
from sqlalchemy import create_engine


Base = declarative_base()


class Organizations(Base):
    __tablename__ = 'organizations'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))


class Stores(Base):
    __tablename__ = 'stores'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    organization_id = Column(Integer, ForeignKey('organizations.id'))


class Devices(Base):
    __tablename__ = 'devices'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True)
    name = Column(VARCHAR(50))
    device_key = Column(VARCHAR(500))
    store_id = Column(Integer, ForeignKey('stores.id'))


class ZoneCategory(Base):
    __tablename__ = 'zone_category'
    __table_args__ = {'extend_existing': True}

    zone_category_id = Column(Integer, primary_key=True)
    zone_name = Column(VARCHAR(50))
    
    
class Zone(Base):
    __tablename__ = 'zone'
    __table_args__ = {'extend_existing': True}

    zone_id = Column(Integer, primary_key=True)
    zone_name = Column(VARCHAR(50))
    
    zone_category_id = Column(Integer, ForeignKey('zone_category.zone_category_id'))
    
    roi = Column(VARCHAR(50))
    store_id = Column(Integer, ForeignKey('stores.id'))
    
    
class DwellZoneLogs(Base):
    __tablename__ = 'dwell_zone_logs'
    __table_args__ = {'extend_existing': True}
    
    log_id = Column(Integer, primary_key=True)
    
    camera_id = Column(Integer)
    zone_id = Column(Integer)
    track_id = Column(Integer)
    
    timestamp = Column(DateTime)
    start_times = Column(VARCHAR(None))
    end_times = Column(VARCHAR(None))
    duration = Column(Float)                # In seconds
    
    person_type = Column(VARCHAR(30))
    image = Column(VARCHAR(30))
    
    sync_status = Column(Boolean, default=False)
    img_sync_status = Column(Boolean, default=False)
    
class DwellZoneUnmannedLogs(Base):
    __tablename__ = 'dwell_zone_unmanned_logs'
    __table_args__ = {'extend_existing': True}
    
    log_id = Column(Integer, primary_key=True)
    
    camera_id = Column(Integer)
    zone_id = Column(Integer)
    
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    
    person_type = Column(VARCHAR(30))
    alert_type = Column(Integer)        # 0 - Unmanned, 1 - Customer unattended
    
    
class MannedZoneLogs(Base):
    __tablename__ = 'manned_zone_logs'
    __table_args__ = {'extend_existing': True}
    
    log_id = Column(Integer, primary_key=True)
    
    camera_id = Column(Integer)
    zone_id = Column(Integer)
    
    start_time = Column(DateTime)
    end_time = Column(DateTime)


class FootfallZoneLogs(Base):
    __tablename__ = 'footfall_zone_logs'
    __table_args__ = {'extend_existing': True}
    log_id = Column(Integer, primary_key=True)
    
    camera_id = Column(Integer)
    zone_id = Column(Integer)
    track_id = Column(Integer)
    
    timestamp = Column(DateTime)
    image_path = Column(String)
    
    age = Column(Integer)
    gender = Column(Integer)                                # 0=Female, 1=Male
    direction = Column(Integer)                             # 0=Entry, 1=Exit, -1=Unknown
    
    person_type = Column(String)                            # employee or customer
    person_distance = Column(Float)

    image = Column(VARCHAR(30))
    sync_status = Column(Boolean, default=False)
    img_sync_status = Column(Boolean, default=False)
    

class PersonType(Base):
    __tablename__ = 'person_type'
    __table_args__ = {'extend_existing': True}
    id = Column(Integer, primary_key=True)
    
    person_type_name = Column(String)
    embedding = Column(String)
    

# engine = create_engine('sqlite:///data/database.db', echo=False)
    
if "DATABASE_URL" in os.environ:
    database_path = os.environ["DATABASE_URL"]
else:
    database_path = 'sqlite:///data/database.db'

# database_path = 'postgresql://mialo_user:mialo123@localhost:5432/retailsense'
    
engine = create_engine(database_path, echo=False)

Base.metadata.create_all(engine)
