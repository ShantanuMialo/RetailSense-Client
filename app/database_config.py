import logging
import os
from sqlalchemy.orm import sessionmaker, scoped_session
from database_init import *


os.makedirs('data', exist_ok=True)
os.makedirs('data/logs/', exist_ok=True)
os.makedirs('data/img/', exist_ok=True)

from logging.handlers import RotatingFileHandler
logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/dbfunc.log', maxBytes=50 * 1024 * 1024, backupCount=4)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)


class Database:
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
    
    def add_dwell_log(self, camera_id, zone_id, track_id, start_times, end_times, duration, person_type, timestamp):
        session = self.Session()               
        try:                                       
            log = DwellZoneLogs(camera_id=camera_id,
                                zone_id=zone_id,
                       track_id=track_id,
                       start_times=start_times,
                       end_times=end_times,
                       duration=duration,
                       person_type=person_type,
                       timestamp=timestamp)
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