import logging
import numpy as np
import os
from sqlalchemy.orm import sessionmaker, scoped_session
import datetime
from sqlalchemy import func
from database_init import *
from passlib.hash import sha256_crypt
import datetime
import traceback
from PIL import Image, ImageDraw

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
        
    def get_entry_occupancy_count(self,store_id):
        session = self.Session()
        date = datetime.date.today()
        Entry_count = 0
        Exit_count = 0

        result = session.query(FootfallZoneLogs.direction,func.count(FootfallZoneLogs.log_id).label('Count')) \
                        .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                        .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date,Zone.store_id == store_id) \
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
    
    def footfall_hourly_count(self,date,store_id):
        session = self.Session()
        date = datetime.datetime.strptime(date,"%Y-%m-%d").date()
        data = {}
        try:
            result = session.query(func.extract('hour',FootfallZoneLogs.timestamp).label('h'),FootfallZoneLogs.gender,func.count(FootfallZoneLogs.log_id).label('count')) \
                            .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                            .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date,Zone.store_id == store_id,FootfallZoneLogs.direction == 0) \
                            .group_by(func.extract('hour', FootfallZoneLogs.timestamp)) \
                            .group_by(FootfallZoneLogs.gender) \
                            .order_by('h').all()
            
            result_0 = session.query(func.cast(FootfallZoneLogs.timestamp,Time).label('Time'),FootfallZoneLogs.direction) \
                            .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                            .filter(func.cast(FootfallZoneLogs.timestamp,Date) == date,Zone.store_id == store_id) \
                            .order_by('Time').all()
            
            first_entry_record = None
            last_exit_record = None

            for time, direction in result_0:
                if direction == 0 and first_entry_record is None:
                    first_entry_record = (str(time), direction)
                elif direction == 1:
                    last_exit_record = (str(time), direction)

            
            for hour, gender, count in result:
                hour = int(hour)
                gender_label = "female" if gender == 0 else "male"
    
                if hour not in data:
                    data[hour] = {"female": 0, "male": 0,"total":0}
    
                data[hour][gender_label] += count
                data[hour]["total"] += count
            for hour in range(24):
                if hour not in data:
                    data[hour] = {"female": 0, "male": 0, "total":0}

            sorted_data = {i:data[i] for i in sorted(list(data.keys()))}

        except Exception as e:
            logger.exception(f"Failed to get hourly footfall data")
            session.rollback()

        finally:
            session.close()
            return sorted_data,first_entry_record[0],last_exit_record[0]

    def get_demographics_gender_data(self,from_date,to_date,store_id):
        session = self.Session()
        from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        data = {}

        try:
            result = session.query(FootfallZoneLogs.gender,func.count(FootfallZoneLogs.log_id).label('Count')) \
                            .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                            .filter(FootfallZoneLogs.timestamp.between(from_date,to_date),Zone.store_id == store_id,FootfallZoneLogs.direction == 0) \
                            .group_by(FootfallZoneLogs.gender).all()
            
            for gender,count in result:
                if gender == 0:
                    data["female"] = count
                if gender == 1:
                    data["male"] = count

        except Exception as e:
            logger.exception(f"Failed to get gender demographics data, {e}")
            session.rollback()

        finally:
            session.close()
            return data

    def get_demographics_age_data(self,from_date,to_date,store_id):
        session = self.Session()
        from_date = datetime.datetime.strptime(from_date,"%Y-%m-%d")
        to_date = datetime.datetime.strptime(to_date,"%Y-%m-%d")
        to_date = datetime.datetime.combine(to_date,datetime.time(23,59,59))
        age_groups = [0,13,17,24,34,44,54,64,120]
        data = {}

        try:
            for ix,age in enumerate(age_groups):

                from_age = age_groups[ix]+1
                to_age = age_groups[ix+1]
            
                result = session.query(FootfallZoneLogs.gender,FootfallZoneLogs.age,func.count(FootfallZoneLogs.log_id).label('Count')) \
                                .join(Zone,Zone.zone_id == FootfallZoneLogs.zone_id) \
                                .filter(FootfallZoneLogs.timestamp.between(from_date,to_date),FootfallZoneLogs.age.between(from_age,to_age),Zone.store_id == store_id,FootfallZoneLogs.direction == 0) \
                                .group_by(FootfallZoneLogs.gender) \
                                .group_by(FootfallZoneLogs.age) \
                                .all()
                
                data[f'{from_age}-{to_age}'] = {'total':0,'female':0,'male':0}
                for gender,age,count in result:
                    data[f'{from_age}-{to_age}']['total'] += count
                    if gender == 0:
                        data[f'{from_age}-{to_age}']['female'] += count
                    if gender == 1:
                        data[f'{from_age}-{to_age}']['male'] += count

        except Exception as e:
            logger.exception(f"Failed to get age demographics data, {e}")
            session.rollback()

        finally:
            session.close()
            return data

    def add_footfall_log(self, camera_id, zone_id, track_id, age, gender, direction, person_distance, person_type, timestamp, image_path, image):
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
                       image = image)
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
            print(username, password)
            result = session.query(User).filter(User.username == username).first()
            result_dict = result.__dict__
            if result_dict['username'] == username and sha256_crypt.verify(password, result_dict['password']):
                user_id = result_dict["user_id"]
                session_time = result_dict["session_time"]
                response = {'user_id':user_id, 'session_time':session_time}

                result.last_login = datetime.datetime.now()
                session.commit()
        except Exception as e:
            traceback.print_exc()
            session.rollback()
            logging.exception('Failed to get user details')
            print("excepion", e)
        finally:
            session.close()
        return response

    def get_cameras(self, store_id:int):
        session = self.Session()
        data = []
        try:
            results = session.query(Camera, Devices, Stores)\
                .join(Devices, Devices.id==Camera.device_id)\
                .join(Stores, Stores.id==Devices.store_id)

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

    def delete_zone(self, zone_id):
        session = self.Session()
        flag = False
        try:
            zone_data = session.query(Zone).get(zone_id)
            if zone_data:
                zone_data.delete_status = True
                zone_data.is_updated = True
                session.commit()
                flag = True

        except Exception as e:
            logger.exception(f'error in delete_zone - {e}')
            session.rollback()

        finally:
            session.close()
            return flag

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
            print('current_user_role_id', current_user_role_id)

            if organization_id:
                access_data = session.query(Access)\
                    .filter(Access.role_id==current_user_role_id)\
                    .filter(Access.store_id==store_id)\
                    .first()
            else:
                access_data = session.query(Access)\
                    .filter(Access.store_id==store_id)\
                    .first()

            print('access_data', access_data)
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
            print('current_user_role_id', current_user_role_id)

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

            print('access_data', access_data)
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
            print('current_user_role_id', current_user_role_id)

            access_data = session.query(Access).filter(Access.role_id==current_user_role_id)
            org_data = access_data.first()
            print('org_data', org_data.organization_id)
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

            print(access_data)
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
                print('??', organization_id, store_ids)
                for store_id in store_ids:
                    if session.query(Access).filter(Access.store_id==store_id).first():
                        if not session.query(Access).filter(Access.organization_id==organization_id).filter(Access.store_id==store_id).first():
                            print('false for ', store_id)
                            flag = False
                            break
                    else:
                        new_store_ids.append(store_id)

            else:
                for store_id in store_ids:
                    if session.query(Access).filter(Access.store_id==store_id).filter(Access.role_id==role_id).first():
                        if not session.query(Access).filter(Access.organization_id==organization_id).filter(Access.store_id==store_id).filter(Access.role_id==role_id).first():
                            print('false for ', store_id)
                            flag = False
                            break
                    else:
                        new_store_ids.append(store_id)


        except Exception as e:
            logger.exception(f'Error in check_stores_and_org - {e}')
        finally:
            session.close()
            print('check_stores_and_org', flag)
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
            print('get_users, role_ids', role_ids)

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

            print('access_data', access_data[0])
            access_level = access_data[0]

            access_level_data = session.query(AccessLevel).filter(AccessLevel.access_level_id.in_(access_level))\
                .filter(AccessLevel.access_level_name==query_access_level)\
                .all()

            print('access_level_data', access_level_data)

            if access_level_data:
                flag = True

        except Exception as e:
            print(e)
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
            for key, value in normalized_grid_counts.items():
                center_x, center_y = key
                output.append({
                    "x": center_x,
                    "y": center_y,
                    "value": value
                })
            
            session.close()           
            return flag, output

        except Exception as e:
            logger.exception(f"failed to generate heat map,{e}")
            flag = False
            return flag, {}


if __name__ == "__main__":
    db = Database()
    print(db.footfall_hourly_count("2023-06-01",1))
