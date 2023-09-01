import logging
import os
from sqlalchemy.orm import sessionmaker, scoped_session
import datetime
from sqlalchemy import func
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
            if int(organization_id)==0:
                result = session.query(Stores.id,Stores.name).all()

            else:
                result = session.query(Stores.id,Stores.name).filter(Stores.organization_id == organization_id).all()

            for id,name in result:
                data.append({"label":name,"value":id})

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

if __name__ == "__main__":
    db = Database()
    print(db.manned_log_table("2023-06-01","2023-06-07",401))