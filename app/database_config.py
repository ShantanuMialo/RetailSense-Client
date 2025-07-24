import time
import logging
import numpy as np
import os
from sqlalchemy.orm import sessionmaker, scoped_session
import datetime
from sqlalchemy import func, text
from database_init import *
from passlib.hash import sha256_crypt
import datetime
import traceback
from PIL import Image, ImageDraw
import pandas as pd
from storage import Storage
import register_face as rf
storage = Storage()

image_util = storage.storage_class()

os.makedirs('data', exist_ok=True)
os.makedirs('data/logs/', exist_ok=True)
os.makedirs('data/img/', exist_ok=True)

from logging.handlers import RotatingFileHandler
logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/dbfunc.log', maxBytes=50 * 1024 * 1024, backupCount=4)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)


class Database:
    def get_all_organizations(self):
        session = self.Session()
        try:
            orgs = session.query(Organizations).filter_by(is_deleted=False).all()
            return orgs
        finally:
            session.close()

    def get_all_stores(self):
        session = self.Session()
        try:
            stores = session.query(Stores).filter_by(is_deleted=False).all()
            return stores
        finally:
            session.close()

    def get_all_devices(self):
        session = self.Session()
        try:
            devices = session.query(Devices).filter_by(is_deleted=False).all()
            return devices
        finally:
            session.close()

    def get_all_cameras(self):
        session = self.Session()
        try:
            cameras = session.query(Camera).filter_by(is_deleted=False).all()
            return cameras
        finally:
            session.close()

    def get_all_zones(self):
        session = self.Session()
        try:
            zones = session.query(Zone).filter_by(is_deleted=False).all()
            return zones
        finally:
            session.close()

    def get_all_zone_behaviour_assignments(self):
        session = self.Session()
        try:
            zbas = session.query(ZoneBehaviourAssignment).filter_by(is_deleted=False).all()
            return zbas
        finally:
            session.close()

    def get_all_zone_tag_assignments(self):
        session = self.Session()
        try:
            ztas = session.query(ZoneTagAssignment).filter_by(is_deleted=False).all()
            return ztas
        finally:
            session.close()

    def get_all_events(self):
        session = self.Session()
        try:
            events = session.query(Events).filter_by(is_deleted=False).all()
            return events
        finally:
            session.close()
    # CRUD for Events
    def create_event(self, zone_id, behaviour_id, track_id, event_type, event_date, event_time, image_path, metadata, name, code, description, created_by):
        session = self.Session()
        try:
            event = Events(
                zone_id=zone_id,
                behaviour_id=behaviour_id,
                track_id=track_id,
                event_type=event_type,
                event_date=event_date,
                event_time=event_time,
                image_path=image_path,
                metadata=metadata,
                name=name,
                code=code,
                description=description,
                created_by=created_by
            )
            session.add(event)
            session.commit()
            return event.id
        except Exception as e:
            logger.exception('Failed to create event')
            session.rollback()
            return None
        finally:
            session.close()

    def get_event(self, event_id):
        session = self.Session()
        try:
            event = session.query(Events).filter_by(id=event_id, is_deleted=False).first()
            return event
        finally:
            session.close()

    # GET for ZoneBehaviours
    def get_zone_behaviours(self):
        session = self.Session()
        try:
            behaviours = session.query(ZoneBehaviours).all()
            return behaviours
        finally:
            session.close()

    # GET for ZoneTags
    def get_zone_tags(self):
        session = self.Session()
        try:
            tags = session.query(ZoneTags).all()
            return tags
        finally:
            session.close()
    # CRUD for Organizations
    def create_organization(self, name, created_by):
        session = self.Session()
        try:
            org = Organizations(name=name, created_by=created_by)
            session.add(org)
            session.commit()
            return org.id
        except Exception as e:
            logger.exception('Failed to create organization')
            session.rollback()
            return None
        finally:
            session.close()

    def get_organization(self, org_id):
        session = self.Session()
        try:
            org = session.query(Organizations).filter_by(id=org_id, is_deleted=False).first()
            return org
        finally:
            session.close()

    def update_organization(self, org_id, name, modified_by):
        session = self.Session()
        try:
            org = session.query(Organizations).filter_by(id=org_id, is_deleted=False).first()
            if org:
                org.name = name
                org.modified_by = modified_by
                org.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update organization')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_organization(self, org_id, modified_by):
        session = self.Session()
        try:
            org = session.query(Organizations).filter_by(id=org_id, is_deleted=False).first()
            if org:
                org.is_deleted = True
                org.modified_by = modified_by
                org.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete organization')
            session.rollback()
            return False
        finally:
            session.close()

    # CRUD for Stores
    def create_store(self, name, organization_id, created_by):
        session = self.Session()
        try:
            store = Stores(name=name, organization_id=organization_id, created_by=created_by)
            session.add(store)
            session.commit()
            return store.id
        except Exception as e:
            logger.exception('Failed to create store')
            session.rollback()
            return None
        finally:
            session.close()

    def get_store(self, store_id):
        session = self.Session()
        try:
            store = session.query(Stores).filter_by(id=store_id, is_deleted=False).first()
            return store
        finally:
            session.close()

    def update_store(self, store_id, name, modified_by):
        session = self.Session()
        try:
            store = session.query(Stores).filter_by(id=store_id, is_deleted=False).first()
            if store:
                store.name = name
                store.modified_by = modified_by
                store.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update store')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_store(self, store_id, modified_by):
        session = self.Session()
        try:
            store = session.query(Stores).filter_by(id=store_id, is_deleted=False).first()
            if store:
                store.is_deleted = True
                store.modified_by = modified_by
                store.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete store')
            session.rollback()
            return False
        finally:
            session.close()

    # CRUD for Devices
    def create_device(self, name, ip_address, store_id, status, created_by):
        session = self.Session()
        try:
            device = Devices(name=name, ip_address=ip_address, store_id=store_id, status=status, created_by=created_by)
            session.add(device)
            session.commit()
            return device.id
        except Exception as e:
            logger.exception('Failed to create device')
            session.rollback()
            return None
        finally:
            session.close()

    def get_device(self, device_id):
        session = self.Session()
        try:
            device = session.query(Devices).filter_by(id=device_id, is_deleted=False).first()
            return device
        finally:
            session.close()

    def update_device(self, device_id, name, ip_address, status, modified_by):
        session = self.Session()
        try:
            device = session.query(Devices).filter_by(id=device_id, is_deleted=False).first()
            if device:
                device.name = name
                device.ip_address = ip_address
                device.status = status
                device.modified_by = modified_by
                device.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update device')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_device(self, device_id, modified_by):
        session = self.Session()
        try:
            device = session.query(Devices).filter_by(id=device_id, is_deleted=False).first()
            if device:
                device.is_deleted = True
                device.modified_by = modified_by
                device.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete device')
            session.rollback()
            return False
        finally:
            session.close()

    # CRUD for Camera
    def create_camera(self, name, ip_address, device_id, rtsp_url, store_id, created_by):
        session = self.Session()
        try:
            camera = Camera(name=name, ip_address=ip_address, device_id=device_id, rtsp_url=rtsp_url, store_id=store_id, created_by=created_by)
            session.add(camera)
            session.commit()
            return camera.id
        except Exception as e:
            logger.exception('Failed to create camera')
            session.rollback()
            return None
        finally:
            session.close()

    def get_camera(self, camera_id):
        session = self.Session()
        try:
            camera = session.query(Camera).filter_by(id=camera_id, is_deleted=False).first()
            return camera
        finally:
            session.close()

    def update_camera(self, camera_id, name, ip_address, rtsp_url, modified_by):
        session = self.Session()
        try:
            camera = session.query(Camera).filter_by(id=camera_id, is_deleted=False).first()
            if camera:
                camera.name = name
                camera.ip_address = ip_address
                camera.rtsp_url = rtsp_url
                camera.modified_by = modified_by
                camera.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update camera')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_camera(self, camera_id, modified_by):
        session = self.Session()
        try:
            camera = session.query(Camera).filter_by(id=camera_id, is_deleted=False).first()
            if camera:
                camera.is_deleted = True
                camera.modified_by = modified_by
                camera.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete camera')
            session.rollback()
            return False
        finally:
            session.close()

    # CRUD for Zone
    def create_zone(self, name, roi, camera_id, created_by):
        session = self.Session()
        try:
            zone = Zone(name=name, roi=roi, camera_id=camera_id, created_by=created_by)
            session.add(zone)
            session.commit()
            return zone.id
        except Exception as e:
            logger.exception('Failed to create zone')
            session.rollback()
            return None
        finally:
            session.close()

    def get_zone(self, zone_id):
        session = self.Session()
        try:
            zone = session.query(Zone).filter_by(id=zone_id, is_deleted=False).first()
            return zone
        finally:
            session.close()

    def update_zone(self, zone_id, name, roi, modified_by):
        session = self.Session()
        try:
            zone = session.query(Zone).filter_by(id=zone_id, is_deleted=False).first()
            if zone:
                zone.name = name
                zone.roi = roi
                zone.modified_by = modified_by
                zone.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update zone')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_zone(self, zone_id, modified_by):
        session = self.Session()
        try:
            zone = session.query(Zone).filter_by(id=zone_id, is_deleted=False).first()
            if zone:
                zone.is_deleted = True
                zone.modified_by = modified_by
                zone.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete zone')
            session.rollback()
            return False
        finally:
            session.close()

    # CRUD for ZoneBehaviourAssignment
    def create_zone_behaviour_assignment(self, zone_id, behaviour_id, config, created_by):
        session = self.Session()
        try:
            zba = ZoneBehaviourAssignment(zone_id=zone_id, behaviour_id=behaviour_id, config=config, created_by=created_by)
            session.add(zba)
            session.commit()
            return zba.id
        except Exception as e:
            logger.exception('Failed to create zone behaviour assignment')
            session.rollback()
            return None
        finally:
            session.close()

    def get_zone_behaviour_assignment(self, zba_id):
        session = self.Session()
        try:
            zba = session.query(ZoneBehaviourAssignment).filter_by(id=zba_id, is_deleted=False).first()
            return zba
        finally:
            session.close()

    def update_zone_behaviour_assignment(self, zba_id, config, modified_by):
        session = self.Session()
        try:
            zba = session.query(ZoneBehaviourAssignment).filter_by(id=zba_id, is_deleted=False).first()
            if zba:
                zba.config = config
                zba.modified_by = modified_by
                zba.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update zone behaviour assignment')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_zone_behaviour_assignment(self, zba_id, modified_by):
        session = self.Session()
        try:
            zba = session.query(ZoneBehaviourAssignment).filter_by(id=zba_id, is_deleted=False).first()
            if zba:
                zba.is_deleted = True
                zba.modified_by = modified_by
                zba.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete zone behaviour assignment')
            session.rollback()
            return False
        finally:
            session.close()

    # CRUD for ZoneTagAssignment
    def create_zone_tag_assignment(self, zone_id, tag_id, created_by):
        session = self.Session()
        try:
            zta = ZoneTagAssignment(zone_id=zone_id, tag_id=tag_id, created_by=created_by)
            session.add(zta)
            session.commit()
            return zta.id
        except Exception as e:
            logger.exception('Failed to create zone tag assignment')
            session.rollback()
            return None
        finally:
            session.close()

    def get_zone_tag_assignment(self, zta_id):
        session = self.Session()
        try:
            zta = session.query(ZoneTagAssignment).filter_by(id=zta_id, is_deleted=False).first()
            return zta
        finally:
            session.close()

    def update_zone_tag_assignment(self, zta_id, tag_id, modified_by):
        session = self.Session()
        try:
            zta = session.query(ZoneTagAssignment).filter_by(id=zta_id, is_deleted=False).first()
            if zta:
                zta.tag_id = tag_id
                zta.modified_by = modified_by
                zta.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to update zone tag assignment')
            session.rollback()
            return False
        finally:
            session.close()

    def delete_zone_tag_assignment(self, zta_id, modified_by):
        session = self.Session()
        try:
            zta = session.query(ZoneTagAssignment).filter_by(id=zta_id, is_deleted=False).first()
            if zta:
                zta.is_deleted = True
                zta.modified_by = modified_by
                zta.modified_at = datetime.datetime.now()
                session.commit()
                return True
            return False
        except Exception as e:
            logger.exception('Failed to delete zone tag assignment')
            session.rollback()
            return False
        finally:
            session.close()
    def __init__(self):
        session = sessionmaker(bind=engine)
        self.Session = scoped_session(session)

    def authorize_device(self, device_key):
        session = self.Session()
        
        try:
            result = session.query(Devices).filter(Devices.device_key == device_key).first()
            store_id = result.store_id
        except:
            logger.exception("Failed authorising device")
            store_id = None
            
        session.close()
        return store_id
    
    def add_dwell_log(self, camera_id, zone_id, track_id, start_times, end_times, duration, person_type, timestamp, image):
        session = self.Session()               
        try:                                       
            log = DwellZoneLogs(camera_id=camera_id,
                                zone_id=zone_id,
                       track_id=track_id,
                       start_times=start_times,
                       end_times=end_times,
                       duration=duration,
                       person_type=person_type,
                       timestamp=timestamp, image=image)
            session.add(log)                                                  
            session.commit()
            
            log_id = log.log_id                                                      
        except Exception as e:
            log_id = 0                                                     
            logger.exception('Failed to add dwell log')                        
            session.rollback()                                                    
        session.close()
        
        return log_id
    
    def add_dwell_unmanned_log(self, camera_id, zone_id, start_time, end_time, person_type, alert_type):
        session = self.Session()               
        
        log_id = 0
        try:                                       
            log = DwellZoneUnmannedLogs(camera_id=camera_id,
                                        zone_id=zone_id,
                       start_time=start_time,
                       end_time=end_time,
                       person_type=person_type,
                       alert_type=alert_type)
            session.add(log)                                                  
            session.commit() 
            log_id = log.log_id                                                      
        except Exception as e:                                                     
            logger.exception('Failed to add dwell unmanned log')                        
            session.rollback()                                                     
        session.close()
        
        return log_id
    
    def add_unmanned_log(self, camera_id, zone_id, start_time, end_time):
        session = self.Session()  
        log_id = 0             
        try:                                       
            log = MannedZoneLogs(camera_id=camera_id,
                                 zone_id=zone_id,
                       start_time=start_time,
                       end_time=end_time)
            session.add(log)                                                  
            session.commit()       
            log_id = log.log_id                                                
        except Exception as e:                                                     
            logger.exception('Failed to add manned log')                        
            session.rollback()                                                     
        session.close()
        
        return log_id
    
    def cash_counter_details(self,store_id):
        session = self.Session()
        data = []
        try:
            zone_category_id = session.query(ZoneCategory.zone_category_id) \
                            .filter(func.lower((ZoneCategory.zone_name)) == "cash counter").all()
            
            result = session.query(Zone.zone_name,Zone.zone_id) \
                            .filter(Zone.zone_category_id == zone_category_id[0][0],Zone.store_id == store_id).all()
            for label,value in result:
                data.append({"label":label,"value":value})

        except Exception as e:
            logger.exception(f"Failed to get cash counter details {e}")
            session.rollback()

        finally:
            session.close()
            return data
        
    def cash_counter_overview(self,from_date,to_date,store_id):
        session = self.Session()
        data = {}
        from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        try:
            zone_id = [i["value"] for i in self.cash_counter_details(store_id)]

            result = session.query(Zone.zone_name,func.avg(DwellZoneLogs.duration).label("average wait time")) \
                            .outerjoin(Zone,Zone.zone_id == DwellZoneLogs.zone_id) \
                            .filter(DwellZoneLogs.zone_id.in_(zone_id),DwellZoneLogs.timestamp.between(from_date,to_date)) \
                            .group_by(Zone.zone_name) \
                            .all()
            
            for id,duration in result:
                data[str(id)] = duration

        except Exception as e:
            logger.exception(f"Failed to get cash counter overview {e}")
            session.rollback()

        finally:
            session.close()
            return data
        
    def cash_counter_overview_table(self,from_date,to_date,store_id):
        session = self.Session()
        data = []
        from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        try:
            zone_category_id = session.query(ZoneCategory.zone_category_id).filter(func.lower((ZoneCategory.zone_name)) == "cash counter").all()
            
            result = session.query(Zone.zone_name,func.avg(DwellZoneLogs.duration).label('average wait time'),func.max(DwellZoneLogs.duration).label('maximum wait time'),func.min(DwellZoneLogs.duration).label('min wait time'),func.count(DwellZoneLogs.log_id).label('people count')) \
                            .outerjoin(DwellZoneLogs,Zone.zone_id == DwellZoneLogs.zone_id) \
                            .filter(Zone.zone_category_id == zone_category_id[0][0],Zone.store_id == store_id,DwellZoneLogs.timestamp.between(from_date,to_date)) \
                            .group_by(Zone.zone_name) \
                            .order_by(Zone.zone_name) \
                            .all()
            
            for row in result:
                data.append({
                            "Counter_Name": row[0],
                            "Avg_Wait_Time": row[1],
                            "Maximum_Wait_Time": row[2],
                            "Min_Wait_Time": row[3],
                            "People_Count": row[4]
                        })
            
        except Exception as e:
            logger.exception(f"Failed to get cash counter overview table data {e}")
            session.rollback()

        finally:
            session.close()
            return data

    def cash_counter_hourly_count(self,zone_id,date):
        session = self.Session()
        data = {}
        date = datetime.datetime.strptime(date,"%Y-%m-%d").date()
        try:
            result = session.query(func.extract('hour',DwellZoneLogs.timestamp).label('h'),func.avg(DwellZoneLogs.duration).label('average wait time')) \
                                    .filter(func.cast(DwellZoneLogs.timestamp,Date) == date,DwellZoneLogs.zone_id == zone_id) \
                                    .group_by(func.extract('hour', DwellZoneLogs.timestamp)).order_by('h').all()

            active_hours = list(set([int(i[0]) for i in result]))
            for i in range(24):
                if i not in active_hours:
                    result.insert(i,(i,0))

            for hours,avg_wait_time in result:
                if int(hours) not in data:
                    data[str(int(hours))] = float(round(avg_wait_time))

        except Exception as e:
            logger.exception(f"Failed to get hourly cash counter data")
            session.rollback()

        finally:
            session.close()
            return data
        
    def get_store_details(self,organization_id):
        session = self.Session()
        data = []

        try:
            if not organization_id:
                result = session.query(Stores.id,Stores.name,Organizations.id,Organizations.name)\
                        .join(Organizations, Organizations.id==Stores.organization_id)\
                        .all()

            else:
                result = session.query(Stores.id,Stores.name,Organizations.id,Organizations.name)\
                        .join(Organizations, Organizations.id==Stores.organization_id)\
                        .filter(Stores.organization_id == organization_id).all()

            for st_id,st_name,org_id,org_name in result:
                data.append({"store_label":st_name,"store_value":st_id,"organization_label":org_name,"organization_value":org_id})

        except Exception as e:
            logger.exception(f"Failed to get store details {e}")
            session.rollback()

        finally:
            session.close()
            return data

    def unmanned_log_table(self,from_date,to_date,zone_id):
        session = self.Session()
        data = []
        from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        bagger_unmanned = 0
        bagger_unattended = 0
        cashier_unmanned = 0
        cashier_unattended = 0
        
        try:
            if int(zone_id)==0:
                result = session.query(Zone.zone_name,DwellZoneUnmannedLogs.person_type,DwellZoneUnmannedLogs.start_time,DwellZoneUnmannedLogs.end_time,DwellZoneUnmannedLogs.alert_type) \
                                .outerjoin(Zone,Zone.zone_id == DwellZoneUnmannedLogs.zone_id) \
                                .filter(func.cast(DwellZoneUnmannedLogs.start_time,Date).between(from_date,to_date)) \
                                .all()
            
            else:
                result = session.query(Zone.zone_name,DwellZoneUnmannedLogs.person_type,DwellZoneUnmannedLogs.start_time,DwellZoneUnmannedLogs.end_time,DwellZoneUnmannedLogs.alert_type) \
                                .outerjoin(Zone,Zone.zone_id == DwellZoneUnmannedLogs.zone_id) \
                                .filter(DwellZoneUnmannedLogs.zone_id == zone_id,func.cast(DwellZoneUnmannedLogs.start_time,Date).between(from_date,to_date)) \
                                .all()
            for name,person_type,start_time,end_time,alert_type in result:
                total_duration = (end_time-start_time)
                total_seconds = int(total_duration.total_seconds())

                hours, remainder = divmod(total_seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                
                if person_type=="bagger":
                    if alert_type == 0:
                        bagger_unmanned += 1
                    elif alert_type == 1:
                        bagger_unattended += 1
                elif person_type=="cashier":
                    if alert_type == 0:
                        cashier_unmanned += 1
                    elif alert_type == 1:
                        cashier_unattended += 1

                if alert_type == 0:
                    alert_type = "Unmanned"
                elif alert_type == 0:
                    alert_type = "Customer unattended"
                
                data.append({"Zone_name":name,
                             "Person_type":person_type,
                             "Start_time":str(start_time),
                             "Duration":f"{hours:02d}:{minutes:02d}:{seconds:02d}",
                             "Alert_type": alert_type})
                
        except Exception as e:
            logger.exception(f"Failed to get Unmanned details {e}")
            session.rollback()

        finally:
            session.close()
            return data,bagger_unmanned,bagger_unattended,cashier_unmanned,cashier_unattended
        
    def manned_log_table(self,from_date,to_date,zone_id):
        session = self.Session()
        data = []
        from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        
        try:
            if int(zone_id)==0:
                result = session.query(Zone.zone_name,MannedZoneLogs.start_time,MannedZoneLogs.end_time) \
                                .outerjoin(Zone,Zone.zone_id == MannedZoneLogs.zone_id) \
                                .filter(func.cast(MannedZoneLogs.start_time,Date).between(from_date,to_date)) \
                                .all()
            
            else:
                result = session.query(Zone.zone_name,MannedZoneLogs.start_time,MannedZoneLogs.end_time) \
                                .outerjoin(Zone,Zone.zone_id == MannedZoneLogs.zone_id) \
                                .filter(MannedZoneLogs.zone_id == zone_id,func.cast(MannedZoneLogs.start_time,Date).between(from_date,to_date)) \
                                .all()
            
            for name,start_time,end_time in result:
                total_duration = (end_time-start_time)
                total_seconds = int(total_duration.total_seconds())

                hours, remainder = divmod(total_seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                data.append({"Zone_name":name,
                             "Person_type":"Cashier",
                             "Start_time":str(start_time),
                             "Duration":f"{hours:02d}:{minutes:02d}:{seconds:02d}",
                             "Alert_type": "Unmanned"})
                
        except Exception as e:
            logger.exception(f"Failed to get Manned details {e}")
            session.rollback()

        finally:
            session.close()
            return data
        
    def get_entry_occupancy_count_old(self,store_id):
        session = self.Session()
        date = datetime.date.today()
        Entry_count = 0
        Exit_count = 0

        result = session.query(FootfallZoneLogs.direction,func.count(FootfallZoneLogs.log_id).label('Count')) \
                        .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                        .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date,Zone.store_id == store_id, FootfallZoneLogs.user_id==None) \
                        .group_by(FootfallZoneLogs.direction).all()
        for direction,count in result:
            if direction == 0:
                Entry_count = count
            if direction == 1:
                Exit_count = count

        Occupied_count = int(Entry_count) - int(Exit_count)
        if Occupied_count < 0:
            Occupied_count = 0

        return Entry_count,Occupied_count
    
    def footfall_hourly_count(self,date,store_id,zone_id):
        session = self.Session()
        date = datetime.datetime.strptime(date,"%Y-%m-%d").date()
        data = {}
        try:
            result = session.query(func.extract('hour',FootfallZoneLogs.timestamp).label('h'),FootfallZoneLogs.gender,func.count(FootfallZoneLogs.log_id).label('count')) \
                            .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                            .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date,Zone.store_id == store_id,FootfallZoneLogs.direction == 0, FootfallZoneLogs.user_id==None) \
            
            if zone_id:
                result = result.filter(FootfallZoneLogs.zone_id==zone_id)
            
            result = result\
                        .group_by(func.extract('hour', FootfallZoneLogs.timestamp)) \
                        .group_by(FootfallZoneLogs.gender) \
                        .order_by('h').all()
            
            result_0 = session.query(func.cast(FootfallZoneLogs.timestamp,Time).label('Time'),FootfallZoneLogs.direction) \
                            .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                            .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date,Zone.store_id == store_id, FootfallZoneLogs.user_id==None) \
        
            if zone_id:
                result_0 = result_0.filter(FootfallZoneLogs.zone_id==zone_id)
        
            result_0 = result_0.order_by('Time').all()
            
            first_entry_record = None
            last_exit_record = None

            for time, direction in result_0:
                if direction == 0 and first_entry_record is None:
                    first_entry_record = (str(time), direction)
                elif direction == 1:
                    last_exit_record = (str(time), direction)

            
            for hour, gender, count in result:
                hour = int(hour)
                # {0:"Male", 1:"Female"}
                gender_label = "Male" if gender == 0 else "Female"
    
                if hour not in data:
                    data[hour] = {"Female": 0, "Male": 0,"Total":0}
    
                data[hour][gender_label] += count
                data[hour]["Total"] += count
            for hour in range(24):
                if hour not in data:
                    data[hour] = {"Female": 0, "Male": 0, "Total":0}

            sorted_data = {i:data[i] for i in sorted(list(data.keys()))}
            
            output1, output2, output3 = sorted_data,first_entry_record[0],last_exit_record[0]

        except Exception as e:
            logger.exception(f"Failed to get hourly footfall data-{e}")
            session.rollback()
            output1, output2, output3 = {}, '', ''

        finally:
            session.close()
            #print(type(sorted_data), type(first_entry_record[0]), type(last_exit_record[0]))
            #return sorted_data,first_entry_record[0],last_exit_record[0]
            return output1, output2, output3

    def get_demographics_gender_data(self,from_date,to_date,store_id,zone_id):
        session = self.Session()
        #from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        #to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        #to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        data = {}

        try:
            result = session.query(FootfallZoneLogs.gender,func.count(FootfallZoneLogs.log_id).label('Count')) \
                            .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                            .filter(FootfallZoneLogs.timestamp.between(from_date,to_date),Zone.store_id == store_id,FootfallZoneLogs.direction == 0, FootfallZoneLogs.user_id==None) 
            
            if zone_id:
                result = result.filter(FootfallZoneLogs.zone_id==zone_id)

            result = result.group_by(FootfallZoneLogs.gender).all()
            
            for gender,count in result:
                # {0:"Male", 1:"Female"}
                if gender == 0:
                    data["Male"] = count
                if gender == 1:
                    data["Female"] = count

        except Exception as e:
            logger.exception(f"Failed to get gender demographics data, {e}")
            session.rollback()

        finally:
            session.close()
            return data

    def get_demographics_age_data(self,from_date,to_date,store_id,zone_id):
        session = self.Session()
        #from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        #to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        #to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        # Define age groups as (from_age, to_age, group_name)
        age_groups = [
            (0, 12, 'Child'),
            (13, 17, 'Teen'),
            (18, 24, 'Young Adult'),
            (25, 44, 'Adult'),
            (45, 64, 'Middle Aged'),
            (65, 120, 'Senior')
        ]
        data = {}

        try:
            for from_age, to_age, group_name in age_groups:
                result = session.query(FootfallZoneLogs.gender,FootfallZoneLogs.age,func.count(FootfallZoneLogs.log_id).label('Count')) \
                                .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                                .filter(FootfallZoneLogs.timestamp.between(from_date,to_date),FootfallZoneLogs.age.between(from_age,to_age),Zone.store_id == store_id,FootfallZoneLogs.direction == 0, FootfallZoneLogs.user_id==None) 
                if zone_id:
                    result = result.filter(FootfallZoneLogs.zone_id==zone_id)
                result = result.group_by(FootfallZoneLogs.gender) \
                                .group_by(FootfallZoneLogs.age) \
                                .all()
                data[group_name] = {'Total':0,'Female':0,'Male':0}
                for gender,age,count in result:
                    data[group_name]['Total'] += count
                    if gender == 0:
                        data[group_name]['Male'] += count
                    if gender == 1:
                        data[group_name]['Female'] += count
                # Remove 0-valued groups for UI
                if data[group_name]['Total'] == 0:
                    del data[group_name]
        except Exception as e:
            logger.exception(f"Failed to get age demographics data, {e}")
            session.rollback()
        finally:
            session.close()
            return data

    def add_footfall_log(self, camera_id, zone_id, track_id, age, gender, direction, person_distance, person_type, timestamp, image_path, image, bbox, user_id, user_name, is_allowed):
        session = self.Session()               
        try:                                       
            log = FootfallZoneLogs(camera_id=camera_id,
                                zone_id=zone_id,
                       track_id=track_id,
                       age=age,
                       gender = gender,
                       direction = direction,
                       person_distance = person_distance,
                       person_type= person_type,
                       timestamp=timestamp,
                       image_path = image_path,
                       image = image,
                       bbox = bbox,
                       user_id = user_id,
                       user_name = user_name,
                       is_allowed = is_allowed)
            
            session.add(log)                                                  
            session.commit()
            
            log_id = log.log_id                                                      
        except Exception as e:
            log_id = 0                                                     
            logger.exception('Failed to add footfall log')                        
            session.rollback()
        session.close()
        
        return log_id      

    def create_users(self, username, password, name, role_id, designation, session_time):
        session = self.Session()
        try:
            user_data = session.query(User).filter(User.username==username).first()
            if user_data:
                output = {'type':0, 'msg':'username is not available'}
            else:
                user_data = User(username=username, 
                                password=sha256_crypt.hash(password), 
                                name=name,
                                designation=designation,
                                session_time=session_time)
                session.add(user_data)
                session.commit()

                role_data = UserRoleMapping(user_id=user_data.user_id,role_id=role_id)
                session.add(role_data)
                session.commit()

                output = {'type':1, 'msg':'User is created', 'user_id':user_data.user_id}

        except Exception as e:
            session.rollback()
            logger.exception(f'error in create users - {e}')
            output = {'type':0, 'msg':'User is not Created'}

        finally:
            session.close()
            return output

    def get_user_details(self, username, password):
        session = self.Session()
        response = {'type': 0,'user_id':-1,'msg': 'Failed to get user details'}
        try:
            #print(username, password)
            result = session.query(User).filter(User.username == username).first()
            result_dict = result.__dict__
            print('result_dict', result_dict)
            if result_dict['username'] == username and sha256_crypt.verify(password, result_dict['password']):
                user_id = result_dict["user_id"]
                session_time = result_dict["session_time"]
                response = {'user_id':user_id, 'session_time':session_time}

                result.last_login = datetime.datetime.now()
                session.commit()
        except Exception as e:
            traceback.print_exc()
            session.rollback()
            logging.exception(f'Failed to get user details-{e}')
            #print("excepion", e)
        finally:
            session.close()
        return response

    def get_cameras_old(self, store_id:int):
        session = self.Session()
        data = []
        try:
            results = session.query(Camera, Devices, Stores)\
                .join(Devices, Devices.id==Camera.device_id)\
                .join(Stores, Stores.id==Devices.store_id)\
                .filter(Camera.delete_status==False)

            if store_id:
                results = results.filter(Stores.id==store_id)

            results = results.all()

            for result in results:
                data.append({
                        'camera_id': result.Camera.camera_id,
                        'device_id': result.Camera.device_id,
                        'camera_name': result.Camera.camera_name,
                        'rtsp_link': result.Camera.rtsp_link,
                        'store_id': result.Stores.id,
                        'store_name': result.Stores.name,
                        'location': result.Camera.location,
                        'create_datetime': result.Camera.create_datetime,
                    })

        except Exception as e:
            logger.exception(f'Error in get_cameras - {e}')

        finally:
            session.close()
            return data

    def get_cameras(self, store_id:int):
        session = self.Session()
        data = []
        try:
            results = session.query(Camera, Stores)\
                .join(Stores, Stores.id==Camera.store_id)\
                .filter(Camera.delete_status==False)

            if store_id:
                results = results.filter(Stores.id==store_id)

            results = results.all()

            for result in results:
                data.append({
                        'camera_id': result.Camera.camera_id,
                        'device_id': result.Camera.device_id,
                        'camera_name': result.Camera.camera_name,
                        'rtsp_link': result.Camera.rtsp_link,
                        'store_id': result.Stores.id,
                        'store_name': result.Stores.name,
                        'location': result.Camera.location,
                        'create_datetime': result.Camera.create_datetime,
                        'camera_ip': result.Camera.camera_ip_address,
                        'username': result.Camera.username,
                        'password': result.Camera.password,
                        'is_offline': result.Camera.is_offline,
                        'offline_from': result.Camera.offline_from,
                        'last_updated_datetime': result.Camera.last_updated_datetime,
                    })

        except Exception as e:
            logger.exception(f'Error in get_cameras - {e}')

        finally:
            session.close()
            return data

    def get_camera_by_id(self, store_id, camera_id):
        session = self.Session()
        camera_data = {}
        try:
            result = session.query(Camera).get(camera_id)
            if result:
                if result.delete_status == False:
                    camera_data = result.__dict__

        except Exception as e:
            logger.exception(f'Get_camera_by_id error - {e}')

        finally:
            session.close()
            return camera_data

    def get_zone_details(self, store_id, camera_id):
        session = self.Session()
        data=[]
        try:
            results = session.query(Zone, ZoneCategory)\
                    .join(ZoneCategory, ZoneCategory.zone_category_id==Zone.zone_category_id)\
                    .filter(Zone.camera_id==camera_id)\
                    .filter(Zone.store_id==store_id)\
                    .filter(Zone.delete_status==False)\
                    .all()

            for result in results:
                data.append(
                        {
                            'zone_id': result.Zone.zone_id,
                            'zone_name': result.Zone.zone_name,
                            'zone_category_id': result.Zone.zone_category_id,
                            'roi': result.Zone.roi,
                            'camera_id': result.Zone.camera_id,
                            'zone_category_name': result.ZoneCategory.zone_name,
                        }
                    )
        except Exception as e:
            logger.exception(f'get_zone_details error - {e}')

        finally:
            session.close()
            return data

    def update_zone_details(self, zone_id, zone_name, x1, y1, x2, y2):
        session = self.Session()
        flag = False
        try:
            result = session.query(Zone).get(zone_id)
            if result:
                result.roi = str([x1, y1, x2, y2])
                result.zone_name = zone_name
                result.is_updated = True
                result.last_updated_datetime = datetime.datetime.now()
                session.commit()
                flag = True
        except Exception as e:
            session.rollback()
            logger.exception(f'update zone details error - {e}')
        finally:
            session.close()
            return flag

    def update_zone_details_old(self, zone_id, x1, y1, x2, y2):
        session = self.Session()
        flag = False
        try:
            result = session.query(Zone).get(zone_id)
            if result:
                result.roi = str([x1, y1, x2, y2])
                session.commit()
                flag = True
        except Exception as e:
            session.rollback()
            logger.exception(f'update zone details error - {e}')
        finally:
            session.close()
            return flag

    def get_zone_category(self):
        session = self.Session()
        data = []
        try:
            results = session.query(ZoneCategory).all()
            for result in results:
                data.append({
                    'zone_category_id': result.zone_category_id,
                    'zone_name': result.zone_name,
                    })

        except Exception as e:
            logger.exception(f'get_zone_category error - {e}')

        finally:
            session.close()
            return data

    def create_zone(self, zone_name, zone_category_id, x1, y1, x2, y2, camera_id, store_id):
        session = self.Session()
        zone_id = None
        try:
            zone = Zone(zone_name=zone_name,
                        zone_category_id=zone_category_id,
                        roi=str([x1, y1, x2, y2]),
                        store_id=store_id,
                        camera_id=camera_id,
                        is_updated=True,
                )
            session.add(zone)                                                  
            session.commit()
            
            zone_id = zone.zone_id

        except Exception as e:
            logger.exception(f'error in create_zone - {e}')
            session.rollback()

        finally:
            session.close()
            return zone_id

    def delete_zone(self, store_id, zone_id):
        session = self.Session()
        flag = False
        msg = ''
        try:
            zone_data = session.query(Zone).get(zone_id)
            if zone_data:
                if store_id != zone_data.store_id:
                    msg = 'Zone is not belongs to the Store'
                else:
                    zone_data.delete_status = True
                    zone_data.is_updated = True
                    zone.last_updated_datetime = datetime.datetime.now()
                    session.commit()
                    flag = True
                    msg = 'Zone is Deleted'

        except Exception as e:
            logger.exception(f'error in delete_zone - {e}')
            session.rollback()
            msg = 'Zone is not Deleted'

        finally:
            session.close()
            return flag, msg

    def get_access_levels_org(self, user_id, organization_id, store_id):
        session = self.Session()
        data = {}
        try:
            access_levels_data = {}
            access_levels = session.query(AccessLevel).all()
            for access_level in access_levels:
                access_levels_data[access_level.access_level_id] = access_level.access_level_name

            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id
            #print('current_user_role_id', current_user_role_id)

            if organization_id:
                access_data = session.query(Access)\
                    .filter(Access.role_id==current_user_role_id)\
                    .filter(Access.store_id==store_id)\
                    .first()
            else:
                access_data = session.query(Access)\
                    .filter(Access.store_id==store_id)\
                    .first()

            #print('access_data', access_data)
            if organization_id:
                access_levels_ids= []
                access_levels_names = []
                for i in access_data.access_level:
                    access_levels_ids.append(i)
                    access_levels_names.append(access_levels_data[i])

            else:
                access_levels_ids = list(access_levels_data.keys())
                access_levels_names = list(access_levels_data.values())

            data[access_data.store_id] = {
                        'access_id':access_data.access_id,
                        'role_id':access_data.role_id,
                        'organization_id':access_data.organization_id,
                        'access_levels_ids':access_levels_ids,
                        'access_levels_names':access_levels_names,
                    }

        except Exception as e:
            logger.exception(f'Error in get_access_levels - {e}')

        finally:
            session.close()
            return data

    def get_access_levels(self, user_id, organization_id, store_id):
        session = self.Session()
        data = {}
        try:
            organization_data = {}
            access_levels_data = {}
            swapped_access_levels_data = {}
            access_levels = session.query(AccessLevel).all()
            for access_level in access_levels:
                access_levels_data[access_level.access_level_name] = access_level.access_level_id
                swapped_access_levels_data[access_level.access_level_id] = access_level.access_level_name
            data['access_levels_data'] = access_levels_data

            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id
            #print('current_user_role_id', current_user_role_id)

            if organization_id:
                access_data = session.query(Access, Organizations)\
                    .join(Organizations, Organizations.id==Access.organization_id)\
                    .filter(Access.role_id==current_user_role_id)\
                    .filter(Access.store_id==store_id)\
                    .first()

                organization_data = {access_data.Organizations.id: access_data.Organizations.name}

            else:
                access_data = session.query(Access, Organizations)\
                    .join(Organizations, Organizations.id==Access.organization_id)\
                    .filter(Access.store_id==store_id)\
                    .first()

                for org_i in session.query(Organizations).all():
                    organization_data[org_i.id] = org_i.name

            #print('access_data', access_data)
            if organization_id:
                access_levels_ids= []
                access_levels_names = []
                for i in access_data.Access.access_level:
                    access_levels_ids.append(i)
                    access_levels_names.append(swapped_access_levels_data[i])

            else:
                access_levels_ids = list(swapped_access_levels_data.keys())
                access_levels_names = list(swapped_access_levels_data.values())

            data[str(access_data.Access.store_id)] = {
                        'access_id':access_data.Access.access_id,
                        'role_id':access_data.Access.role_id,
                        'organization_id':access_data.Access.organization_id,
                        'access_levels_ids':access_levels_ids,
                        'access_levels_names':access_levels_names,
                    }

            data['organization_data'] = organization_data

        except Exception as e:
            logger.exception(f'Error in get_access_levels - {e}')

        finally:
            session.close()
            return data

    def check_user_permission(self, user_id, store_id=0):
        session = self.Session()
        output = {}#{'read':False, 'write':False, 'delete':False}
        organization_id = None
        try:
            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id
            #print('current_user_role_id', current_user_role_id)

            access_data = session.query(Access).filter(Access.role_id==current_user_role_id)
            org_data = access_data.first()
            #print('org_data', org_data.organization_id)
            organization_id = org_data.organization_id

            if org_data.organization_id:

                if store_id:
                    access_data = access_data.filter(Access.store_id==store_id)

                access_data = access_data.all()

                for access_datum in access_data:
                    #organization_id = access_datum.organization_id
                    
                    #0-all, 1-read, 2-write, 3-delete
                    output[access_datum.store_id] = {'read':False, 'write':False, 'delete':False}

                    for permission in access_datum.permission:
                        if permission == 0:
                            output[access_datum.store_id] = {'read':True, 'write':True, 'delete':True}
                        elif permission == 1:
                            output[access_datum.store_id]['read'] = True
                        elif permission == 2:
                            output[access_datum.store_id]['write'] = True
                        elif permission == 3:
                            output[access_datum.store_id]['delete'] = True

            else:#super_admin
                store_data = session.query(Stores).all()
                for store_datum in store_data:
                    output[store_datum.id] = {'read':True, 'write':True, 'delete':True}

        except Exception as e:
            logger.exception(f'error in check_user_permission - {e}')

        finally:
            session.close()
            return organization_id, output

    def add_roles(self, user_id, role_name, organization_id, access_data):
        session = self.Session()
        try:
            role_id = None
            role_flag = False
            permission_access_flag = False

            role_data = session.query(Role).filter(Role.role_name==role_name).first()
            if role_data:
                role_id = role_data.role_id
                output = {'type': 0, 'msg': 'Role Name is Already Registered'}
            else:
                try:
                    role_data = Role(role_name=role_name)
                    session.add(role_data)
                    session.commit()
                    role_id = role_data.role_id
                    role_flag = True

                except Exception as e:
                    session.rollback()
                    logger.exception(f'Error in adding role - {e}')
                    output = {'type':0, 'msg':'Role is not Created'}

                if role_id:
                    try:
                        for store_id, access_datum in access_data.items():
                            new_access = Access(role_id=role_id, organization_id=organization_id, store_id=store_id,
                                access_level=access_datum['access_levels_ids'],
                                permission=access_datum['permission'],
                                )
                            session.add(new_access)

                        session.commit()
                        output = {'type': 1, 'msg': 'Role and Permission Created'}

                    except Exception as e:
                        session.rollback()
                        logger.exception(f'Error in adding roles and access - {e}')
                        output = {'type':0, 'msg':'Role and Permission not Created'}

        except Exception as e:
            logger.exception(f'error in add_roles - {e}')
            output = {'type':0, 'msg':'Role Permission is not Created'}

        finally:
            session.close()
            return output

    def update_roles(self, user_id, role_id, role_name, organization_id, access_data):
        session = self.Session()
        try:
            role_data = session.query(Role).get(role_id)
            if not role_data:
                output = {'type': 0, 'msg': 'Role is not found'}
            else:
                role_data.role_name = role_name

                access_results = session.query(Access).filter(Access.role_id==role_id).all()
                for access_result in access_results:
                    session.delete(access_result)

                session.commit()

                try:
                    for store_id, access_datum in access_data.items():
                        new_access = Access(role_id=role_id, organization_id=organization_id, store_id=store_id,
                            access_level=access_datum['access_levels_ids'],
                            permission=access_datum['permission'],
                            )
                        session.add(new_access)

                    session.commit()
                    output = {'type': 1, 'msg': 'Role and Permission Updated'}

                except Exception as e:
                    session.rollback()
                    logger.exception(f'Error in update roles - {e}')
                    output = {'type':0, 'msg':'Role and Permission not Updated'}

        except Exception as e:
            logger.exception(f'Error in update_roles - {e}')
            output = {'type': 0, 'msg':'Roles not Updated'}

        finally:
            session.close()
            return output

    def delete_roles(self, role_id):
        session = self.Session()
        try:
            user_data = session.query(UserRoleMapping).filter(UserRoleMapping.role_id==role_id).all()
            if user_data:
                output = {'type': 0, 'msg':'Users accounts are created under this Role'}
            else:
                access_data = session.query(Access).filter(Access.role_id==role_id).delete()
                session.commit()

                role_data = session.query(Role).get(role_id)
                if role_data:
                    session.delete(role_data)
                    session.commit()
                    output = {'type': 1, 'msg':'Role is deleted'}
                else:
                    output = {'type': 0, 'msg':'Role is not found'}

        except Exception as e:
            logger.exception(f'Error in delete_roles - {e}')
            output = {'type': 0, 'msg':'Role is not deleted'}

        finally:
            session.close()
            return output

    def get_roles_list(self, user_id, organization_id, store_ids):
        session = self.Session()
        output = {}
        try:
            #current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            #current_user_role_id = current_user_role_data.role_id

            if organization_id:
                access_data = session.query(Access, Role, Stores, Organizations)\
                                                    .join(Role, Role.role_id==Access.role_id)\
                                                    .join(Stores, Stores.id==Access.store_id)\
                                                    .join(Organizations, Organizations.id==Access.organization_id)\
                                                    .filter(Access.organization_id==organization_id)\
                                                    .all()
                                                    #.filter(Access.store_id.in_(store_ids))\
            else:
                access_data = session.query(Access, Role, Stores, Organizations)\
                                                    .join(Role, Role.role_id==Access.role_id)\
                                                    .join(Stores, Stores.id==Access.store_id)\
                                                    .join(Organizations, Organizations.id==Access.organization_id)\
                                                    .filter(Access.organization_id!=None)\
                                                    .all()

            #print(access_data)
            for access_datum in access_data:
                role_id = access_datum.Access.role_id
                role_name = access_datum.Role.role_name
                if role_name not in output:
                    output[role_name] = {'organization_id':access_datum.Access.organization_id, 'store_data':{},
                            'role_id': role_id, 'organization_name':access_datum.Organizations.name
                    }

                store_id = access_datum.Access.store_id
                store_name = access_datum.Stores.name
                if store_name not in output[role_name]['store_data']:
                    output[role_name]['store_data'][store_name] = {'store_id':store_id}

                #output[role_name]['role_id'] = role_id
                output[role_name]['store_data'][store_name]['access_level_ids'] = access_datum.Access.access_level
                output[role_name]['store_data'][store_name]['permission'] = {'read':False, 'write':False, 'delete':False}

                for permission in access_datum.Access.permission:
                    if permission == 0:
                        output[role_name]['store_data'][store_name]['permission'] = {'read':True, 'write':True, 'delete':True}
                    elif permission == 1:
                        output[role_name]['store_data'][store_name]['permission']['read'] = True
                    elif permission == 2:
                        output[role_name]['store_data'][store_name]['permission']['write'] = True
                    elif permission == 3:
                        output[role_name]['store_data'][store_name]['permission']['delete'] = True


        except Exception as e:
            logger.exception(f'Error in get_roles_list - {e}')

        finally:
            session.close()
            return output

    def get_roles_list_1(self, user_id, organization_id, store_ids):
        session = self.Session()
        output = {}
        try:
            #current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            #current_user_role_id = current_user_role_data.role_id

            if organization_id:
                access_data = session.query(Access, Role, Stores)\
                                                    .join(Role, Role.role_id==Access.role_id)\
                                                    .join(Stores, Stores.id==Access.store_id)\
                                                    .filter(Access.organization_id==organization_id)\
                                                    .all()
                                                    #.filter(Access.store_id.in_(store_ids))\
            else:
                access_data = session.query(Access, Role, Stores)\
                                                    .join(Role, Role.role_id==Access.role_id)\
                                                    .join(Stores, Stores.id==Access.store_id)\
                                                    .filter(Access.organization_id!=None)\
                                                    .all()

            #print(access_data)
            for access_datum in access_data:
                role_id = access_datum.Access.role_id
                role_name = access_datum.Role.role_name
                if role_name not in output:
                    output[role_name] = {'organization_id':access_datum.Access.organization_id, 'store_data':{},
                        'role_id': role_id,
                    }

                store_id = access_datum.Access.store_id
                store_name = access_datum.Stores.name
                if store_name not in output[role_name]['store_data']:
                    output[role_name]['store_data'][store_name] = {'store_id':store_id}

                #output[role_name]['role_id'] = role_id
                output[role_name]['store_data'][store_name]['access_level_ids'] = access_datum.Access.access_level
                output[role_name]['store_data'][store_name]['permission'] = {'read':False, 'write':False, 'delete':False}

                for permission in access_datum.Access.permission:
                    if permission == 0:
                        output[role_name]['store_data'][store_name]['permission'] = {'read':True, 'write':True, 'delete':True}
                    elif permission == 1:
                        output[role_name]['store_data'][store_name]['permission']['read'] = True
                    elif permission == 2:
                        output[role_name]['store_data'][store_name]['permission']['write'] = True
                    elif permission == 3:
                        output[role_name]['store_data'][store_name]['permission']['delete'] = True


        except Exception as e:
            logger.exception(f'Error in get_roles_list - {e}')

        finally:
            session.close()
            return output

    def get_roles_list_prev(self, user_id, organization_id, store_ids):
        session = self.Session()
        output = {}
        try:
            #current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            #current_user_role_id = current_user_role_data.role_id

            if organization_id:
                access_data = session.query(Access, Role, Stores)\
                                                    .join(Role, Role.role_id==Access.role_id)\
                                                    .join(Stores, Stores.id==Access.store_id)\
                                                    .filter(Access.organization_id==organization_id)\
                                                    .all()
                                                    #.filter(Access.store_id.in_(store_ids))\
            else:
                access_data = session.query(Access, Role, Stores)\
                                                    .join(Role, Role.role_id==Access.role_id)\
                                                    .join(Stores, Stores.id==Access.store_id)\
                                                    .filter(Access.organization_id!=None)\
                                                    .all()

            #print(access_data)
            for access_datum in access_data:
                role_id = access_datum.Access.role_id
                role_name = access_datum.Role.role_name
                if role_name not in output:
                    output[role_name] = {'organization_id':access_datum.Access.organization_id}

                store_id = access_datum.Access.store_id
                store_name = access_datum.Stores.name
                if store_name not in output[role_name]:
                    output[role_name][store_name] = {'store_id':store_id}

                output[role_name]['role_id'] = role_id
                output[role_name][store_name]['access_level_ids'] = access_datum.Access.access_level
                output[role_name][store_name]['permission'] = {'read':False, 'write':False, 'delete':False}

                for permission in access_datum.Access.permission:
                    if permission == 0:
                        output[role_name][store_name]['permission'] = {'read':True, 'write':True, 'delete':True}
                    elif permission == 1:
                        output[role_name][store_name]['permission']['read'] = True
                    elif permission == 2:
                        output[role_name][store_name]['permission']['write'] = True
                    elif permission == 3:
                        output[role_name][store_name]['permission']['delete'] = True


        except Exception as e:
            logger.exception(f'Error in get_roles_list - {e}')

        finally:
            session.close()
            return output

    def get_organization_id_by_role_id(self, role_id):
        session = self.Session()
        organization_id = None
        try:
            organization_id = session.query(Access.organization_id).filter(Access.role_id==role_id).first()[0]
        except Exception as e:
            logger.exception(f'Error in get_organization_id_by_role_id - {e}')
        finally:
            session.close()
            return organization_id

    def check_stores_and_org(self, organization_id, store_ids, role_id=None):
        session = self.Session()
        flag = True
        new_store_ids = []
        try:
            if role_id == None:
                #print('??', organization_id, store_ids)
                for store_id in store_ids:
                    if session.query(Access).filter(Access.store_id==store_id).first():
                        if not session.query(Access).filter(Access.organization_id==organization_id).filter(Access.store_id==store_id).first():
                            #print('false for ', store_id)
                            flag = False
                            break
                    else:
                        new_store_ids.append(store_id)

            else:
                for store_id in store_ids:
                    if session.query(Access).filter(Access.store_id==store_id).filter(Access.role_id==role_id).first():
                        if not session.query(Access).filter(Access.organization_id==organization_id).filter(Access.store_id==store_id).filter(Access.role_id==role_id).first():
                            #print('false for ', store_id)
                            flag = False
                            break
                    else:
                        new_store_ids.append(store_id)


        except Exception as e:
            logger.exception(f'Error in check_stores_and_org - {e}')
        finally:
            session.close()
            #print('check_stores_and_org', flag)
            return flag, new_store_ids

    def get_organization_by_id(self, user_id):
        session = self.Session()
        data = []
        try:
            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id

            access_data = session.query(Access).filter(Access.role_id==current_user_role_id).first()

            if access_data.organization_id:
                org_data = session.query(Organizations).get(access_data.organization_id)
                data.append({'label':org_data.name, 'value':org_data.id})

            else:
                org_data = session.query(Organizations).all()
                for org_datum in org_data:
                    data.append({'label':org_datum.name, 'value':org_datum.id})

        except Exception as e:
            logger.exception(f'Error in get_organization_by_id - {e}')

        finally:
            session.close()
            return data

    def get_users(self, user_id, user_organization_id):
        session = self.Session()
        data = []
        try:
            if user_organization_id:
                role_data = session.query(Access.role_id).filter(Access.organization_id==user_organization_id).all()
            else:
                role_data = session.query(Access.role_id).filter(Access.organization_id!=None).all()

            role_ids = [x[0] for x in role_data]
            #print('get_users, role_ids', role_ids)

            user_data = session.query(User, Role, UserRoleMapping)\
                .join(UserRoleMapping, UserRoleMapping.user_id==User.user_id)\
                .join(Role, Role.role_id==UserRoleMapping.role_id)\
                .filter(UserRoleMapping.role_id.in_(role_ids))\
                .all()

            for user_datum in user_data:
                data.append({
                        'user_id': user_datum.User.user_id,
                        'username': user_datum.User.username,
                        'name': user_datum.User.name,
                        'designation': user_datum.User.designation,
                        'session_time': user_datum.User.session_time,
                        'role_id': user_datum.Role.role_id,
                        'role_name': user_datum.Role.role_name,
                    })

        except Exception as e:
            logger.exception(f'Error in get_users - {e}')

        finally:
            session.close()
            return data

    def check_user_access_level(self, user_id, user_organization_id, query_access_level):
        session = self.Session()
        flag = False
        try:
            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id

            access_data = session.query(Access.access_level).filter(Access.organization_id==user_organization_id)\
                .filter(Access.role_id==current_user_role_id).first()

            access_level = access_data[0]

            access_level_data = session.query(AccessLevel).filter(AccessLevel.access_level_id.in_(access_level))\
                .filter(AccessLevel.access_level_name==query_access_level)\
                .all()

            if access_level_data:
                flag = True

        except Exception as e:
            logger.exception(f'Error in get_users - {e}')

        finally:
            session.close()
            return flag
        
    def get_walkpath(self, start_time, end_time, scale=56.47021300733757):
        session = self.Session()
        flag = True
        response_data = {}
        start_time = datetime.datetime.strptime(start_time,"%Y-%m-%d %H:%M:%S")
        end_time = datetime.datetime.strptime(end_time,"%Y-%m-%d %H:%M:%S")
        try:
            results = session.query(MTMC).filter(
                and_(
                    MTMC.start_time >= start_time,
                    MTMC.end_time <= end_time
                )
            ).all()

            # Prepare the response
            for record in results:
                global_id = record.global_id
                # Convert flat coordinates list back to (x, y) tuples
                points = [(record.cordinates[i]*scale, record.cordinates[i + 1]*scale) for i in range(0, len(record.cordinates), 2)]
                response_data[global_id] = points

        except Exception as e:
            logger.exception(f'Error in get walkpath - {e}')
            flag = False

        finally:
            session.close()
            return flag, response_data

    def fetch_and_normalize_grid_points(self, start_time, end_time, w=1591.0, h=896.0, scale=56.47021300733757):
        """
        Fetches points from the database, converts them to image coordinates,
        classifies them into a 5x5 grid, normalizes the counts, and returns the data
        as grid center coordinates with normalized counts.

        :param session: SQLAlchemy session
        :param start_time: Start time (datetime object)
        :param end_time: End time (datetime object)
        :param w: Width of the image
        :param h: Height of the image
        :return: Dictionary with grid center coordinates as keys and normalized counts as values
        """
        session = self.Session()
        start_time = datetime.datetime.strptime(start_time,"%Y-%m-%d %H:%M:%S")
        end_time = datetime.datetime.strptime(end_time,"%Y-%m-%d %H:%M:%S")
        flag = True
        try:
            # Grid dimensions
            grid_size = 5
            cell_width = w / grid_size
            cell_height = h / grid_size

            # Initialize a dictionary to store point counts with grid center coordinates
            grid_counts = {}
            for row in range(grid_size):
                for col in range(grid_size):
                    center_x = (col + 0.5) * cell_width
                    center_y = (row + 0.5) * cell_height
                    grid_counts[(center_x, center_y)] = 0

            # Fetch points from the database
            records = session.query(MTMC).filter(
                MTMC.start_time >= start_time,
                MTMC.end_time <= end_time
            ).all()

            # Process each record
            for record in records:
                coordinates = record.cordinates  # Flattened list of (x, y) pairs
                points = [(coordinates[i], coordinates[i + 1]) for i in range(0, len(coordinates), 2)]

                # Convert world coordinates to image coordinates and classify points
                for x_world, y_world in points:
                    x_image = max(0, min(x_world * scale, w))  # Clamp x to [0, w]
                    y_image = max(0, min(y_world * scale, h))  # Clamp y to [0, h]

                    grid_x = int(x_image // cell_width)
                    grid_y = int(y_image // cell_height)

                    # Calculate the grid center
                    center_x = (grid_x + 0.5) * cell_width
                    center_y = (grid_y + 0.5) * cell_height
                    grid_counts[(center_x, center_y)] += 1

            # Normalize counts to the range [0, 10]
            max_count = max(grid_counts.values())
            if max_count > 0:
                normalized_grid_counts = {key: (count / max_count) * 10 for key, count in grid_counts.items()}
            else:
                normalized_grid_counts = grid_counts  # If no points, keep counts as zeros

            output = []
            import random
            for key, value in normalized_grid_counts.items():
                center_x, center_y = key
                output.append({
                    "x": center_x,
                    "y": center_y,
                    "value": value # random.randint(7, 9)#value
                })

            #test
            test = [] ##
            for i in range(len(output)):
                cx, cy, cval = output[i]['x'], output[i]['y'], output[i]['value']
                for j in range(100):
                    if random.randint(0,1):
                        test.append({'x':cx-j+random.randint(50, 100), 'y':cy-j-random.randint(50, 100), 'value':cval})

                    test.append({'x':cx+j, 'y':cy+j, 'value':cval})

            output.extend(test) ##

            session.close()           
            return flag, output

        except Exception as e:
            logger.exception(f"failed to generate heat map,{e}")
            flag = False
            return flag, {}

    def convert_to_12hr_format(self, hour_24):
        # Ensure hour is within the valid 24-hour range (0-23)
        if not (0 <= hour_24 <= 23):
            return "Invalid hour"

        # Determine the 12-hour format and AM/PM
        if hour_24 == 0:
            hour_12 = 12
            period = "AM"
        elif hour_24 == 12:
            hour_12 = 12
            period = "PM"
        elif hour_24 > 12:
            hour_12 = hour_24 - 12
            period = "PM"
        else:
            hour_12 = hour_24
            period = "AM"

        # Return the time in 12-hour format as a string
        return f"{hour_12} {period}"

    def get_entry_occupancy_count(self, store_id, from_date, to_date, zone_id):
        try:
            session = self.Session()
            data = {
                "total_visit": {"count": None, "growth_percentage": None},
                "exit_count": None,
                "total_visit_peak_hour": {"time_range": None, "visitor_count": None},
                "employee_count": None,
                "type": 0,
                'msg': ''
            }

            from_previous_day = from_date - datetime.timedelta(days=1)
            to_previous_day = to_date - datetime.timedelta(days=1)

            result = session.query(FootfallZoneLogs) \
                .join(Zone, Zone.zone_id == FootfallZoneLogs.zone_id) \
                .filter(Zone.store_id == store_id,FootfallZoneLogs.user_id.is_(None))  # Exclude employee logs

            if zone_id:
                result = result.filter(FootfallZoneLogs.zone_id == zone_id)

            current_day_result = result \
                .filter(FootfallZoneLogs.timestamp >= from_date) \
                .filter(FootfallZoneLogs.timestamp <= to_date)

            current_day_entry_result = current_day_result.filter(FootfallZoneLogs.direction == 0).count()
            current_day_exit_result = current_day_result.filter(FootfallZoneLogs.direction == 1).count()

            previous_day_result = result \
                .filter(FootfallZoneLogs.timestamp >= from_previous_day) \
                .filter(FootfallZoneLogs.timestamp <= to_previous_day)

            previous_day_entry_result = previous_day_result.filter(FootfallZoneLogs.direction == 0).count()
            previous_day_exit_result = previous_day_result.filter(FootfallZoneLogs.direction == 1).count()

            data['total_visit']['count'] = current_day_entry_result
            if previous_day_entry_result:
                growth_percentage = ((current_day_entry_result - previous_day_entry_result) / previous_day_entry_result) * 100
            elif data['total_visit']['count']:
                growth_percentage = 100
            else:
                growth_percentage = 0
            data['total_visit']['growth_percentage'] = str(round(growth_percentage, 2))
            data['exit_count'] = current_day_exit_result

            employee_query = session.query(func.count(FootfallZoneLogs.log_id)) \
                .join(Zone, Zone.zone_id == FootfallZoneLogs.zone_id) \
                .filter(Zone.store_id == store_id) \
                .filter(FootfallZoneLogs.timestamp >= from_date) \
                .filter(FootfallZoneLogs.timestamp <= to_date) \
                .filter(FootfallZoneLogs.user_id.isnot(None))

            if zone_id:
                employee_query = employee_query.filter(FootfallZoneLogs.zone_id == zone_id)

            data['employee_count'] = employee_query.scalar()

            hour_result = session.query(
                func.extract('hour', FootfallZoneLogs.timestamp).label('h'),
                func.count(FootfallZoneLogs.log_id).label('count')) \
                .join(Zone, Zone.zone_id == FootfallZoneLogs.zone_id) \
                .filter(Zone.store_id == store_id) \
                .filter(FootfallZoneLogs.timestamp >= from_date) \
                .filter(FootfallZoneLogs.timestamp <= to_date) \
                .filter(FootfallZoneLogs.direction == 0) \
                .filter(FootfallZoneLogs.user_id.is_(None))  # Exclude employee logs

            if zone_id:
                hour_result = hour_result.filter(FootfallZoneLogs.zone_id == zone_id)

            hour_result = hour_result \
                .group_by(func.extract('hour', FootfallZoneLogs.timestamp)) \
                .order_by(func.count(FootfallZoneLogs.log_id).desc()) \
                .limit(1) \
                .first()

            if hour_result:
                data['total_visit_peak_hour']['time_range'] = self.convert_to_12hr_format(hour_result[0]) + " TO " + self.convert_to_12hr_format(hour_result[0] + 1)
                data['total_visit_peak_hour']['visitor_count'] = hour_result[1]

            data['type'] = 1

        except Exception as e:
            data['msg'] = 'Failed to get data'
            logger.exception(f'Error in get_entry_occupancy_count - {e}')

        finally:
            session.close()
            return data

    def check_user_access_level(self, user_id, user_organization_id, query_access_level):
        session = self.Session()
        flag = False
        try:
            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id

            access_data = session.query(Access.access_level).filter(Access.organization_id==user_organization_id)\
                .filter(Access.role_id==current_user_role_id).first()

            access_level = access_data[0]

            access_level_data = session.query(AccessLevel).filter(AccessLevel.access_level_id.in_(access_level))\
                .filter(AccessLevel.access_level_name==query_access_level)\
                .all()

            if access_level_data:
                flag = True

        except Exception as e:
            logger.exception(f'Error in get_users - {e}')

        finally:
            session.close()
            return flag

    def footfall_weekly_analysis(self, store_id, input_date, zone_id):
        try:
            session = self.Session()
            data = {'data':{'day':[], 'count':[]}, 'max_count_date':None, 'type':0, 'msg':''}
            max_count = 0
            
            result = session.query(FootfallZoneLogs)\
                    .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id)\
                    .filter(Zone.store_id == store_id)\
                    .filter(FootfallZoneLogs.direction==0) \
                    .filter(FootfallZoneLogs.user_id.is_(None))  # Exclude employee logs
            
            if zone_id:
                result = result.filter(FootfallZoneLogs.zone_id==zone_id)

            for i in range(7):
                date_ = input_date - datetime.timedelta(days=6-i)
                #print(i, 'date', date_, date_.weekday(), date_.strftime('%a'))
                day_result = result\
                        .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date_)\
                        .count()
                data['data']['day'].append(date_.strftime('%a'))
                data['data']['count'].append(day_result)
                if day_result > max_count:
                        max_count = day_result
                        data['max_count_date'] = date_.strftime('%a')
                #else:
                #    data['data'][date_.strftime('%Y-%m-%d')] = 0                    
            
            data['type'] = 1

        except Exception as e:
            data['msg'] = 'Failed to get data'
            logger.exception(f"error in footfall_weekly_analysis:{e}")

        finally:
            session.close()
            return data

    def footfall_monthly_analysis(self, store_id, input_date, zone_id):
        try:
            session = self.Session()
            data = {'data':{}, 'type':0, 'msg':''}
            result = session.query(FootfallZoneLogs)\
                    .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id)\
                    .filter(Zone.store_id == store_id)\
                    .filter(FootfallZoneLogs.direction==0) \
                    .filter(FootfallZoneLogs.user_id.is_(None))  # Exclude employee logs
            
            if zone_id:
                result = result.filter(FootfallZoneLogs.zone_id==zone_id)

            for i in range(30):
                date_ = input_date - datetime.timedelta(days=i)

                day_result = result\
                        .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date_)\
                        .count()
                data['data'][date_.strftime('%Y-%m-%d')] = day_result
            
            data['type'] = 1

        except Exception as e:
            data['msg'] = 'Failed to get data'
            logger.exception(f"error in footfall_monthly_analysis:{e}")

        finally:
            session.close()
            return data

    def footfall_zone_wise_analysis(self, store_id, from_date, to_date):
        try:
            session = self.Session()
            data = {}

            results = session.query(Zone.zone_name, func.count(FootfallZoneLogs.log_id).label('footfall_count'))\
                .join(FootfallZoneLogs, FootfallZoneLogs.zone_id == Zone.zone_id)\
                .filter(FootfallZoneLogs.direction==0)\
                .filter(FootfallZoneLogs.timestamp>=from_date)\
                .filter(FootfallZoneLogs.timestamp<=to_date)\
                .filter(FootfallZoneLogs.user_id.is_(None))\
                .group_by(Zone.zone_name)\
                .all()

            for result in results:
                data[result[0]] = result[1]

        except Exception as e:
            logger.exception(f"error in footfall_zone_wise_analysis:{e}")

        finally:
            session.close()
            return data


    def footfall_zone_wise_analysis1(self, store_id, from_date, to_date, zone_id):
        try:
            session = self.Session()
            data = {'data':{}, 'type':0, 'msg':''}
            
            results = session.query(Zone.zone_name, FootfallZoneLogs.direction, func.count(FootfallZoneLogs.log_id).label('footfall_count'))\
                .join(FootfallZoneLogs, FootfallZoneLogs.zone_id == Zone.zone_id)\
                .filter(Zone.store_id==store_id, FootfallZoneLogs.user_id.is_(None))\
            
            if zone_id:
                results = results.filter(FootfallZoneLogs.zone_id==zone_id)
            
            results = results\
                .group_by(Zone.zone_name)\
                .filter(FootfallZoneLogs.timestamp>=from_date)\
                .filter(FootfallZoneLogs.timestamp<=to_date)\
                .group_by(FootfallZoneLogs.direction)\
                .all()

            for result in results:
                if result[0] not in data['data']:
                    data['data'][result[0]] = {'entry_count':0, 'exit_count':0}
                if result[1] == 0:
                    data['data'][result[0]]['entry_count'] = result[2]
                if result[1] == 1:
                    data['data'][result[0]]['exit_count'] = result[2]                    

            data['type'] = 1

        except Exception as e:
            data['msg'] = 'Failed to get data' 
            logger.exception(f"error in footfall_zone_wise_analysis:{e}")

        finally:
            session.close()
            return data

    def dwell_zone_details(self,store_id,dwell_zone_category_id=None):
        session = self.Session()
        data = []
        flag = True
        try:
            zone_category_id = session.query(ZoneCategory.zone_category_id) \
                            .filter(func.lower((ZoneCategory.zone_name)) == "dwell_zone").all()
            
            result = session.query(Zone.zone_name,Zone.zone_id) \
                            .filter(Zone.zone_category_id == zone_category_id[0][0],Zone.store_id == store_id)
            if dwell_zone_category_id:
                result = result.filter(Zone.dwell_zone_category_id==dwell_zone_category_id)

            result = result.all()

            for label,value in result:
                data.append({"zone_name":label,"zone_id":value})

        except Exception as e:
            logger.exception(f"Failed to get dwell zone details {e}")
            session.rollback()
            flag = False

        finally:
            session.close()
            return flag, data

    def dwell_zone_cards(self, store_id, from_date, to_date, zone_details, zone_id):
        try:
            session = self.Session()
            zone_ids = []
            for zone in zone_details:
                if zone_id and zone["zone_id"] == zone_id:
                    zone_ids.append(zone["zone_id"])
                elif not zone_id:
                    zone_ids.append(zone["zone_id"])

            average_dwell_time_data_zone = {}
            average_dwell_time_data = ''
            total_dwell_time = 0
            total_visitors = 0
            peak_hour_data = {'peak_hour':'', 'total_visitors_at_peak_hour':0}

            result = session.query(
                    Zone.zone_name,
                    func.date(DwellZoneLogs.timestamp).label('date'),
                    func.avg(DwellZoneLogs.duration).label('average_dwell_time')
                ) \
                .outerjoin(Zone, Zone.zone_id == DwellZoneLogs.zone_id) \
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .group_by(Zone.zone_name, func.date(DwellZoneLogs.timestamp)) \
                .all()

            for zone_name, date, avg_dwell_time in result:
                if zone_name not in average_dwell_time_data_zone:
                    average_dwell_time_data_zone[zone_name] = {}
                average_dwell_time_data_zone[zone_name][str(date)] = round(avg_dwell_time/60, 2)#in minutes
            
            average_dwell_time_data_zone['unit'] = 'mins'

            average_dwell_time_data = session.query(
                    func.avg(DwellZoneLogs.duration).label('average_dwell_time')
                ) \
                .outerjoin(Zone, Zone.zone_id == DwellZoneLogs.zone_id) \
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .scalar()

            if average_dwell_time_data:
                hours_ = int(average_dwell_time_data // 3600)
                minutes_ = int((average_dwell_time_data % 3600) // 60)
                remaining_seconds_ = int(average_dwell_time_data % 60)
            
                if hours_:
                    average_dwell_time_data = str(hours_)+'hr ' + str(minutes_)+'mins'
                else:
                    average_dwell_time_data = str(minutes_)+'mins'
            else:
                average_dwell_time_data = ''

            total_dwell_time_results = session.query(Zone, DwellZoneLogs)\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .filter(Zone.store_id==store_id)\
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .all()

            total_dwell_time_sec = 0
            for total_dwell_time_result in total_dwell_time_results:
                total_dwell_time_sec += total_dwell_time_result.DwellZoneLogs.duration

            total_dwell_time_sec_org = total_dwell_time_sec
            hours = int(total_dwell_time_sec // 3600)
            minutes = int((total_dwell_time_sec % 3600) // 60)
            remaining_seconds = int(total_dwell_time_sec % 60)
            
            if hours:
                total_dwell_time = str(hours)+'hr '+str(minutes)+'mins'
            else:
                total_dwell_time = str(minutes)+'mins'

            #to do - need to check for the person type as the cashier/other employee is not consider as visitor
            total_visitors = len(total_dwell_time_results)

            #to do - need to check for the person type as the cashier/other employee is not consider as visitor
            hr_result = session.query(func.extract('hour', DwellZoneLogs.timestamp).label('h'),
                                    func.count(DwellZoneLogs.log_id).label('count')
                                    )\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .group_by(func.extract('hour', DwellZoneLogs.timestamp)) \
                .order_by(func.count(DwellZoneLogs.log_id).desc()) \
                .limit(1) \
                .first()

            if hr_result:
                peak_hour_data['peak_hour'] = self.convert_to_12hr_format(hr_result[0]) + ' TO ' + self.convert_to_12hr_format(hr_result[0]+1)
                peak_hour_data['total_visitors_at_peak_hour'] = hr_result[1]

            previous_day_from_date = from_date-datetime.timedelta(days=1)
            previous_day_to_date = to_date-datetime.timedelta(days=1)

            previous_day_total_dwell_time_data = session.query(func.sum(DwellZoneLogs.duration))\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(previous_day_from_date, previous_day_to_date)) \
                .scalar()

            if previous_day_total_dwell_time_data:
                growth_percentage = ((total_dwell_time_sec_org-previous_day_total_dwell_time_data)/previous_day_total_dwell_time_data)*100
            elif total_visitors:
                growth_percentage = 100
            else:
                growth_percentage = 0
            
            growth_percentage = str(round(growth_percentage, 2))

        except Exception as e:
            logger.exception(f"error to dwell_zone_cards {e}")

        finally:
            session.close()
            return average_dwell_time_data, total_dwell_time, total_visitors, peak_hour_data, average_dwell_time_data_zone, growth_percentage

    def dwell_zone_cards1(self, store_id, from_date, to_date, zone_details):
        try:
            session = self.Session()
            zone_ids = [zone["zone_id"] for zone in zone_details]

            average_dwell_time_data_zone = {}
            average_dwell_time_data = 0
            total_dwell_time = ''
            total_visitors = 0
            peak_hour_data = {'peak_hour':'', 'total_visitors_at_peak_hour':0}

            result = session.query(
                    Zone.zone_name,
                    func.date(DwellZoneLogs.timestamp).label('date'),
                    func.avg(DwellZoneLogs.duration).label('average_dwell_time')
                ) \
                .outerjoin(Zone, Zone.zone_id == DwellZoneLogs.zone_id) \
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .group_by(Zone.zone_name, func.date(DwellZoneLogs.timestamp)) \
                .all()

            for zone_name, date, avg_dwell_time in result:
                if zone_name not in average_dwell_time_data_zone:
                    average_dwell_time_data_zone[zone_name] = {}
                average_dwell_time_data_zone[zone_name][str(date)] = round(avg_dwell_time)
                average_dwell_time_data += avg_dwell_time

            average_dwell_time_data = average_dwell_time_data/len(result)

            total_dwell_time_results = session.query(Zone, DwellZoneLogs)\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .all()
            
            total_dwell_time_sec = 0
            for total_dwell_time_result in total_dwell_time_results:
                total_dwell_time_sec += total_dwell_time_result.DwellZoneLogs.duration
            
            hours = int(total_dwell_time_sec // 3600)
            minutes = int((total_dwell_time_sec % 3600) // 60)
            remaining_seconds = int(total_dwell_time_sec % 60)
            
            total_dwell_time = str(hours)+'hr '+str(minutes)+'mins'
            
            #to do - need to check for the person type as the cashier/other employee is not consider as visitor
            total_visitors = len(total_dwell_time_results)

            #to do - need to check for the person type as the cashier/other employee is not consider as visitor
            hr_result = session.query(func.extract('hour', DwellZoneLogs.timestamp).label('h'),
                                    func.count(DwellZoneLogs.log_id).label('count')
                                    )\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(from_date, to_date)) \
                .group_by(func.extract('hour', DwellZoneLogs.timestamp)) \
                .order_by(func.count(DwellZoneLogs.log_id).desc()) \
                .limit(1) \
                .first()

            peak_hour_data['peak_hour'] = str(hr_result[0]-1) + ' TO ' + str(hr_result[0])
            peak_hour_data['total_visitors_at_peak_hour'] = hr_result[1]
            
            previous_day_from_date = from_date-datetime.timedelta(days=1)
            previous_day_to_date = to_date-datetime.timedelta(days=1)

            previous_day_dwell_time_results = session.query(func.avg(DwellZoneLogs.duration))\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .filter(DwellZoneLogs.zone_id.in_(zone_ids),
                        DwellZoneLogs.timestamp.between(previous_day_from_date, previous_day_to_date)) \
                .salar()


        except Exception as e:
            logger.exception(f"error to dwell_zone_cards {e}")

        finally:
            session.close()
            return average_dwell_time_data, total_dwell_time, total_visitors, peak_hour_data, average_dwell_time_data_zone

    def dwell_zone_tables(self, store_id, from_date, to_date, zone_details, zone_id):
        try:
            session = self.Session()
            data = {}

            zone_ids = []
            for zone in zone_details:
                if zone_id and zone["zone_id"] == zone_id:
                    zone_ids.append(zone["zone_id"])
                elif not zone_id:
                    zone_ids.append(zone["zone_id"])

            results = session.query(
                        Zone.zone_name,
                        func.count(DwellZoneLogs.log_id).label('total_customers'),
                        DwellZoneLogs.duration,
                    ) \
                    .outerjoin(Zone, Zone.zone_id == DwellZoneLogs.zone_id) \
                    .filter(DwellZoneLogs.zone_id.in_(zone_ids),DwellZoneLogs.timestamp.between(from_date,to_date)) \
                    .group_by(Zone.zone_name) \
                    .group_by(DwellZoneLogs.duration)\
                    .all()

            for result in results:
                if result[0] not in data:
                    data[result[0]] = {'total_dwell_time':0, 'average_dwell_time':0, 'total_count':0,}

                data[result[0]]['total_dwell_time'] += result[2]*result[1]
                data[result[0]]['total_count'] += result[1]

            for key, val in data.items():
                val['average_dwell_time'] = val['total_dwell_time']/val['total_count']
 
                hours = int(val['total_dwell_time'] // 3600)
                minutes = int((val['total_dwell_time'] % 3600) // 60)
                remaining_seconds = int(val['total_dwell_time'] % 60)
                if hours:
                    val['total_dwell_time'] = str(hours)+'hr '+str(minutes)+'mins'
                else:
                    val['total_dwell_time'] = str(minutes)+'mins'

                hours = int(val['average_dwell_time'] // 3600)
                minutes = int((val['average_dwell_time'] % 3600) // 60)
                remaining_seconds = int(val['average_dwell_time'] % 60)
                if hours:
                    val['average_dwell_time'] = str(hours)+'hr '+str(minutes)+'mins'
                else:
                    val['average_dwell_time'] = str(minutes)+'mins'

        except Exception as e:
            logger.exception(f"error dwell_zone_tables {e}")

        finally:
            session.close()
            return data

    def average_dwellzone_chart(self, store_id, from_date, to_date, zone_details, zone_id):
        session = self.Session()
        data = {'data':{}, 'type':0, 'msg':''}
        try:
            zone_ids = []
            for zone in zone_details:
                if zone_id and zone["zone_id"] == zone_id:
                    zone_ids.append(zone["zone_id"])
                elif not zone_id:
                    zone_ids.append(zone["zone_id"])

            results = session.query(
                        Zone.zone_name,
                        func.count(DwellZoneLogs.log_id).label('total_customers'),
                        func.avg(DwellZoneLogs.duration),
                        func.sum(DwellZoneLogs.duration)
                    ) \
                    .outerjoin(Zone, Zone.zone_id == DwellZoneLogs.zone_id) \
                    .filter(DwellZoneLogs.zone_id.in_(zone_ids),DwellZoneLogs.timestamp.between(from_date,to_date)) \
                    .group_by(Zone.zone_name) \
                    .all()


            for result in results:
                if result[0] not in data:
                    hours = int(result[2] // 3600)
                    minutes = int((result[2] % 3600) // 60)
                    remaining_seconds = int(result[2] % 60)
                    if hours:
                        average_dwell_time_str = str(hours)+'hr '+str(minutes)+'mins'
                    else:
                        average_dwell_time_str = str(minutes)+'mins'

                    hours = int(result[3] // 3600)
                    minutes = int((result[3] % 3600) // 60)
                    remaining_seconds = int(result[3] % 60)
                    if hours:
                        total_dwell_time_str = str(hours)+'hr '+str(minutes)+'mins'
                    else:
                        total_dwell_time_str = str(minutes)+'mins'

                    total_dwell_time_in_mins = round(result[3]/60, 2)
                    total_dwell_time_in_hr = round(result[3]/60/60, 2)
                    if total_dwell_time_in_mins>60:
                        total_dwell_time_unit = 'hr'
                        total_dwell_time = total_dwell_time_in_hr
                    else:
                        total_dwell_time_unit = 'mins'
                        total_dwell_time = total_dwell_time_in_mins

                    average_dwell_time_in_mins = round(result[2]/60,2)
                    average_dwell_time_in_hr = round(result[2]/60/60,2)
                    if average_dwell_time_in_mins>60:
                        average_dwell_time = average_dwell_time_in_hr
                        average_dwell_time_unit = 'hr'
                    else:
                        average_dwell_time = average_dwell_time_in_mins
                        average_dwell_time_unit = 'mins'

                    data['data'][result[0]] = {'total_visitor':result[1], 
                            'average_dwell_time':average_dwell_time, 
                            'average_dwell_time_unit':average_dwell_time_unit,
                            'average_dwell_time_in_mins':average_dwell_time_in_mins,
                            'average_dwell_time_in_hr':average_dwell_time_in_hr,

                            'total_dwell_time_in_mins':total_dwell_time_in_mins,
                            'total_dwell_time_in_hr':total_dwell_time_in_hr,
                            'total_dwell_time':total_dwell_time,
                            'total_dwell_time_unit':total_dwell_time_unit,
                            'average_dwell_time_str':average_dwell_time_str, 'total_dwell_time_str':total_dwell_time_str
                            }#average_dwell_time and total_dwell_time are in minutes
            
            data['type'] = 1

        except Exception as e:
            data['msg'] = 'Average Dwell Zone chart is not Generated'
            logger.exception(f"error to average_dwellzone_chart {e}")

        finally:
            session.close()
            return data

    def dwellzone_customer_hr_count_graph(self, store_id, from_date, to_date, zone_details, zone_id):
        session = self.Session()
        try:
            data = {}
            zone_ids = []
            for zone in zone_details:
                if zone_id and zone["zone_id"] == zone_id:
                    zone_ids.append(zone["zone_id"])
                elif not zone_id:
                    zone_ids.append(zone["zone_id"])

            results = session.query(Zone.zone_name,
                                    func.extract("hour", DwellZoneLogs.timestamp),
                                    func.count(DwellZoneLogs.log_id),
                                    func.sum(DwellZoneLogs.duration)
                                    )\
                    .outerjoin(Zone, Zone.zone_id == DwellZoneLogs.zone_id) \
                    .filter(DwellZoneLogs.zone_id.in_(zone_ids),DwellZoneLogs.timestamp.between(from_date,to_date)) \
                    .group_by(Zone.zone_name) \
                    .group_by(DwellZoneLogs.timestamp) \
                    .all()

            for result in results:
                zone_name_ = result[0]
                if zone_name_ not in data:
                    data[zone_name_] = {}
                
                data_hr = int(result[1])
                if data_hr not in data[zone_name_]:
                    data[zone_name_] [data_hr] = {'total_visitor':0, 'total_dwell_time':0, 'total_dwell_time_str':''}

                data[zone_name_][data_hr]['total_visitor'] += result[2]
                data[zone_name_][data_hr]['total_dwell_time'] += result[3]

            for key in data:
                for hr in range(24):
                    if hr not in data[key]:
                        data[key][hr] = {'total_visitor':0, 'total_dwell_time':0, 'total_dwell_time_str':''}
                    else:
                        hours = int(data[key][hr]['total_dwell_time'] // 3600)
                        minutes = int((data[key][hr]['total_dwell_time'] % 3600) // 60)
                        remaining_seconds = int(data[key][hr]['total_dwell_time'] % 60)
                        if hours:
                            data[key][hr]['total_dwell_time_str'] = str(hours)+'hr '+str(minutes)+'mins'
                        else:
                            data[key][hr]['total_dwell_time_str'] = str(minutes)+'mins'
                        
                        data[key][hr]['total_dwell_time'] = round(data[key][hr]['total_dwell_time']/60, 2)
                        data[key][hr]['total_dwell_time_unit'] = 'mins'

        except Exception as e:
            logger.exception(f"error to  dwellzone_customer_hr_count_graph{e}")

        finally:
            session.close()
            return data

    def add_user_widget(self,user_id,dashboard_config):
        try:
            session = self.Session()
            flag = True

            user = session.get(User,user_id)

            if user:
                dashboard_config = ",".join(set(map(str,dashboard_config)))
                if user.user_dashboard:
                    user.user_dashboard = ",".join([user.user_dashboard,dashboard_config])
                else:
                    user.user_dashboard = dashboard_config    
                
                session.commit()
                id = user.user_id
            else:
                flag = False

        except Exception as e:
            logger.exception(f"Failed to update user specific widget:{e}")
            session.rollback()
            flag = False

        finally:
            return flag, id

    def get_user_widget(self,user_id):
        try:
            session = self.Session()
            flag = True

            user = session.get(User,user_id)
            if user.user_dashboard:
                dashboard_config = (user.user_dashboard).split(",")
                dashboard_config = list(set((map(int,dashboard_config))))

            else:
                dashboard_config = []

        except Exception as e:
            logger.exception(f"Failed to get widget configuration:{e}")
            session.rollback()
            flag = False

        finally:
            session.close()
            return flag, dashboard_config

    def remove_widget(self,user_id,widget_id):
        try:
            session = self.Session()
            flag = True

            if not isinstance(widget_id,str):
                widget_id = str(widget_id)

            user = session.get(User,user_id)
            if user.user_dashboard:
                dashboard_config = (user.user_dashboard).split(",")
                dashboard_config.remove(widget_id)
                dashboard_config = ",".join(set(dashboard_config))

                user.user_dashboard = dashboard_config
            session.commit()

        except Exception as e:
            logger.exception(f"Failed to remove widget:{e}")
            session.rollback()
            flag = False

        finally:
            session.close()
            return flag

    def check_camera_with_store_old(self, store_id, camera_id):
        try:
            session = self.Session()
            flag = False

            result = session.query(Camera)\
                .join(Devices, Camera.device_id==Devices.id)\
                .join(Stores, Stores.id==Devices.store_id)\
                .filter(Stores.id==store_id)\
                .filter(Camera.camera_id==camera_id)\
                .first()

            if result:
                flag = True

        except Exception as e:
            logger.exception(f'error in check_camera_with_store - {e}')

        finally:
            return flag

    def check_camera_with_store(self, store_id, camera_id):
        try:
            session = self.Session()
            flag = False

            result = session.query(Camera).get(camera_id)

            if result:
                if result.store_id==store_id:
                    flag = True

        except Exception as e:
            logger.exception(f'error in check_camera_with_store - {e}')

        finally:
            return flag

    def check_cameras_with_store(self, store_id:int, camera_ids:list):
        try:
            session = self.Session()
            flag = True

            results = session.query(Camera.camera_id).filter(Camera.store_id==store_id).all()
            results = [x[0] for x in results]

            for camera_id in camera_ids:
                if camera_id not in results:
                    flag = False
                    break

        except Exception as e:
            flag = False
            logger.exception(f'error in check_cameras_with_store - {e}')

        finally:
            return flag

    def add_campaign(self, user_id, store_ids, campaign_name, campaign_type, campaign_budget, start_date, end_date, campaign_description):
        try:
            session = self.Session()
            campaign_id = None

            campign_data = CampaignManagement(created_by=user_id, campaign_name=campaign_name, campaign_type=campaign_type,
                campaign_budget=campaign_budget, start_date=start_date, end_date=end_date,
                campaign_description=campaign_description, store_ids=store_ids
                )

            session.add(campign_data)
            session.commit()
            campaign_id = campign_data.campaign_id

        except Exception as e:
            logger.exception(f'error in add_campaign - {e}')

        finally:
            session.close()
            return campaign_id

    def get_campaign(self, store_id, status):
        try:
            session = self.Session()
            data = []

            campign_data = session.query(CampaignManagement)\
                    .filter(CampaignManagement.store_ids.contains([store_id]))\
                    .filter(CampaignManagement.delete_status==False)

            #1=ongoing, 2=upcomming, 3=completed, 0=all
            status_names = {1:'Ongoing', 2:'Upcomming', 3:'Completed'}
            now = datetime.datetime.now()
            if status == 0:
                campign_data = campign_data.all()
            elif status == 1:
                campign_data = campign_data.filter(CampaignManagement.start_date<=now)\
                                    .filter(CampaignManagement.end_date>=now)\
                                    .all()
            elif status == 2:
                campign_data = campign_data.filter(CampaignManagement.start_date>=now)\
                                    .filter(CampaignManagement.end_date>=now)\
                                    .all()

            elif status == 3:
                campign_data = campign_data.filter(CampaignManagement.start_date<now)\
                                    .filter(CampaignManagement.end_date<now)\
                                    .all()

            for campign_datum in campign_data:
                if status == 0:
                    if campign_datum.start_date<=now and campign_datum.end_date>=now:
                        status_name = status_names[1]
                        status_code = 1
                    elif campign_datum.start_date>=now and campign_datum.end_date>=now:
                        status_name = status_names[2]
                        status_code = 2
                    elif campign_datum.start_date<now and campign_datum.end_date<now:
                        status_name = status_names[3]
                        status_code = 3
                else:
                    status_name = status_names[status]
                    status_code = status

                data.append({
                    "campaign_id": campign_datum.campaign_id,
                    "campaign_name": campign_datum.campaign_name,
                    "campaign_type": campign_datum.campaign_type,
                    "campaign_budget": campign_datum.campaign_budget,
                    "start_date": campign_datum.start_date,
                    "end_date": campign_datum.end_date,
                    "campaign_description": campign_datum.campaign_description,
                    "store_ids": campign_datum.store_ids,
                    "created_by": campign_datum.created_by,
                    "updated_by": campign_datum.updated_by,
                    "created_datetime": campign_datum.created_datetime,
                    "update_datetime": campign_datum.update_datetime,
                    "status_name": status_name,
                    "status_code": status_code,
                    })

        except Exception as e:
            logger.exception(f'error in get_campaign - {e}')

        finally:
            session.close()
            return data

    def edit_campaign(self, user_id, campaign_id, store_ids, campaign_name, campaign_type, campaign_budget, start_date, end_date, campaign_description):
        try:
            session = self.Session()
            flag = False

            campign_data = session.query(CampaignManagement).filter(CampaignManagement.campaign_id==campaign_id)\
                    .filter(CampaignManagement.delete_status==False)\
                    .first()
            if campign_data:
                campign_data.store_ids = store_ids
                campign_data.campaign_name = campaign_name
                campign_data.campaign_type = campaign_type
                campign_data.campaign_budget = campaign_budget
                campign_data.start_date = start_date
                campign_data.end_date = end_date
                campign_data.campaign_description = campaign_description
                campign_data.updated_by = user_id
                campign_data.update_datetime = datetime.datetime.now()

                session.commit()
                flag = True

        except Exception as e:
            logger.exception(f'error in edit_campaign - {e}')

        finally:
            session.close()
            return flag

    def get_campaign_by_id(self, campaign_id):
        try:
            session = self.Session()
            data = {}

            campign_datum = session.query(CampaignManagement).get(campaign_id)
            if campign_datum:
                data = {
                    "campaign_id": campign_datum.campaign_id,
                    "campaign_name": campign_datum.campaign_name,
                    "campaign_type": campign_datum.campaign_type,
                    "campaign_budget": campign_datum.campaign_budget,
                    "start_date": campign_datum.start_date,
                    "end_date": campign_datum.end_date,
                    "campaign_description": campign_datum.campaign_description,
                    "store_ids": campign_datum.store_ids,
                    "created_by": campign_datum.created_by,
                    "updated_by": campign_datum.updated_by,
                    "created_datetime": campign_datum.created_datetime,
                    "update_datetime": campign_datum.update_datetime
                }

        except Exception as e:
            logger.exception(f'error in get_campaign_by_id - {e}')

        finally:
            session.close()
            return data


    def delete_campaign(self, user_id, campaign_id, input_store_id, delete_all):
        try:
            session = self.Session()
            flag = False
            campign_data = session.query(CampaignManagement).get(campaign_id)
            if campign_data and delete_all:
                campign_data.delete_status = True
                campign_data.updated_by = user_id
                campign_data.update_datetime = datetime.datetime.now()
                session.commit()
                flag = True

            elif campign_data and not delete_all:
                if len(campign_data.store_ids)>1:
                    campign_data.store_ids = [x for x in campign_data.store_ids if x!=input_store_id]
                    campign_data.updated_by = user_id
                    campign_data.update_datetime = datetime.datetime.now()
                    session.commit()
                    flag = True
                else:
                    campign_data.delete_status = True
                    campign_data.updated_by = user_id
                    campign_data.update_datetime = datetime.datetime.now()
                    session.commit()
                    flag = True

        except Exception as e:
            logger.exception(f'error in delete_campaign - {e}')

        finally:
            session.close()
            return flag

    def get_report(self, zone_category_id, from_date, to_date, store_ids):
        try:
            file_path = ''
            print(zone_category_id, from_date, to_date, store_ids)

            session = self.Session()
            zone_category_datum = session.query(ZoneCategory).get(zone_category_id)

            if zone_category_datum.zone_name == 'footfall_zone':
                report_data = session.query(FootfallZoneLogs, Zone, Stores)\
                    .join(Zone, Zone.zone_id==FootfallZoneLogs.zone_id)\
                    .join(Stores, Zone.store_id==Stores.id)\
                    .filter(FootfallZoneLogs.timestamp>=from_date)\
                    .filter(FootfallZoneLogs.timestamp<=to_date)\
                    .filter(Zone.store_id.in_(store_ids))\
                    .all()

                data = []
                for report_datum in report_data:
                    data.append({
                        'store_name': report_datum.Stores.name,
                        'zone_name': report_datum.Zone.zone_name,
                        'timestamp': report_datum.FootfallZoneLogs.timestamp,
                        'age': report_datum.FootfallZoneLogs.age,
                        'gender': report_datum.FootfallZoneLogs.gender,
                        'direction': report_datum.FootfallZoneLogs.direction,
                        })

                df = pd.DataFrame(data)
                file_path = str(datetime.datetime.now()).replace(' ','_')+'.xlsx'
                df.to_excel(os.path.join('data', 'reports', file_path), index=False)
            
            elif zone_category_datum.zone_name == 'dwell_zone':
                report_data = session.query(DwellZoneLogs, Zone, Stores)\
                    .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                    .join(Stores, Zone.store_id==Stores.id)\
                    .filter(DwellZoneLogs.timestamp>=from_date)\
                    .filter(DwellZoneLogs.timestamp<=to_date)\
                    .filter(Zone.store_id.in_(store_ids))\
                    .all()
                
                data = []
                for report_datum in report_data:
                    data.append({
                        'store_name': report_datum.Stores.name,
                        'zone_name': report_datum.Zone.zone_name,
                        'timestamp': report_datum.DwellZoneLogs.timestamp,
                        'start_times': report_datum.DwellZoneLogs.start_times,
                        'end_times': report_datum.DwellZoneLogs.end_times,
                        'duration': report_datum.DwellZoneLogs.duration,
                        'person_type': report_datum.DwellZoneLogs.person_type,
                        })

                df = pd.DataFrame(data)
                file_path = str(datetime.datetime.now()).replace(' ','_')+'.xlsx'
                df.to_excel(os.path.join('data', 'reports', file_path), index=False)

        except Exception as e:
            logger.exception(f'error in get_report - {e}')

        finally:
            session.close()
            return file_path

    def raw_logs_footfall_zone(self, page_no, page_limit, store_id, from_date, to_date):
        page_limit = 10
        session = self.Session()
        try:
            data = []
            count = 0

            if page_no < 0:
                page_no = 0

            starting = int(page_no) * int(page_limit)

            results = session.query(FootfallZoneLogs, Zone, Stores) \
                .join(Zone, Zone.zone_id == FootfallZoneLogs.zone_id) \
                .join(Stores, Zone.store_id == Stores.id) \
                .filter(FootfallZoneLogs.timestamp >= from_date) \
                .filter(FootfallZoneLogs.timestamp <= to_date) \
                .filter(Zone.store_id == store_id)

            count = results.count()

            results = results.order_by(FootfallZoneLogs.log_id.desc()).limit(page_limit).offset(starting)

            direction_label = {0: 'Entry', 1: 'Exit'}
            gender_label = {0: 'Male', 1: 'Female', None: None}

            def get_age_group(age):
                if age is None:
                    return None
                if age <= 12:
                    return "Child"
                elif age <= 17:
                    return "Teen"
                elif age <= 24:
                    return "Young Adult"
                elif age <= 44:
                    return "Adult"
                elif age <= 64:
                    return "Middle Aged"
                else:
                    return "Senior"

            for result in results:
                employee = False
                age_group = get_age_group(result.FootfallZoneLogs.age)
                if result.FootfallZoneLogs.user_id:
                    employee = True
                data.append({
                    'log_id': result.FootfallZoneLogs.log_id,
                    'date': result.FootfallZoneLogs.timestamp.date().isoformat(),
                    'time': result.FootfallZoneLogs.timestamp.time().isoformat().split('.')[0],
                    'direction': direction_label[result.FootfallZoneLogs.direction],
                    'zone_name': result.Zone.zone_name,
                    'age': age_group,
                    'gender': gender_label[result.FootfallZoneLogs.gender],
                    'image': image_util.get_image_url(result.FootfallZoneLogs.image, thumbnail=False),
                    'image_thumbnail': image_util.get_image_url(result.FootfallZoneLogs.image, thumbnail=True),
                    'is_employee': employee,
                })

        except Exception as e:
            logger.exception(f'error in raw_logs_footfall_zone - {e}')

        finally:
            session.close()
            return count, data


    def raw_logs_dwell_zone(self, page_no, page_limit, store_id, from_date, to_date, dwell_zone_category_id=None):
        page_limit = 10
        session = self.Session()
        try :
            data = []
            count = 0

            if page_no<0:
                page_no = 0

            starting = int(page_no) * int(page_limit)

            results = session.query(DwellZoneLogs, Zone, Stores)\
                .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                .join(Stores, Zone.store_id==Stores.id)\
                .filter(DwellZoneLogs.timestamp>=from_date)\
                .filter(DwellZoneLogs.timestamp<=to_date)\
                .filter(Zone.store_id==store_id)
            
            if dwell_zone_category_id:
                results = results.filter(Zone.dwell_zone_category_id==dwell_zone_category_id)

            count = results.count()
            results = results.order_by(DwellZoneLogs.log_id.desc()).limit(page_limit).offset(starting)
            
            for result in results:
                hours = int(result.DwellZoneLogs.duration // 3600)
                minutes = int((result.DwellZoneLogs.duration % 3600) // 60)
                seconds = result.DwellZoneLogs.duration % 60
                if hours:
                    duration = f'{hours}H {minutes}M {seconds:.1f}S'
                elif minutes:
                    duration = f'{minutes}M {seconds:.1f}S'
                else:
                    duration = f'{seconds:.1f}S'

                data.append({
                    'start_date': result.DwellZoneLogs.start_times.split(' ')[0],
                    'start_time': result.DwellZoneLogs.start_times.split(' ')[1].split('.')[0],
                    'end_date': result.DwellZoneLogs.end_times.split(' ')[0],
                    'end_time': result.DwellZoneLogs.end_times.split(' ')[1].split('.')[0],
                    'duration': duration,
                    'zone_name': result.Zone.zone_name,
                    'image': image_util.get_image_url(result.DwellZoneLogs.image, thumbnail=False),
                    'image_thumbnail': image_util.get_image_url(result.DwellZoneLogs.image, thumbnail=True),
                    })

        except Exception as e:
            print('e',e)
            logger.exception(f'error in raw_logs_dwell_zone - {e}')

        finally:
            session.close()
            return count, data

    def add_camera(self, store_id, camera_name, camera_ip_address, username, password, rtsp_link, location):
        try:
            session = self.Session()
            camera_id = None
            timestamp = datetime.datetime.now()

            camera = Camera(
                store_id=store_id,camera_name=camera_name,
                camera_ip_address=camera_ip_address, username=username, password=password,
                rtsp_link=rtsp_link, location=location, is_updated=True,
                create_datetime=timestamp, last_updated_datetime=timestamp
                            )
            
            session.add(camera)
            session.commit()

            camera_id = camera.camera_id
        
        except Exception as e:
            logger.exception(f'error in add_camera - {e}')
            session.rollback()

        finally:
            session.close()
            return camera_id
        
    def update_camera(self, camera_id, camera_name, camera_ip_address, username, password, rtsp_link, location):
        try:
            session = self.Session()
            flag = False

            camera = session.query(Camera).get(camera_id)
            if camera:
                camera.camera_name = camera_name
                camera.camera_ip_address = camera_ip_address
                camera.username = username
                camera.password = password
                camera.rtsp_link = rtsp_link
                camera.last_updated_datetime = datetime.datetime.now()
                camera.location = location
                camera.is_updated=True
                session.commit()
                flag = True

        except Exception as e:
            logger.exception(f'error in update_camera - {e}')
            session.rollback()

        finally:
            session.close()
            return flag

    def delete_camera(self, camera_id):
        try:
            flag = False
            session = self.Session()
            camera = session.query(Camera).get(camera_id)
            if camera:
                camera.delete_status = True
                camera.is_updated=True
                camera.last_updated_datetime = datetime.datetime.now()
                session.commit()
                flag = True

        except Exception as e:
            logger.exception(f'error in delete_camera - {e}')
            session.rollback()

        finally:
            session.close()
            return flag

    def add_feature(self, user_id, store_id, feature_name, feature_category_id, description, use_case_ids):
        try:
            session = self.Session()
            feature_id = None

            feature = Features(feature_name=feature_name,
                               feature_category_id=feature_category_id,
                               store_id=store_id, description=description,
                               use_case_ids=use_case_ids, created_by=user_id,

                               )

            session.add(feature)
            session.commit()
            feature_id = feature.feature_id

        except Exception as e:
            logger.exception(f'error in add_feature - {e}')
            session.rollback()

        finally:
            session.close()
            return feature_id

    def update_feature(self, user_id, store_id, feature_id, feature_name, feature_category_id, description, use_case_ids):
        try:
            session = self.Session()
            flag = False
            msg = ''

            feature = session.query(Features).get(feature_id)
            if feature:
                if feature.store_id != store_id:
                    msg = 'Feature is not belongs to the Store'

                else:
                    feature.feature_name = feature_name
                    feature.feature_category_id = feature_category_id
                    feature.description = description
                    feature.use_case_ids = use_case_ids
                    feature.updated_by = user_id
                    feature.update_datetime = datetime.datetime.now()

                    session.commit()
                    flag = True

        except Exception as e:
            logger.exception(f'error in update_feature - {e}')
            session.rollback()

        finally:
            session.close()
            return flag, msg

    def delete_feature(self, user_id, store_id, feature_id):
        try:
            session = self.Session()
            flag = False
            msg = ''

            feature = session.query(Features).get(feature_id)
            if feature:
                if feature.store_id != store_id:
                    msg = 'Feature is not belongs to the Store'

                else:
                    feature.delete_status = True
                    feature.updated_by = user_id
                    feature.update_datetime = datetime.datetime.now()
                    session.commit()
                    flag = True

        except Exception as e:
            logger.exception(f'error in delete_feature - {e}')
            session.rollback()

        finally:
            session.close()
            return flag, msg

    def get_feature(self, user_id, store_id):
        try:
            session = self.Session()
            data = []
            features = session.query(Features, FeaturesCategory)\
                    .join(FeaturesCategory, FeaturesCategory.id==Features.feature_category_id)\
                    .filter(Features.store_id==store_id)\
                    .filter(Features.delete_status==False)\
                    .all()
      
            for feature in features:
                usecase_names = []
                
                if feature.Features.use_case_ids:
                    usecase_ids = feature.Features.use_case_ids.split(',')
                
                    for usecase_id in usecase_ids:
                        usecase_datum = session.query(UseCase).get(int(usecase_id))
                        if usecase_datum:
                            usecase_names.append(usecase_datum.name)
                        else:
                            usecase_names.append('')
                
                else:
                    usecase_ids = []

                data.append({
                    'feature_id': feature.Features.feature_id,
                    'feature_name': feature.Features.feature_name,
                    'feature_category_id': feature.Features.feature_category_id,
                    'feature_category_name': feature.FeaturesCategory.name,
                    'store_id': feature.Features.store_id,
                    'description': feature.Features.description,
                    'created_by': feature.Features.created_by,
                    'updated_by': feature.Features.updated_by,
                    'created_datetime': feature.Features.created_datetime,
                    'update_datetime': feature.Features.update_datetime,
                    'usecase_ids': usecase_ids,
                    'usecase_names': usecase_names
                })

        except Exception as e:
            logger.exception(f'error in get_feature - {e}')
            session.rollback()

        finally:
            session.close()
            return data

    def add_zone(self, user_id, zone_name, zone_category_id, features_ids, camera_id, store_id):
        session = self.Session()
        zone_id = None
        try:
            zone = Zone(zone_name=zone_name,
                        zone_category_id=zone_category_id,
                        features_ids=features_ids,
                        store_id=store_id,
                        camera_id=camera_id,
                        is_updated=True,
                        created_by=user_id,
                )
            session.add(zone)
            session.commit()

            zone_id = zone.zone_id

        except Exception as e:
            logger.exception(f'error in add_zone - {e}')
            session.rollback()

        finally:
            session.close()
            return zone_id

    def update_zone(self, user_id, zone_id, zone_name, zone_category_id, features_ids, camera_id, store_id):
        session = self.Session()
        flag = False
        try:
            zone = session.query(Zone).get(zone_id)
            if zone:
                zone.zone_name = zone_name
                zone.zone_category_id = zone_category_id
                zone.features_ids = features_ids
                zone.camera_id = camera_id
                zone.is_updated = True
                zone.last_updated_datetime = datetime.datetime.now()
                zone.updated_by = user_id

                session.commit()
                flag = True

        except Exception as e:
            logger.exception(f'error in update_zone - {e}')
            session.rollback()

        finally:
            session.close()
            return flag

    def get_zones(self, store_id, camera_id, zone_category_id=None):
        session = self.Session()
        data=[]
        try:
            results = session.query(Zone, ZoneCategory, Camera)\
                    .join(ZoneCategory, ZoneCategory.zone_category_id==Zone.zone_category_id)\
                    .join(Camera, Camera.camera_id==Zone.camera_id)\
                    .filter(Zone.store_id==store_id)\
                    .filter(Zone.delete_status==False)

            if camera_id:
                results = results.filter(Zone.camera_id==camera_id)

            if zone_category_id:
                results = results.filter(ZoneCategory.zone_category_id==zone_category_id)

            results = results.all()

            for result in results:
                features_ids = result.Zone.features_ids
                features_names = []

                if features_ids:
                    features_ids = features_ids.split(',')

                    for features_id in features_ids:
                        feature = session.query(Features).get(int(features_id))
                        if feature:
                            features_names.append(feature.feature_name)
                        else:
                            features_names.append('')
                else:
                    features_ids = []

                data.append(
                        {
                            'zone_id': result.Zone.zone_id,
                            'zone_name': result.Zone.zone_name,
                            'zone_category_id': result.Zone.zone_category_id,
                            'roi': result.Zone.roi,
                            'camera_id': result.Zone.camera_id,
                            'camera_name': result.Camera.camera_name,
                            'zone_category_name': result.ZoneCategory.zone_name,
                            'features_names': features_names,
                            'features_ids': features_ids
                        }
                    )

        except Exception as e:
            logger.exception(f'get_zones error - {e}')

        finally:
            session.close()
            return data

    def alerts(self, last_checked_log_id, store_id):
        try:
            print('dbc', last_checked_log_id, store_id)
            session = self.Session()
            #dwell logs
            dwell_logs = []
            timestamp_checked = datetime.datetime.now()
            if last_checked_log_id:
                results = session.query(DwellZoneLogs, Zone, ZoneCategory)\
                    .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                    .join(ZoneCategory, ZoneCategory.zone_category_id==Zone.zone_category_id)\
                    .filter(DwellZoneLogs.log_id>last_checked_log_id)\
                    .filter(Zone.store_id==store_id)\
                    .order_by(DwellZoneLogs.log_id.desc()).all()

                for result in results:
                    if result.DwellZoneLogs.log_id > last_checked_log_id:
                        last_checked_log_id = result.DwellZoneLogs.log_id

                    dwell_logs.append(
                        {
                            'log_id': result.DwellZoneLogs.log_id,
                            'title' : f'The Wait time of Queue has exceeded more than {result.DwellZoneLogs.duration} minutes',
                            'data': f'The Queue started from {result.DwellZoneLogs.start_times} to {result.DwellZoneLogs.end_times}'
                         }
                    )

            else:
                result = session.query(DwellZoneLogs, Zone, ZoneCategory)\
                    .join(Zone, Zone.zone_id==DwellZoneLogs.zone_id)\
                    .join(ZoneCategory, ZoneCategory.zone_category_id==Zone.zone_category_id)\
                    .filter(Zone.store_id==store_id)\
                    .order_by(DwellZoneLogs.log_id.desc()).first()

                last_checked_log_id = result.DwellZoneLogs.log_id

        except Exception as e:
            logger.exception(f'alerts error - {e}')

        finally:
            session.close()
            return dwell_logs, last_checked_log_id

    def get_usecase(self):
        data = {}
        try:
            session = self.Session()
            results = session.query(UseCase).all()
            for result in results:
                data[result.id] = result.name

        except Exception as e:
            logger.exception(f'get_usecase - {e}')

        finally:
            session.close()
            return data

    def get_usecase_1(self):
        data = [] 
        try:
            session = self.Session()
            results = session.query(UseCase).all()
            for result in results:
                data.append({'id': result.id, 'name': result.name})

        except Exception as e:
            logger.exception(f'get_usecase_1 - {e}')

        finally:
            session.close()
            return data

    def get_feature_category(self):
        data =[]
        try:
            session = self.Session()
            results = session.query(FeaturesCategory).all()
            for result in results:
                data.append({'id': result.id, 'name': result.name})

        except Exception as e:
            logger.exception(f'get_feature_category - {e}')

        finally:
            session.close()
            return data
    
    """
    def get_feedback_questions(self, store_id):
        try:
            data = []
            session = self.Session()
            questions = session.query(FeedbackQuestions).filter(FeedbackQuestions.store_id==store_id).all()
            for question in questions:
                data.append({'id': question.id, 'question': question.question})

        except Exception as e:
            logger.exception(f'get_feedback_questions - {e}')

        finally:
            session.close()
            return data
    

    def add_feedback(self, store_id, user_id, username, question_ids, ratings, feedbacks):
        try:
            feedback_id = None
            session = self.Session()
            feedback = Feedbacks(username=username, question_ids=question_ids, ratings=ratings, feedbacks=feedbacks, store_id=store_id, user_id=user_id)
            session.add(feedback)
            session.commit()
            feedback_id = feedback.id

        except Exception as e:
            session.rollback()
            logger.exception(f'add_feedback - {e}')

        finally:
            session.close()
            return feedback_id
    """

    def get_feedback_cards(self, store_id, from_date, to_date):
        print(from_date, to_date)
        try:
            data = {
                'type': 0,
                'total_feedback_count': 0,
                'total_postive_feedback_count': 0,
                'total_negative_feedback_count': 0,
                'average_feecback_ratings': 0
            }
            session = self.Session()

            results = session.query(Feedbacks)\
                    .filter(Feedbacks.store_id==store_id)\
                    .filter(Feedbacks.timestamp>=from_date)\
                    .filter(Feedbacks.timestamp<=to_date)\
                    .all()

            total_rating = 0
            for result in results:
                for question_id, rating, feedbacks in zip(result.question_ids, result.ratings, result.feedbacks):
                    data['total_feedback_count'] += 1
                    if rating:
                        total_rating += rating
                        if rating>=3:
                            data['total_postive_feedback_count'] += 1
                        else:
                            data['total_negative_feedback_count'] += 1

            data['average_feecback_ratings'] = total_rating/data['total_feedback_count']
            data['type'] = 1

        except Exception as e:
            session.rollback()
            logger.exception(f'error in get_feedback_cards - {e}')

        finally:
            session.close()
            return data

    def get_feedback_charts(self, store_id,from_date, to_date):
        try:
            data = {
                'type': 0,
                'all_ratings':{0:0, 1:0, 2:0, 3:0, 4:0, 5:0},#0 is if the user only shared the feedback without rating
                'question_wise_ratings':{},
                'question_data': {}
            }
            session = self.Session()

            questions = session.query(FeedbackQuestions).filter(FeedbackQuestions.store_id==store_id).all()
            for question in questions:
                data['question_data'][question.id] = question.question

            results = session.query(Feedbacks)\
                    .filter(Feedbacks.store_id==store_id)\
                    .filter(Feedbacks.timestamp>=from_date)\
                    .filter(Feedbacks.timestamp<=to_date)\
                    .all()

            for result in results:
                for question_id, rating, feedbacks in zip(result.question_ids, result.ratings, result.feedbacks):

                    if question_id not in data['question_wise_ratings']:
                        data['question_wise_ratings'][question_id] = {0:{'count':0, 'average':0}, 
                                1:{'count':0, 'average':0}, 
                                2:{'count':0, 'average':0}, 
                                3:{'count':0, 'average':0}, 
                                4:{'count':0, 'average':0}, 
                                5:{'count':0, 'average':0}
                                }

                    if rating:
                        data['all_ratings'][rating] += 1
                        data['question_wise_ratings'][question_id][rating]['count'] += 1
                    else:
                        data['all_ratings'][0] += 1
                        data['question_wise_ratings'][question_id][0]['count'] += 1

            for q_id, q_data in data['question_wise_ratings'].items():
                for key, val in q_data.items():
                    if val['count']:
                        val['average'] = (key*val['count'])/val['count']
                    else:
                        val['average'] = 0

            data['type'] = 1

        except Exception as e:
            session.rollback()
            logger.exception(f'error in get_feedback_charts - {e}')

        finally:
            session.close()
            return data

    def get_feedback_graphs(self, store_id, from_date, to_date):
        try:
            session = self.Session()

            data = {'type':0, 'data':{}}

            results = session.query(Feedbacks)\
                    .filter(Feedbacks.store_id==store_id)\
                    .filter(func.date(Feedbacks.timestamp)>=from_date)\
                    .filter(func.date(Feedbacks.timestamp)<=to_date)\
                    .all()

            for result in results:
                date_str = str(result.timestamp.date())
                if date_str not in data:
                    data['data'][date_str] = {'average_ratings':0, 'total_count_ratings':0, 'total_feedback':0}

                for question_id, rating, feedbacks in zip(result.question_ids, result.ratings, result.feedbacks):
                    if rating:
                        data['data'][date_str]['total_count_ratings'] += rating
                    data['data'][date_str]['total_feedback'] += 1

            for key, val in data['data'].items():
                val['average_ratings'] = val['total_count_ratings']/val['total_feedback']

            data['type'] = 1

        except Exception as e:
            session.rollback()
            logger.exception(f'error in get_feedback_graphs - {e}')

        finally:
            session.close()
            return data

    def get_all_feedbacks(self, store_id, from_date, to_date):
        try:
            session = self.Session()

            data = {'type':0, 'data':{}, 'question_data':{}}

            data['question_data'] = {}
            questions = session.query(FeedbackQuestions).filter(FeedbackQuestions.store_id==store_id).all()
            for question in questions:
                data['question_data'][question.id] = question.question

            results = session.query(Feedbacks)\
                    .filter(Feedbacks.store_id==store_id)\
                    .filter(func.date(Feedbacks.timestamp)>=from_date)\
                    .filter(func.date(Feedbacks.timestamp)<=to_date)\
                    .all()

            for result in results:
                data['data'][result.id] = {'timestamp':result.timestamp, 'feedbacks':[], 'username':result.username, 'user_id':result.user_id}

                for question_id, rating, feedbacks in zip(result.question_ids, result.ratings, result.feedbacks):
                    data['data'][result.id]['feedbacks'].append(
                        {'quesiton_id':question_id, 'rating':rating, 'feedbacks':feedbacks}
                    )

            data['type'] = 1

        except Exception as e:
            session.rollback()
            logger.exception(f'error in get_all_feedbacks - {e}')

        finally:
            session.close()
            return data

    def create_new_zone(self, zone_name, zone_category_id, features_ids, camera_data, store_id, user_id):
        zone_ids = []
        try:
            session = self.Session()
            reference_id = str(time.time())
            timestamp = datetime.datetime.now()

            for camera_datum in camera_data:
                roi=str([int(camera_datum['zone_coordinates']['x1']), 
                         int(camera_datum['zone_coordinates']['y1']),
                         int(camera_datum['zone_coordinates']['x2']),
                         int(camera_datum['zone_coordinates']['y2'])
                         ])
                
                zone = Zone(zone_name=zone_name,
                            zone_category_id=zone_category_id,
                            features_ids=features_ids,
                            store_id=store_id,
                            camera_id=camera_datum['camera_id'],
                            is_updated=True,
                            created_by=user_id,
                            roi=roi,reference_id=reference_id,
                            create_datetime=timestamp,
                            last_updated_datetime=timestamp,
                    )
                session.add(zone)
                session.commit()
                zone_ids.append(zone.zone_id)

        except Exception as e:
            logger.exception(f'error in create_new_zone - {e}')
            session.rollback()

        finally:
            session.close()
            return zone_ids

    def get_zones_1(self, store_id, zone_category_id=0):
        try:
            data = {}
            session = self.Session()

            results = session.query(Zone, Camera, ZoneCategory)\
                .join(Camera, Zone.camera_id==Camera.camera_id)\
                .join(ZoneCategory, ZoneCategory.zone_category_id==Zone.zone_category_id)\
                .filter(Zone.store_id==store_id)\
                .filter(Zone.delete_status==False)
            
            if zone_category_id:
                results = results.filter(Zone.zone_category_id==zone_category_id)
            
            results = results.all()

            for result in results:
                if result.Zone.reference_id not in data:

                    features_ids = result.Zone.features_ids
                    features_names = []

                    if features_ids:
                        features_ids = features_ids.split(',')

                        for features_id in features_ids:
                            feature = session.query(Features).get(int(features_id))
                            if feature:
                                features_names.append(feature.feature_name)
                            else:
                                features_names.append('')
                    else:
                        features_ids = []

                    data[result.Zone.reference_id] = {
                            "zone_name":result.Zone.zone_name,
                            "features_ids":features_ids,
                            "features_names":features_names,
                            "zone_category_id": result.Zone.zone_category_id,
                            "zone_category_name": result.ZoneCategory.zone_name,

                            "camera_data":[]

                    }


                x1, y1, x2, y2 = eval(result.Zone.roi)
                data[result.Zone.reference_id]["camera_data"].append(
                        {"zone_id":result.Zone.zone_id, "camera_id":result.Zone.camera_id, "camera_name":result.Camera.camera_name, "zone_coordinates": {"x1":x1, "y1":y1, "x2":x2, "y2":y2}}
                )
                

        except Exception as e:
            logger.exception(f'error in get_zones_1 - {e}')
            session.rollback()

        finally:
            session.close()
            return data

    def check_feature_mapped_with_zone(self, feature_id, store_id):
        try:
            is_mapped = False
            session = self.Session()
            zone_results = session.query(Zone).all()
            #.filter(Zone.store_id==store_id)
            
            for zone_result in zone_results:
                features_ids = zone_result.features_ids

                if features_ids:
                    features_ids = features_ids.split(',')

                    if str(feature_id) in features_ids:
                        is_mapped = True
                        break

        except Exception as e:
            logger.exception(f'error in check_feature_mapped_with_zone - {e}')
        
        finally:
            session.close()
            return is_mapped

    def edit_zone(self, reference_id, zone_name, zone_category_id, features_ids, camera_data, store_id, user_id):
        try:
            zone_ids = []
            session = self.Session()
            saved_zone_ids = []
            zone_id_result = session.query(Zone)\
                                .filter(Zone.reference_id==reference_id)\
                                .filter(Zone.store_id==store_id)\
                                .filter(Zone.delete_status==False)

            for zone_id_result_1 in zone_id_result:
                saved_zone_ids.append(zone_id_result_1.zone_id)
            
            #print('saved_zone_ids', saved_zone_ids)

            updating_zone_ids = []#for deleting

            #for updating and adding new zones
            for camera_datum in camera_data:
                
                if 'zone_id' in camera_datum and camera_datum['zone_id'] in saved_zone_ids:
                    updating_zone_ids.append(camera_datum['zone_id'])

                    zone_result = session.query(Zone)\
                                .filter(Zone.reference_id==reference_id)\
                                .filter(Zone.store_id==store_id)\
                                .filter(Zone.camera_id==camera_datum['camera_id'])\
                                .filter(Zone.zone_id==camera_datum['zone_id'])\
                                .filter(Zone.delete_status==False)\
                                .first()
                    
                    #print('zone_result', zone_result)

                    if zone_result:
                        roi=str([camera_datum['zone_coordinates']['x1'],
                             camera_datum['zone_coordinates']['y1'],
                             camera_datum['zone_coordinates']['x2'],
                             camera_datum['zone_coordinates']['y2']
                             ])

                        zone_result.zone_name = zone_name
                        zone_result.zone_category_id = zone_category_id
                        zone_result.features_ids = features_ids
                        zone_result.roi = roi
                        zone_result.is_updated = True
                        zone_result.updated_by = user_id
                        zone_result.last_updated_datetime = datetime.datetime.now()

                        session.commit()
                        zone_ids.append(camera_datum['zone_id'])

                elif 'zone_id' not in camera_datum:
                    roi=str([int(camera_datum['zone_coordinates']['x1']),
                             int(camera_datum['zone_coordinates']['y1']),
                             int(camera_datum['zone_coordinates']['x2']),
                             int(camera_datum['zone_coordinates']['y2'])
                             ])

                    zone = Zone(zone_name=zone_name,
                            zone_category_id=zone_category_id,
                            features_ids=features_ids,
                            store_id=store_id,
                            camera_id=camera_datum['camera_id'],
                            is_updated=True,
                            created_by=user_id,
                            roi=roi,reference_id=reference_id,
                        )
                    session.add(zone)
                    session.commit()
                    zone_ids.append(zone.zone_id)

            #print('updating_zone_ids', updating_zone_ids)
            for zid in saved_zone_ids:
                if zid not in updating_zone_ids:
                    #print('to delete', zid)
                    delete_zid = session.query(Zone).get(zid)
                    #print('delete_zid', delete_zid)
                    if delete_zid:
                        delete_zid.delete_status = True
                        delete_zid.is_updated = True
                        delete_zid.updated_by = user_id
                        delete_zid.last_updated_datetime = datetime.datetime.now()
                        session.commit()
                        zone_ids.append(zid)
                    #else:
                    #    print(delete_zid, ' isnotfound')

        except Exception as e:
            logger.exception(f'error in edit_zone - {e}')
            session.rollback()

        finally:
            session.close()
            return zone_ids

    def delete_zone_1(self, user_id, store_id, reference_id):
        try:
            zone_ids = []
            count = 0
            session = self.Session()

            results = session.query(Zone)\
                .filter(Zone.reference_id==reference_id)\
                .filter(Zone.store_id==store_id)\
                .all()
            count = len(results)

            for result in results:
                result.delete_status = True
                result.is_updated = True
                result.updated_by = user_id
                result.last_updated_datetime = datetime.datetime.now()
                session.commit()
                zone_ids.append(result.zone_id)

        except Exception as e:
            logger.exception(f'error in delete_zone_1 - {e}')
            session.rollback()

        finally:
            session.close()
            if count != len(zone_ids):
                return False, zone_ids
            else:
                return True, zone_ids

    def get_feedback_questions(self):
        try:
            questions = {}
            session = self.Session()
            results = session.query(FeedbackQuestions).all()
            for result in results:
                if result.rating_id not in questions:
                    questions[result.rating_id] = {}
                
                questions[result.rating_id][result.id] = result.question

        except Exception as e:
            logger.exception(f'error in get_feedback_questions - {e}')

        finally:
            session.close()
            return questions

    def add_feedbacks(self, store_id, question_ids, rating_id):
        try:
            feedback_id = None
            session = self.Session()
            feedback = FeedbackAnswers(store_id=store_id, question_ids=question_ids, rating_id=rating_id)

            session.add(feedback)
            session.commit()
            feedback_id = feedback.id

        except Exception as e:
            session.rollback()
            logger.exception(f'error in add_feedbacks - {e}')

        finally:
            session.close()
            return feedback_id

    def get_feedback_cards_1(self, store_id, from_date, to_date):
        try:
            data = {
                'type': 0,
                'total_rating_count': 0,
                'total_postive_rating_count': 0,
                'total_negative_rating_count': 0,
                'average_ratings': 0
            }
            session = self.Session()

            results = session.query(FeedbackAnswers)\
                    .filter(FeedbackAnswers.store_id==store_id)\
                    .filter(FeedbackAnswers.timestamp>=from_date)\
                    .filter(FeedbackAnswers.timestamp<=to_date)\
                    .all()

            total_rating = 0
            for result in results:

                data['total_rating_count'] += 1

                total_rating += result.rating_id

                if result.rating_id>=3:
                    data['total_postive_rating_count'] += 1
                else:
                    data['total_negative_rating_count'] += 1
                        

            data['average_ratings'] = total_rating/data['total_rating_count']
            data['type'] = 1

        except Exception as e:
            logger.exception(f'error in get_feedback_cards_1 - {e}')

        finally:
            session.close()
            return data

    def get_feedback_charts_1(self, store_id, from_date, to_date):
        try:
            data = {
                'type': 0,
                'all_ratings':{1:0, 2:0, 3:0, 4:0, 5:0},
                'feedback_counts':{},
                'question_data': {}
            }
            session = self.Session()
            feedback_questions = {}

            questions = session.query(FeedbackQuestions).all()
            for question in questions:
                if question.rating_id not in data['question_data']:
                    data['question_data'][question.rating_id] = {}
                data['question_data'][question.rating_id][question.id] = question.question

                feedback_questions[str(question.id)] = {'question':question.question,
                                                                    'rating':question.rating_id}

            results = session.query(FeedbackAnswers)\
                    .filter(FeedbackAnswers.store_id==store_id)\
                    .filter(FeedbackAnswers.timestamp>=from_date)\
                    .filter(FeedbackAnswers.timestamp<=to_date)\
                    .all()

            for result in results:
                data['all_ratings'][result.rating_id] += 1

                if result.question_ids:
                    question_ids = result.question_ids.split(',')

                    for question_id in question_ids:
                        if question_id not in data['feedback_counts']:
                            data['feedback_counts'][question_id] = 0

                        data['feedback_counts'][question_id] += 1

            data['type'] = 1

        except Exception as e:
            logger.exception(f'error in get_feedback_charts_1 - {e}')

        finally:
            session.close()
            return data

    def get_feedback_graphs_1(self, store_id, from_date, to_date):
        try:
            data = {'type':0, 'data':{}}
            session = self.Session()
            results = session.query(FeedbackAnswers)\
                    .filter(FeedbackAnswers.store_id==store_id)\
                    .filter(FeedbackAnswers.timestamp>=from_date)\
                    .filter(FeedbackAnswers.timestamp<=to_date)\
                    .all()
            
            print(len(results), from_date, to_date)
            for result in results:
                date_str = str(result.timestamp.date())

                if date_str not in data['data']:
                    data['data'][date_str] = {'average_ratings':0, 'total_count_ratings':0, 'total_rating':0}

                data['data'][date_str]['total_rating'] += 1
                data['data'][date_str]['total_count_ratings'] += result.rating_id

            for key, val in data['data'].items():
                val['average_ratings'] = val['total_count_ratings']/val['total_rating']

            data['type'] = 1

            print(data)
        except Exception as e:
            logger.exception(f'error in get_feedback_graphs_1 - {e}')

        finally:
            session.close()
            return data

    def check_settings_update(self, camera_ids):
        session = self.Session()
        update_flag = False
        try:
            camera_results = session.query(Camera).filter(Camera.is_updated==True).all()
            if camera_results:
                update_flag = True

            if not update_flag:
                zone_results = session.query(Zone).filter(Zone.is_updated==True).all()
                if zone_results:
                    update_flag = True

        except Exception as e:
            logger.exception(f'error in check_settings_update - {e}')

        finally:
            session.close()
            return update_flag

    def get_settings_update(self, camera_ids):
        session = self.Session()
        flag = False
        add_cameras = []
        edit_cameras = []
        delete_cameras = []

        add_zones = []
        edit_zones = []
        delete_zones = []

        try:
            camera_results = session.query(Camera).filter(Camera.is_updated==True).all()
            for camera_result in camera_results:
                print('camera_result', camera_result.camera_id)

                if camera_result.create_datetime==camera_result.last_updated_datetime:
                    add_cameras.append({
                            'camera_id':camera_result.camera_id,
                            'camera_name':camera_result.camera_name,
                            'src':camera_result.rtsp_link,
                            'detect_people': True,
                        })

                elif camera_result.create_datetime<=camera_result.last_updated_datetime:
                    if not camera_result.delete_status:
                        edit_cameras.append({
                                'camera_id':camera_result.camera_id,
                                'camera_name':camera_result.camera_name,
                                'src':camera_result.rtsp_link,
                                'detect_people': True,
                            })

                    else:
                        delete_cameras.append({
                                'camera_id':camera_result.camera_id,
                                'camera_name':camera_result.camera_name,
                                'src':camera_result.rtsp_link,
                                'detect_people': True,                            
                            })

            zone_results = session.query(Zone, ZoneCategory)\
                .join(ZoneCategory, ZoneCategory.zone_category_id==Zone.zone_category_id)\
                .filter(Zone.is_updated==True)\
                .all()

            for zone_result in zone_results:
                if zone_result.Zone.create_datetime==zone_result.Zone.last_updated_datetime:
                    add_zones.append({
                        "camera_id":zone_result.Zone.camera_id,
                        "zone_category_name":zone_result.ZoneCategory.zone_name,
                        "zone_id":zone_result.Zone.zone_id,
                        "zone_name":zone_result.Zone.zone_name,
                        "roi":zone_result.Zone.roi,
                        "dwell_zone_minimum_time_threshold":zone_result.Zone.dwell_zone_minimum_time_threshold,
                        "dwell_zone_person_type":zone_result.Zone.dwell_zone_person_type,
                        "footfall_zone_people_counter_line":zone_result.Zone.footfall_zone_people_counter_line,
                        "footfall_zone_point_for_count":zone_result.Zone.footfall_zone_point_for_count,
                        "footfall_zone_detect_gender":zone_result.Zone.footfall_zone_detect_gender,
                        "footfall_zone_detect_age":zone_result.Zone.footfall_zone_detect_age,
                        })

                elif zone_result.Zone.create_datetime<=zone_result.Zone.last_updated_datetime:
                    if not zone_result.Zone.delete_status:
                        edit_zones.append({
                            "camera_id":zone_result.Zone.camera_id,
                            "zone_category_name":zone_result.ZoneCategory.zone_name,
                            "zone_id":zone_result.Zone.zone_id,
                            "zone_name":zone_result.Zone.zone_name,
                            "roi":zone_result.Zone.roi,
                            "dwell_zone_minimum_time_threshold":zone_result.Zone.dwell_zone_minimum_time_threshold,
                            "dwell_zone_person_type":zone_result.Zone.dwell_zone_person_type,
                            "footfall_zone_people_counter_line":zone_result.Zone.footfall_zone_people_counter_line,
                            "footfall_zone_point_for_count":zone_result.Zone.footfall_zone_point_for_count,
                            "footfall_zone_detect_gender":zone_result.Zone.footfall_zone_detect_gender,
                            "footfall_zone_detect_age":zone_result.Zone.footfall_zone_detect_age,                            
                            })

                    else:
                        delete_zones.append({
                            "camera_id":zone_result.Zone.camera_id,
                            "zone_category_name":zone_result.ZoneCategory.zone_name,
                            "zone_id":zone_result.Zone.zone_id,
                            })
            
            flag = True

        except Exception as e:
            print('error', e)
            logger.exception(f'error in get_settings_update - {e}')

        finally:
            session.close()
            print('add_cameras,', add_cameras,)
            print('add_zones', add_zones)

            print('edit_cameras,', edit_cameras,)
            print('edit_zones', edit_zones,)
            
            print('delete_cameras,',delete_cameras,)
            print('delete_zones', delete_zones)

            return flag, {'add_cameras':add_cameras, 'edit_cameras':edit_cameras, 'delete_cameras':delete_cameras, 'add_zones':add_zones, 'edit_zones':edit_zones, 'delete_zones':delete_zones}


    def update_system_settings(self, table_name, camera_id, zone_id):

        session = self.Session()
        update_flag = False
        try:
            if table_name == 'camera' and camera_id:
                camera_result = session.query(Camera).get(camera_id)
                if camera_result:
                    camera_result.is_updated = False
                    session.commit()
                    update_flag = True

            elif table_name == 'zone' and zone_id:
                zone_result = session.query(Zone).get(zone_id)
                if zone_result:
                    zone_result.is_updated = False
                    session.commit()
                    update_flag = True

        except Exception as e:
            logger.exception(f'error in update_system_settings - {e}')

        finally:
            session.close()
            return update_flag

    def get_dwell_zone_category(self, store_id):
        session = self.Session()
        data = []
        try:
            result = session.query(DwellZoneCategory).all()
            for row in result:
                #row = row.__dict__
                #if '_sa_instance_state' in row:
                #    del row['_sa_instance_state']
                #data.append(row)
                data.append({'zone_id':row.id, 'zone_name':row.name})

        except Exception as e:
            logger.exception(f'error in get_dwell_zone_category - {e}')

        finally:
            session.close()
            return data

    def get_store_details_by_user_id(self, user_id):
        session = self.Session()
        data = []

        try:

            current_user_role_data = session.query(UserRoleMapping).filter(UserRoleMapping.user_id==user_id).first()
            current_user_role_id = current_user_role_data.role_id

            access_data = session.query(Access).filter(Access.role_id==current_user_role_id).all()
            for access_datum in access_data:
                if access_datum.store_id not in data:
                    data.append(access_datum.store_id)

        except Exception as e:
            logger.exception(f"Failed to get_store_details_by_user_id {user_id, e}")

        finally:
            session.close()
            return data

    def get_raw_access_levels(self):
        session = self.Session()
        data = {}

        try:

            access_level_data = session.query(AccessLevel).all()
            for access_level_datum in access_level_data:
                data[access_level_datum.access_level_id] = access_level_datum.access_level_name

        except Exception as e:
            logger.exception(f"Failed to get_raw_access_levels {e}")

        finally:
            session.close()
            return data
        
        
    ############    Face Recognition    ############
    def register_user(self, name, employee_id, mobile_no, email, store_id):
        session = self.Session()
        try:
            all_users = session.query(RegisteredUsers) \
                .filter(RegisteredUsers.delete_status == 0) \
                .filter(RegisteredUsers.store_id == store_id)

            # Check employee id is in db
            has_employee_id = all_users.filter(RegisteredUsers.employee_id.ilike(employee_id)).all()
            if has_employee_id:
                return False, {'status': 0, 'message': 'Employee id is already registered'}

            user = RegisteredUsers(name=name, employee_id=employee_id, mobile=mobile_no, email=email, store_id=store_id, 
                created_time=datetime.datetime.now(), last_updated_time=datetime.datetime.now())
            session.add(user)
            session.commit()
            register_id = user.register_id

            return True, {'status': 1, 'message': 'User added', 'user_id': register_id}
        except Exception as e:
            logger.exception(f"Failed to register user for FR:{e}")
            session.rollback()
            session.close()
            return False, {'status': 0, 'message': 'Failed to register user'}
        
    def add_user_images(self, register_id, image_paths):
        session = self.Session()
        try:
            for path in image_paths:
                image = RegisteredImages(register_id=register_id, image_path=path)
                session.add(image)
            session.commit()

            flag = self.register_embeddings(register_id)

            if flag:
                user_result = session.query(RegisteredUsers).get(register_id)
                user_result.created_time = datetime.datetime.now()
                user_result.last_updated_time = datetime.datetime.now()
                session.commit()
                
            else:
                session.rollback()
                session.close()
                return False, {'status': 0, 'message': 'Failed to register embeddings'}

            return True, {'status': 1, 'message': 'Succesfull'}
        except Exception as e:
            logger.exception(f'Failed to add images to db:{e}')
            return False, {'status': 0, 'message': 'Failed  to add images in db'}

    def register_embeddings(self, register_id, img_paths=None):
        session = self.Session()
        try:
            user_result = session.query(RegisteredUsers).get(register_id)

            if not img_paths:
                user_images = session.query(RegisteredImages.image_path) \
                    .filter(RegisteredImages.register_id == register_id).all()
                image_paths = [user_images[i][0] for i in range(len(user_images))]

            else:
                image_paths = img_paths
            
            face_embeddings = rf.register_faces(f'./data/reg_images/{user_result.employee_id}/', image_paths)

            # face_embeddings = {0: [], 1: [], 2: []}
            # for key in face_embeddings:
            #     face_embeddings[key] = np.random.rand(512)

            for key, value in face_embeddings.items():
                column_names = [f'vector{i}' for i in range(512)]
                column_string = ', '.join(column_names)
                value_placeholders = ', '.join(f':{name}' for name in column_names)

                insert_sql = text(f"""
                    INSERT INTO embeddings (embedding_class, register_id, {column_string})
                    VALUES (:embedding_class, :register_id, {value_placeholders})
                """)

                # Build the parameter dict
                params = {
                    'embedding_class': key,
                    'register_id': register_id,
                }
                params.update({f'vector{i}': float(value[i]) for i in range(512)})

                session.execute(insert_sql, params)

            # user_result.created_time = datetime.datetime.now()
            # user_result.last_updated_time = datetime.datetime.now()
            # user_result.blacklist = blacklist
            session.commit()
            session.close()

            # self.set_register_changes(register_id)
            return True
        except Exception as e:
            logger.exception('Error in registering embeddings')
            session.rollback()
            session.close()
            return False
        
    def get_registered_users(self, page_no, page_limit, store_id):
        session = self.Session()
        starting = page_no * page_limit  # 0*25   = 0, 1*25 = 25, 2* 25= 50
        user_details = []
        count = 0
        try:
            result = session.query(RegisteredUsers) \
                .filter(RegisteredUsers.delete_status == 0) \
                .filter(RegisteredUsers.store_id == store_id)

            count = result.count()
            result = result.order_by(RegisteredUsers.created_time.desc()).limit(page_limit).offset(starting)

            session.close()

            for user in result:
                register_id = user.register_id

                details = {}
                if register_id not in user_details:
                    details = {'register_id': user.register_id, 'employee_id': user.employee_id, 'name': user.name,
                               'mobile': user.mobile, 'email': user.email, 'images': [], 'blacklist': user.blacklist}

                image_result = session.query(RegisteredImages).filter(RegisteredImages.register_id == register_id)
                for image in image_result:
                    details['images'].append(f'./data/reg_images/{user.employee_id}/{image.image_path}')
                user_details.append(details)

            return user_details, count
        
        except Exception as e:
            logger.exception(f"Failed to get registered users: {e}")
            session.rollback()
        
        finally:
            session.close()
            return user_details, count

    def get_registered_user(self, register_id):
        session = self.Session()
        try:
            result = session.query(RegisteredUsers).get(register_id)
            result = result.__dict__
            del result['_sa_instance_state']
            session.close()
            return True, result
        except Exception as e:
            logger.exception(f"Failed to get registered user: {e}")
            session.rollback()
        
        session.close()
        return False, {}

    def edit_registered_user(self, register_id, employee_id, name, mobile, email):
        session = self.Session()
        try:
            result = session.query(RegisteredUsers).get(register_id)
            result.employee_id = employee_id
            result.mobile = mobile
            result.email = email
            result.name = name
            result.last_updated_time = datetime.datetime.now()
            session.commit()

            return True, {'status': 1, 'message': 'User details updated successfully'}
        
        except Exception as e:
            logger.exception(f"Failed to edit registered user: {e}")
            session.rollback()
            return False, {'status': 0, 'message': 'Failed to update user details'}
        
        finally:
            session.close()

    def edit_registered_user_images(self, register_id, new_image_paths):
        session = self.Session()
        try:
            # Add new images
            for path in new_image_paths:
                image = RegisteredImages(register_id=register_id, image_path=path)
                session.add(image)
            session.commit()
            
            flag = self.register_embeddings(register_id, new_image_paths)

            if flag:
                user_result = session.query(RegisteredUsers).get(register_id)
                user_result.last_updated_time = datetime.datetime.now()
                session.commit()
                
            else:
                session.rollback()
                session.close()
                return False, {'status': 0, 'message': 'Failed to register edited embeddings'}

            return True, {'status': 1, 'message': 'Succesfull'}
        except Exception as e:
            logger.exception(f'Failed to add images to db:{e}')
            return False, {'status': 0, 'message': 'Failed  to edit images in db'}

    def delete_registered_user(self, register_id):
        session = self.Session()

        flag = False
        try:
            result = session.query(RegisteredUsers).get(register_id)
            result.delete_status = 1
            result.last_updated_time = datetime.datetime.now()
            session.commit()
            session.close()

            flag = True
        except Exception as e:
            logger.exception('Failed to delete user')
            session.rollback()
            
        finally:
            session.close()
            return flag
        
    def get_register_changes(self, timestamp, store_id):
        session = self.Session()
        new_data = {}
        edit_data = {}
        deleted_ids = []
        flag = False
        try:
            # Filter users greater than given timestamp
            result = session.query(RegisteredUsers, Embeddings) \
                .filter(RegisteredUsers.last_updated_time >= timestamp) \
                .filter(Embeddings.register_id == RegisteredUsers.register_id) \
                .filter(RegisteredUsers.store_id == store_id)


            for row in result:
                register_id = row[0].register_id
                delete_status = row[0].delete_status

                if delete_status:
                    deleted_ids.append(row[0].employee_id)
                    continue

                if row[0].created_time >= timestamp:
                    if register_id not in new_data:

                        new_data[register_id] = {'employee_id': row[0].employee_id, 'name': row[0].name, 'mobile': row[0].mobile,
                            'email': row[0].email, 'embeddings': {}, 'blacklist': row[0].blacklist}

                    embedding_result = row[1].__dict__
                    embeddings = np.zeros(512)
                    for i in range(len(embeddings)):
                        embeddings[i] = embedding_result[f'vector{i}']

                    embedding_class = row[1].embedding_class
                    new_data[register_id]['embeddings'][embedding_class] = embeddings.tolist()
                else:
                    if register_id not in edit_data:
                        edit_data[register_id] = {'employee_id': row[0].employee_id, 'name': row[0].name, 'mobile': row[0].mobile,
                            'email': row[0].email, 'embeddings': {}, 'blacklist': row[0].blacklist}

                    embedding_result = row[1].__dict__
                    embeddings = np.zeros(512)
                    for i in range(len(embeddings)):
                        embeddings[i] = embedding_result[f'vector{i}']

                    embedding_class = row[1].embedding_class
                    edit_data[register_id]['embeddings'][embedding_class] = embeddings.tolist()

                flag = True
                
        except Exception as e:
            logger.exception(f'Error in get_register_changes - {e}')
            session.rollback()
        
        finally:
            session.close()
            deleted_ids = list(set(deleted_ids))
            return flag, new_data, edit_data, deleted_ids


##### for testing purposes only #####

    def check_user(self, username, password):
            session = self.Session()

            user_id = -1
            try:
                result = session.query(User).filter(User.username == username).first()
                result_dict = result.__dict__
                if result_dict['username'] == username and sha256_crypt.verify(password, result_dict['password']):
                    user_id = result_dict["user_id"]

            except Exception as e:
                traceback.print_exc()
                session.rollback()
            finally:
                session.close()

            return user_id
    
    def add_user(self, username, password):
        session = self.Session()
        try:
            hash = sha256_crypt.hash(password)
            user = User(username=username, password=hash)
            session.add(user)
            session.commit()
            session.close()
            return True, {'type': 1, 'msg': 'Admin added to database'}
        except Exception as e:
            session.rollback()
            session.close()
            return False, {'type': 0, 'msg': 'User already exists'}
        except Exception as e:
            return False, {'type': 0, 'msg': 'Error adding user'}
