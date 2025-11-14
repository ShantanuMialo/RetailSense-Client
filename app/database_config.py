import time
import logging
import numpy as np
import os
import uuid
import json
import base64
from dateutil.parser import parse as timestamp_parse
from typing import Optional
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.exc import SQLAlchemyError
import datetime
from sqlalchemy import func, text
from database_init import *
from passlib.hash import sha256_crypt
import datetime
import traceback
from PIL import Image, ImageDraw
import pandas as pd
from storage import Storage
# import register_face as rf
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
            org = Organizations(name=name, created_by=created_by, organization_key=uuid.uuid4())
            session.add(org)
            session.commit()
            session.refresh(org)
            return org.id, str(org.organization_key)
        except Exception as e:
            logger.exception('Failed to create organization')
            session.rollback()
            return None, None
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
            store = Stores(name=name, organization_id=organization_id, created_by=created_by, store_key=uuid.uuid4())
            session.add(store)
            session.commit()
            session.refresh(store)
            return store.id, str(store.store_key)
        except Exception as e:
            logger.exception('Failed to create store')
            session.rollback()
            return None, None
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
            device = Devices(name=name, ip_address=ip_address, store_id=store_id, status=status, created_by=created_by, device_key=uuid.uuid4())
            session.add(device)
            session.commit()
            session.refresh(device)
            return device.id, str(device.device_key)
        
        except Exception as e:
            logger.exception('Failed to create device')
            session.rollback()
            return None, None
        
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


    def get_camera_config(self, organization_key, store_key, device_key):
        session = self.Session()
        try:
            # validate organization
            org = session.query(Organizations).filter_by(
                organization_key=organization_key,
                is_deleted=False
            ).first()
            if not org:
                return None

            # validate store belonging to organization
            store = session.query(Stores).filter_by(
                store_key=store_key,
                organization_id=org.id,
                is_deleted=False
            ).first()
            if not store:
                return None

            # validate device belonging to store
            device = session.query(Devices).filter_by(
                device_key=device_key,
                store_id=store.id,
                is_deleted=False
            ).first()
            if not device:
                return None

            # fetch cameras that are related to this device only (device_id == device.id)
            cameras = session.query(Camera).filter_by(
                store_id=store.id,
                device_id=device.id,
                is_deleted=False
            ).all()
            result = []
            for cam in cameras:
                cam_dict = {
                    'camera_id': cam.id,
                    'camera_name': cam.name,
                    'src': cam.rtsp_url,
                    'is_file': False,
                    'gstreamer_flag': False,
                    'encoder': 'h264',
                    'zones': []
                }

                zones = session.query(Zone).filter_by(
                    camera_id=cam.id,
                    is_deleted=False
                ).all()

                for zone in zones:
                    # zone.roi is stored as a string (e.g. "[0,0,740,1080]") — try to parse JSON, fallback to comma-split
                    roi_list = []
                    if zone.roi:
                        try:
                            roi_list = [int(x.strip()) for x in zone.roi.split(',') if x.strip() != '']
                        except Exception:
                            logger.warning(f"Invalid ROI format for zone_id {zone.id}: {zone.roi}")
                            roi_list = []

                    zone_dict = {
                        'zone_id': zone.id,
                        'zone_name': zone.name,
                        'roi': roi_list,
                        'behaviours': []
                    }

                    assignments = session.query(ZoneBehaviourAssignment).filter_by(
                        zone_id=zone.id,
                        is_deleted=False
                    ).all()

                    for assign in assignments:
                        behaviour = session.query(ZoneBehaviours).filter_by(
                            id=assign.behaviour_id
                        ).first()
                        if behaviour:
                            # assign.config is JSONB — it may be dict or JSON string; normalize to dict
                            meta = {}
                            if assign.config:
                                if isinstance(assign.config, str):
                                    try:
                                        meta = json.loads(assign.config)
                                    except Exception:
                                        meta = {}
                                elif isinstance(assign.config, dict):
                                    meta = assign.config
                                else:
                                    meta = {}

                            zone_dict['behaviours'].append({
                                'behaviour_id': behaviour.id,
                                'behaviour_code': behaviour.code,
                                'meta_data': meta
                            })

                    cam_dict['zones'].append(zone_dict)

                result.append(cam_dict)

            return result

        except Exception as e:
            logger.exception('Failed to get camera config')
            session.rollback()
            return None
        finally:
            session.close()
            
    def authorize_device(self, device_key: str) -> Optional[dict]:
        """
        Verify device_key in `device` table.
        Returns dict with device details (e.g., {'id': <device_id>, 'store_id': <store_id>}) if valid and active,
        otherwise returns None.
        """
        session = self.Session()
        try:
            device = session.query(Devices).filter(Devices.device_key == device_key, Devices.is_deleted == False).one_or_none()
            if device:
                return {"device_id": device.id, "store_id": device.store_id}
            return None
        except SQLAlchemyError as e:
            logger.exception("DB error in authorize_device")
            return None
        finally:
            session.close()
            
            
    def add_event(self, store_id:int, payload: dict) -> Optional[int]:
        """
        Insert event into Events table.
        payload keys accepted:
        zone_id, camera_id, behaviour_id, track_id, event_type, event_timestamp (ISO or epoch),
        image (base64 or filename), metadata_json (dict)
        Returns inserted event.id or None on failure.
        """
        session = self.Session()
        try:
            event = Events()
            event.store_id = store_id
            event.zone_id = payload.get("zone_id")
            event.camera_id = payload.get("camera_id")
            event.behaviour_id = payload.get("behaviour_id")
            event.track_id = payload.get("track_id")
            
            behaviour_code = payload.get("behaviour_code")
            behaviour_name = session.query(ZoneBehaviours.name).filter(ZoneBehaviours.code == behaviour_code).scalar()
            event.event_type = behaviour_name
            image_name = payload.get("image")
            event.image_path = os.path.join("./data/img", image_name)
            

            ts = payload.get("event_timestamp")
            if ts:
                try:
                    # try parsing as ISO format first
                    dt = timestamp_parse(ts)
                    date = dt.date()
                    time = dt.time()
                    event.event_date = date
                    event.event_time = time
                except Exception:
                    logger.debug("Could not parse timestamp; leaving defaults")

            # metadata
            event.event_metadata = payload.get("metadata_json") or {}

            # leave nullable columns as None per your request
            session.add(event)
            session.commit()
            return True
        except SQLAlchemyError:
            logger.exception("DB error in add_event")
            session.rollback()
            return False
        except Exception:
            logger.exception("Unexpected error in add_event")
            session.rollback()
            return False
        finally:
            session.close()
            
    def _save_image_from_payload(self, img, name) -> Optional[str]:
        """
        Save image sent by device.
        - If the payload is a base64 string, decode it and save using the filename from the device's path.
        - If the payload is already a filename or relative path, just return normalized path in IMAGE_DIR.
        Returns the stored path (e.g. './data/img/abc.jpg') or None on failure.
        """
        if not img:
            return False

        # Extract filename if it's a path (e.g. './data/img/abc.jpg' or '/home/pi/images/abc.jpg')
        filename = os.path.basename(name)
        save_path = os.path.join("./data/img", filename)

        try:
            # Handle possible "data:image/png;base64," prefix
            if img.startswith("data:"):
                img = img.split(",", 1)[1]
            img_bytes = base64.b64decode(img)
            with open(save_path, "wb") as f:
                f.write(img_bytes)
            return True
        except Exception as e:
            logger.warning(f"Failed to decode/save image {filename}: {e}")
            return False

