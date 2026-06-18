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
from sqlalchemy import func, text, cast, Float, and_, or_, distinct
from sqlalchemy.types import Date, Time, DateTime
from collections import defaultdict
from dateutil.parser import parse as dateutil_parse

from database_init import *
from passlib.hash import sha256_crypt
import traceback
from PIL import Image, ImageDraw
import pandas as pd
from storage import Storage
# import register_face as rf
storage = Storage()

image_util = storage.storage_class()

logger = logging.getLogger(__name__)

class Database:
    def __init__(self):
        session = sessionmaker(bind=engine)
        self.Session = scoped_session(session)

    # def authorize_device(self, device_key):
    #     session = self.Session()
        
    #     try:
    #         result = session.query(Devices).filter(Devices.device_key == device_key).first()
    #         store_id = result.store_id
    #     except:
    #         logger.exception("Failed authorising device")
    #         store_id = None
            
    #     session.close()
    #     return store_id
    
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

    def get_all_stores_dict(self):
        session = self.Session()
        try:
            stores = session.query(Stores).filter_by(is_deleted=False).all()

            return [
                {c.name: getattr(store, c.name) for c in Stores.__table__.columns}
                for store in stores
            ]
        
        except Exception as e:
            logger.exception(f"error in get_all_stores_dict - {e}")
            return []
        
        finally:
            session.close()

    def get_stores_by_organization_id(self, organization_id):
        session = self.Session()
        try:
            stores = session.query(Stores).filter(
                Stores.organization_id == organization_id,
                Stores.is_deleted == False
            ).all()
            return [
                {c.name: getattr(store, c.name) for c in Stores.__table__.columns}
                for store in stores
            ]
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

    def get_zones_by_store_id(self, store_id):
        session = self.Session()
        try:
            zones = session.query(Zone)\
                .join(Camera, Zone.camera_id == Camera.id)\
                .filter(
                    Camera.store_id == store_id,
                    # Camera.is_deleted == False,
                    Zone.is_deleted == False,
                )\
                .all()
            return [
                {c.name: getattr(zone, c.name) for c in Zone.__table__.columns}
                for zone in zones
            ]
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
        except Exception as e:
            logger.exception(f"get_camera error - {e}")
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

    def get_footfall_zones(self, store_id, camera_id=None):
        """
        Get all footfall zones (zones with behaviour_id = 1) for a given store.
        Optionally filter by camera_id.
        
        Returns formatted zone data with camera info, features, and other metadata.
        """
        session = self.Session()
        try:
            # Query zones for the store with footfall behaviour (behaviour_id = 1)
            query = session.query(Zone, Camera, ZoneBehaviourAssignment, ZoneBehaviours).join(
                Camera, Zone.camera_id == Camera.id
            ).outerjoin(
                ZoneBehaviourAssignment, and_(
                    Zone.id == ZoneBehaviourAssignment.zone_id,
                    ZoneBehaviourAssignment.is_deleted == False
                )
            ).outerjoin(
                ZoneBehaviours, ZoneBehaviourAssignment.behaviour_id == ZoneBehaviours.id
            ).filter(
                Camera.store_id == store_id,
                Zone.is_deleted == False,
                # Camera.is_deleted == False,
                ZoneBehaviourAssignment.behaviour_id == 1  # Filter for footfall zones (behaviour_id = 1)
            )
            
            # Filter by camera_id if provided
            if camera_id:
                query = query.filter(Zone.camera_id == camera_id)
            
            results = query.all()
            
            # Format the response data
            formatted_data = []
            for zone, camera, zba, behaviour in results:
                # Get features/tags for this zone
                zone_tags = []
                zone_tag_names = []
                tag_assignments = session.query(ZoneTagAssignment).filter(
                    ZoneTagAssignment.zone_id == zone.id,
                    ZoneTagAssignment.is_deleted == False
                ).all()
                for tag_assn in tag_assignments:
                    tag = session.query(ZoneTags).filter(ZoneTags.id == tag_assn.tag_id).first()
                    if tag:
                        zone_tags.append(str(tag.id))
                        zone_tag_names.append(tag.name)
                
                zone_data = {
                    'camera_id': camera.id if camera else None,
                    'camera_name': camera.name if camera else None,
                    'features_ids': zone_tags,
                    'features_names': zone_tag_names,
                    'roi': zone.roi,
                    'zone_category_id': behaviour.id if behaviour else 1,
                    'zone_category_name': 'footfall_zone' if behaviour and behaviour.id == 1 else (behaviour.name if behaviour else 'footfall_zone'),
                    'zone_id': zone.id,
                    'zone_name': zone.name
                }
                formatted_data.append(zone_data)
            
            logger.info(f"Found {len(formatted_data)} footfall zones for store_id={store_id}, camera_id={camera_id}")
            return formatted_data
        except Exception as e:
            logger.exception(f'Failed to get footfall zones: {e}')
            return []
        finally:
            session.close()

    def get_dwell_zones(self, store_id, camera_id=None):
        """
        Get all dwell zones (zones with behaviour_id = 2) for a given store.
        Optionally filter by camera_id.
        
        Returns formatted zone data with camera info, features, and other metadata.
        """
        session = self.Session()
        try:
            # Query zones for the store with dwell behaviour (behaviour_id = 2)
            query = session.query(Zone, Camera, ZoneBehaviourAssignment, ZoneBehaviours).join(
                Camera, Zone.camera_id == Camera.id
            ).outerjoin(
                ZoneBehaviourAssignment, and_(
                    Zone.id == ZoneBehaviourAssignment.zone_id,
                    ZoneBehaviourAssignment.is_deleted == False
                )
            ).outerjoin(
                ZoneBehaviours, ZoneBehaviourAssignment.behaviour_id == ZoneBehaviours.id
            ).filter(
                Camera.store_id == store_id,
                Zone.is_deleted == False,
                # Camera.is_deleted == False,
                ZoneBehaviourAssignment.behaviour_id == 2  # Filter for dwell zones (behaviour_id = 2)
            )
            
            # Filter by camera_id if provided
            if camera_id:
                query = query.filter(Zone.camera_id == camera_id)
            
            results = query.all()
            
            # Format the response data
            formatted_data = []
            for zone, camera, zba, behaviour in results:
                # Get features/tags for this zone
                zone_tags = []
                zone_tag_names = []
                tag_assignments = session.query(ZoneTagAssignment).filter(
                    ZoneTagAssignment.zone_id == zone.id,
                    ZoneTagAssignment.is_deleted == False
                ).all()
                for tag_assn in tag_assignments:
                    tag = session.query(ZoneTags).filter(ZoneTags.id == tag_assn.tag_id).first()
                    if tag:
                        zone_tags.append(str(tag.id))
                        zone_tag_names.append(tag.name)
                
                zone_data = {
                    'camera_id': camera.id if camera else None,
                    'camera_name': camera.name if camera else None,
                    'features_ids': zone_tags,
                    'features_names': zone_tag_names,
                    'roi': zone.roi,
                    'zone_category_id': behaviour.id if behaviour else 2,
                    'zone_category_name': 'dwell_zone' if behaviour and behaviour.id == 2 else (behaviour.name if behaviour else 'dwell_zone'),
                    'zone_id': zone.id,
                    'zone_name': zone.name
                }
                formatted_data.append(zone_data)
            
            logger.info(f"Found {len(formatted_data)} dwell zones for store_id={store_id}, camera_id={camera_id}")
            return formatted_data
        except Exception as e:
            logger.exception(f'Failed to get dwell zones: {e}')
            return []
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
        # logger.info(f'Checking permissions for user_id={user_id} on store_id={store_id}')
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
            logger.exception(f'Failed to get camera config - {e}')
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
            
            # behaviour_name = session.query(ZoneBehaviours.name).filter(ZoneBehaviours.code == behaviour_code).scalar()
            event.event_type = payload.get("event_type")
            
            images_name = payload.get("images")
            image_paths = []
            if images_name:
                images_name = eval(images_name)
                for image_name in images_name:
                    image_paths.append(image_name)
            
            if image_paths:
                event.image_paths = str(image_paths)
            else:
                event.image_paths = None

            event.reference_no = payload.get("reference_no")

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
        # except SQLAlchemyError:
        #     logger.exception("DB error in add_event")
        #     session.rollback()
        #     return False
        except Exception as e:
            logger.exception(f"Unexpected error in add_event-{e}")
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
        
    def footfall_zone_wise_analysis1(self, store_id, from_date, to_date, zone_id=0, person_types=None, unique_visitor_flag=0):
        session = self.Session()
        try:
            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 1,
                Events.is_deleted == False,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                Events.event_metadata['processing_flag'].as_integer() == 2
            )
            if zone_id and zone_id != 0:
                q = q.filter(Events.zone_id == zone_id)

            q_entry = q.filter(Events.event_metadata['direction'].as_integer() == 0)
            q_exit = q.filter(Events.event_metadata['direction'].as_integer() == 1)
            
            # events = q.all()
            events_all_entry = q_entry.all()
            events_all_exit = q_exit.all()
            logger.info(f"footfall_zone_wise_events - entry - {len(events_all_entry)}, exit - {len(events_all_exit)}")

            # --- person_type filter ---
            if person_types is not None:
                # get all reference_nos from behaviour_id=1 events
                ref_nos_entry = {e.reference_no for e in events_all_entry}

                if ref_nos_entry:
                    # find rows with behaviour_id=6 whose person_type matches
                    behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        Events.reference_no.in_(list(ref_nos_entry)),
                        Events.event_metadata['person_type'].astext.notin_(person_types),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()

                    valid_ref_nos_entry = {row.reference_no for row in behaviour6_rows}
                else:
                    valid_ref_nos_entry = set()

                # keep only events whose reference_no is in valid set
                # events = [e for e in events_all]
                logger.info(f"footfall_zone_wise_events employee ref nos entry - {len(valid_ref_nos_entry)}")

                ref_nos_exit = {e.reference_no for e in events_all_exit}

                if ref_nos_exit:
                    # find rows with behaviour_id=6 whose person_type matches
                    behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        Events.reference_no.in_(list(ref_nos_exit)),
                        Events.event_metadata['person_type'].astext.notin_(person_types),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()

                    valid_ref_nos_exit = {row.reference_no for row in behaviour6_rows}
                else:
                    valid_ref_nos_exit = set()

                # keep only events whose reference_no is in valid set
                # events = [e for e in events_all]
                logger.info(f"footfall_zone_wise_events emp refs no exit - {len(valid_ref_nos_exit)}")

            # --- end person_type filter ---

            # fetch zone names
            zone_ids = {e.zone_id for e in events_all_entry if e.zone_id is not None}
            for e in events_all_exit:
                zone_ids.add(e.zone_id)
                
            zones_map = {}
            if zone_ids:
                zones = session.query(Zone.id, Zone.name).filter(Zone.id.in_(list(zone_ids))).all()
                zones_map = {z.id: (z.name or f"Zone {z.id}") for z in zones}

            # accumulate counts
            zone_counts = {}
            for events_to_consider, employee_ref_nos_to_consider in zip([events_all_entry, events_all_exit],
                                                                     [valid_ref_nos_entry, valid_ref_nos_exit]):
                unique_ref_nos_to_consider = []
                
                for ev in events_to_consider:
                    if ev.reference_no in employee_ref_nos_to_consider:
                        continue
                    
                    if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_nos_to_consider:
                        continue
                    
                    unique_ref_nos_to_consider.append(ev.unique_reference_no)

                    zid = ev.zone_id
                    zone_name = zones_map.get(zid, f"Zone {zid}" if zid is not None else "Unknown Zone")
                    if zone_name not in zone_counts:
                        zone_counts[zone_name] = {'entry_count': 0, 'exit_count': 0}

                    meta = {}
                    if ev.event_metadata:
                        if isinstance(ev.event_metadata, dict):
                            meta = ev.event_metadata
                        elif isinstance(ev.event_metadata, str):
                            try:
                                meta = json.loads(ev.event_metadata)
                            except Exception:
                                meta = {}

                    direction_val = None
                    if isinstance(meta, dict):
                        if 'direction' in meta:
                            direction_val = meta.get('direction')

                    direction_label = None
                    if direction_val is not None:
                        try:
                            d = int(direction_val)
                            if d == 0:
                                direction_label = 'entry'
                            elif d == 1:
                                direction_label = 'exit'
                        except Exception:
                            direction_label = None

                    if direction_label == 'entry':
                        zone_counts[zone_name]['entry_count'] += 1
                    elif direction_label == 'exit':
                        zone_counts[zone_name]['exit_count'] += 1
                    else:
                        continue

            return {'data': zone_counts, 'msg': '', 'type': 1}

        except Exception as e:
            logger.exception(f'Failed to compute footfall_zone_wise_analysis1 - {e}')
            session.rollback()
            return {'data': {}, 'msg': 'internal error', 'type': 0}
        finally:
            session.close()

    def footfall_zone_summary(self, store_id, from_date, to_date, zone_id=0, person_types=None, unique_visitor_flag=0):
        
        session = self.Session()
        try:
            logger.info(f"footfall_zone_summary - store_id: {store_id}, from_date: {from_date}, to_date: {to_date}, zone_id: {zone_id}, person_types: {person_types}")
            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.is_deleted == False,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                Events.event_metadata['processing_flag'].as_integer() == 2
            )
            if zone_id and zone_id != 0:
                q = q.filter(Events.zone_id == zone_id)
                            
            events = q.all()
            events_visitors = q.all()
            events_emp = q.all()
            
            logger.info(f"footfall_zone_summary - total events fetched: {len(events), len(events_visitors), len(events_emp)}")
            
            # for ev in events_visitors:
            #     print('#t1', ev.id)

            # --- person_type filter ---
            if person_types is not None:
                ref_nos = {e.reference_no for e in events if e.reference_no is not None}
                if ref_nos:
                    # behaviour_id = 6 → person_type matches
                    behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        func.date(Events.event_date) >= from_date,
                        func.date(Events.event_date) <= to_date,
                        Events.reference_no.in_(list(ref_nos)),
                        Events.event_metadata['person_type'].astext.notin_(person_types),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()
                    valid_ref_nos = {row.reference_no for row in behaviour6_rows}

                    # behaviour_id = 3 → employee_id present in metadata
                    behaviour3_rows = session.query(Events).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 3,
                        Events.is_deleted == False,
                        func.date(Events.event_date) >= from_date,
                        func.date(Events.event_date) <= to_date,
                        Events.reference_no.in_(list(ref_nos)),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()
                    for ev in behaviour3_rows:
                        meta = {}
                        if ev.event_metadata:
                            if isinstance(ev.event_metadata, dict):
                                meta = ev.event_metadata
                            elif isinstance(ev.event_metadata, str):
                                try:
                                    meta = json.loads(ev.event_metadata)
                                except Exception:
                                    meta = {}   
                        emp_id = meta.get('employee_id') if isinstance(meta, dict) else None
                        if emp_id and ev.reference_no:
                            valid_ref_nos.add(ev.reference_no)

                else:
                    valid_ref_nos = set()
                    
                logger.info(f"footfall_zone_summary - employee count : {len(valid_ref_nos)}")

                if valid_ref_nos:
                    events = [e for e in events if e.reference_no in valid_ref_nos]

                logger.info(f"footfall_zone_summary employee count 1 - {len(events)}")
            # --- end person_type filter ---

            entry_count = 0
            exit_count = 0
            entry_hours = {}
            
            entry_unique_visitor_reference_ids = []
            exit_unique_visitor_reference_ids = []

            for ev in events_visitors:
                # print()
                # print('?', ev.id)
                if ev.behaviour_id != 1:
                    continue
                
                if ev.reference_no in valid_ref_nos:
                    continue
                
                # print('row??', ev.id)
                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')

                dir_label = None
                if direction_val is not None:
                    try:
                        d = int(direction_val)
                        if d == 0:
                            dir_label = 'entry'
                        elif d == 1:
                            dir_label = 'exit'
                    except Exception:
                        dir_label = None

                if dir_label == 'entry':
                    peak_hour_uniqueness_flag = False
                    
                    if unique_visitor_flag:
                        if ev.unique_reference_no not in entry_unique_visitor_reference_ids or not ev.unique_reference_no:
                            entry_unique_visitor_reference_ids.append(ev.unique_reference_no)
                            entry_count += 1
                            peak_hour_uniqueness_flag = True

                    else:
                        if ev.unique_reference_no not in entry_unique_visitor_reference_ids or not ev.unique_reference_no:
                            entry_unique_visitor_reference_ids.append(ev.unique_reference_no)

                        entry_count += 1
                        peak_hour_uniqueness_flag = True
                    
                    if peak_hour_uniqueness_flag:
                        hour = None
                        if ev.event_time:
                            try:
                                hour = ev.event_time.hour
                            except Exception:
                                hour = None
                        if hour is None and ev.event_date:
                            try:
                                hour = ev.event_date.hour
                            except Exception:
                                hour = None
                        if hour is not None:
                            entry_hours[hour] = entry_hours.get(hour, 0) + 1

                elif dir_label == 'exit':

                    if unique_visitor_flag:
                        if ev.unique_reference_no not in exit_unique_visitor_reference_ids or not ev.unique_reference_no:
                            exit_unique_visitor_reference_ids.append(ev.unique_reference_no)
                            exit_count += 1

                    else:
                        if ev.unique_reference_no not in exit_unique_visitor_reference_ids or not ev.unique_reference_no:
                            exit_unique_visitor_reference_ids.append(ev.unique_reference_no)
                            
                        exit_count += 1

                else:
                    continue

            # --- growth percentage ---
            period_days = (to_date - from_date).days + 1
            prev_to = from_date - datetime.timedelta(days=1)
            prev_from = prev_to - datetime.timedelta(days=period_days - 1)
            # logger.info(f"footfall_zone_summary - prev_from: {prev_from}, prev_to: {prev_to}")

            q_prev = session.query(Events).filter(
                Events.store_id == store_id,
                Events.is_deleted == False,
                func.date(Events.event_date) >= prev_from,
                func.date(Events.event_date) <= prev_to,
                Events.event_metadata['processing_flag'].as_integer() == 2
            )
            if zone_id and zone_id != 0:
                q_prev = q_prev.filter(Events.zone_id == zone_id)

            prev_events = q_prev.all()
            
            # logger.info(f"footfall_zone_summary - prev_events count: {len(prev_events)}")

            # apply same person_type filter to prev_events
            if person_types is not None:
                prev_ref_nos = {e.reference_no for e in prev_events if e.reference_no is not None}
                if prev_ref_nos:
                    prev_behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        func.date(Events.event_date) >= prev_from,
                        func.date(Events.event_date) <= prev_to,
                        Events.reference_no.in_(list(prev_ref_nos)),
                        Events.event_metadata['person_type'].astext.in_(person_types),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()
                    prev_valid_ref_nos = {row.reference_no for row in prev_behaviour6_rows}
                else:
                    prev_valid_ref_nos = set()
                
                if prev_valid_ref_nos:
                    prev_events = [e for e in prev_events if e.reference_no in prev_valid_ref_nos]

            # logger.info(f"footfall_zone_summary - prev_events count after filtering with person_types: {len(prev_events)}")

            prev_entry_count = 0
            prev_entry_unique_visitor_reference_ids = []
            for ev in prev_events:
                if ev.behaviour_id != 1:
                    continue
                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}
                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')
                    elif 'dir' in meta:
                        direction_val = meta.get('dir')
                if direction_val is not None:
                    try:
                        d = int(direction_val)
                        if d == 0:
                            if unique_visitor_flag and (ev.unique_reference_no not in prev_entry_unique_visitor_reference_ids or not ev.unique_reference_no):
                                prev_entry_unique_visitor_reference_ids.append(ev.unique_reference_no)
                                prev_entry_count += 1

                            else:
                                prev_entry_count += 1
                    except Exception:
                        pass

            # logger.info(f"footfall_zone_summary - prev_entry_count: {prev_entry_count}")
            
            growth_percentage = "0.0"
            try:
                if prev_entry_count == 0:
                    growth_percentage = "100.0" if entry_count > 0 else "0.0"
                else:
                    gp = ((entry_count - prev_entry_count) / prev_entry_count) * 100.0
                    growth_percentage = f"{gp:.1f}"
            except Exception:
                growth_percentage = "0.0"

            # --- peak hour ---
            if entry_hours:
                peak_hour, peak_count = max(entry_hours.items(), key=lambda x: x[1])
                def _format_hour_range(h):
                    start = h
                    end = (h + 1) % 24
                    def to_ampm(x):
                        suffix = "AM" if x < 12 else "PM"
                        hour12 = x % 12
                        if hour12 == 0:
                            hour12 = 12
                        return f"{hour12} {suffix}"
                    return f"{to_ampm(start)} TO {to_ampm(end)}"
                peak_time_range = _format_hour_range(peak_hour)
                peak_visitor_count = peak_count
            else:
                peak_time_range = ""
                peak_visitor_count = 0

            # --- employee count ---
            reference_nos = {ev.reference_no for ev in events_emp if ev.reference_no}
            employee_refs = set()
            unique_employee_reference_ids = []
            if reference_nos:
                # behaviour_id = 3 → employee_id present in metadata
                q_emp_b3 = session.query(Events).filter(
                    Events.store_id == store_id,
                    Events.is_deleted == False,
                    Events.behaviour_id == 3,
                    Events.reference_no.in_(list(reference_nos)),
                    func.date(Events.event_date) >= from_date,
                    func.date(Events.event_date) <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2
                )
                if zone_id and zone_id != 0:
                    q_emp_b3 = q_emp_b3.filter(Events.zone_id == zone_id)

                for ev in q_emp_b3.all():
                    meta = {}
                    if ev.event_metadata:
                        if isinstance(ev.event_metadata, dict):
                            meta = ev.event_metadata
                        elif isinstance(ev.event_metadata, str):
                            try:
                                meta = json.loads(ev.event_metadata)
                            except Exception:
                                meta = {}
                    emp_id = meta.get('employee_id') if isinstance(meta, dict) else None
                    if emp_id and ev.reference_no:
                        if unique_visitor_flag and (ev.unique_reference_no not in unique_employee_reference_ids or not ev.unique_reference_no):
                            unique_employee_reference_ids.append(ev.unique_reference_no)
                            employee_refs.add(ev.reference_no)
                        else:
                            employee_refs.add(ev.reference_no)

                # behaviour_id = 6 → person_type != "other"
                q_emp_b6 = session.query(Events).filter(
                    Events.store_id == store_id,
                    Events.is_deleted == False,
                    Events.behaviour_id == 6,
                    Events.reference_no.in_(list(reference_nos)),
                    func.date(Events.event_date) >= from_date,
                    func.date(Events.event_date) <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2
                )
                if zone_id and zone_id != 0:
                    q_emp_b6 = q_emp_b6.filter(Events.zone_id == zone_id)

                logger.info(f"footfall_zone_summary - employee behaviour_id 6 count: {q_emp_b6.count()}")
                
                for ev in q_emp_b6.all():
                    meta = {}
                    if ev.event_metadata:
                        if isinstance(ev.event_metadata, dict):
                            meta = ev.event_metadata
                        elif isinstance(ev.event_metadata, str):
                            try:
                                meta = json.loads(ev.event_metadata)
                            except Exception:
                                meta = {}
                    person_type = meta.get('person_type', 'other') if isinstance(meta, dict) else 'other'
                    if person_type != 'other' and person_type != None and ev.reference_no:
                                                
                        if unique_visitor_flag:
                            employee_refs.add(ev.reference_no)
    
                            if ev.unique_reference_no and ev.unique_reference_no not in unique_employee_reference_ids:
                                unique_employee_reference_ids.append(ev.unique_reference_no)
                        else:
                            # if ev.unique_reference_no:
                            if ev.unique_reference_no and ev.unique_reference_no not in unique_employee_reference_ids:
                                unique_employee_reference_ids.append(ev.unique_reference_no)
    
                            employee_refs.add(ev.reference_no)
        
            logger.info(f"footfall_zone_summary - unique_employee_reference_ids count: {len(unique_employee_reference_ids), unique_employee_reference_ids}")

            employee_count = len(employee_refs)
            unique_employee_count = len(unique_employee_reference_ids)

            response = {
                "employee_count": employee_count,
                "exit_count": exit_count,
                "msg": "",
                "total_visit": {
                    "count": entry_count,
                    "growth_percentage": growth_percentage
                },
                "total_visit_peak_hour": {
                    "time_range": peak_time_range,
                    "visitor_count": peak_visitor_count
                },
                "unique_visitor_count_entry": len(entry_unique_visitor_reference_ids),
                "unique_visitor_count_exit": len(exit_unique_visitor_reference_ids),
                "unique_employee_count": unique_employee_count,
                "type": 1
            }
            return response

        except Exception as e:
            logger.exception(f'Failed to compute footfall_zone_summary - {e}')
            session.rollback()
            return {"employee_count": 0, "exit_count": 0, "msg": "internal error", "total_visit": {"count": 0, "growth_percentage": "0.0"}, "total_visit_peak_hour": {"time_range": "", "visitor_count": 0}, "unique_visitor_count_entry":0, "unique_visitor_count_exit":0, "unique_employee_count":0, "type": 0}
        finally:
            session.close()

    def footfall_hourly_count(self, date_str, store_id, zone_id=0, person_types=None, unique_visitor_flag=0):
        session = self.Session()
        try:
            try:
                target_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            except Exception:
                data_zero = {str(h): {"Total": 0} for h in range(24)}
                return data_zero, "", ""

            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.is_deleted == False,
                Events.behaviour_id == 1,
                func.date(Events.event_date) == target_date,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.event_metadata['direction'].as_integer() == 0,
            )
            if zone_id and zone_id != 0:
                q = q.filter(Events.zone_id == zone_id)

            # if unique_visitor_flag:
            #     q = q.distinct(Events.unique_reference_no)
                
            events_all = q.all()

            # --- person_type filter ---
            ref_nos = {e.reference_no for e in events_all if e.reference_no is not None}
            excluded_ref_nos = set()

            if ref_nos:
                behaviour6_rows = session.query(Events).filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.reference_no.in_(list(ref_nos)),
                    Events.event_metadata['person_type'].astext.notin_(person_types),
                    # Events.event_metadata['person_type'] != None,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                ).all()

                excluded_ref_nos = {e.reference_no for e in behaviour6_rows if e.reference_no is not None}

            footfall_refs = set()            
            for ev in events_all:
                if not ev.reference_no:
                    continue
                if ev.reference_no in excluded_ref_nos:
                    continue
                # if valid_ref_nos is not None and ev.reference_no not in valid_ref_nos:
                #     continue
                footfall_refs.add(ev.reference_no)

            logger.info(f"footfall_hourly_count - footfall_refs after filtering employees logs: {len(footfall_refs)}")
            # --- end person_type filter ---

            hourly = {str(h): {"Total": 0, "Male": 0, "Female": 0} for h in range(24)}
            unique_ref_ids_entry = []

            for ev in events_all:
                if not ev.reference_no or ev.reference_no not in footfall_refs:
                    continue
                
                if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_ids_entry:
                    continue
                
                if ev.unique_reference_no and ev.unique_reference_no not in unique_ref_ids_entry:
                    unique_ref_ids_entry.append(ev.unique_reference_no)
                
                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')

                try:
                    dir_int = int(direction_val) if direction_val is not None else None
                except Exception:
                    dir_int = None

                # only count entries (direction == 0)
                if dir_int != 0:
                    continue

                hour = None
                if ev.event_time:
                    try:
                        hour = ev.event_time.hour
                    except Exception:
                        hour = None
                if hour is None:
                    continue

                hourly[str(int(hour))]["Total"] += 1
                
                age_n_gender_data = session.query(Events)\
                    .filter(Events.behaviour_id==5)\
                    .filter(Events.reference_no==ev.reference_no)\
                    .first()

                if age_n_gender_data:
                    if int(age_n_gender_data.event_metadata["processing_flag"]) == 2:
                        
                        temp_gender = age_n_gender_data.event_metadata["gender"]
                        if isinstance(temp_gender, int):
                            ...
                        elif isinstance(temp_gender, str):
                            if temp_gender.isnumeric():
                                temp_gender = int(temp_gender)
                            else:
                                continue
                            
                        if temp_gender == 0:
                            hourly[str(hour)]["Male"] += 1
                        elif temp_gender == 1:
                            hourly[str(hour)]["Female"] += 1
                #         else:
                #             logger.info(f"hourly footfall - {ev.reference_no} - issue with values gender - {type(age_n_gender_data.event_metadata['gender'] ), age_n_gender_data.event_metadata['gender']}")
                #     else:
                #         logger.info(f'hourly footfall - {ev.reference_no} ref id - beh 5 log found but {age_n_gender_data.event_metadata["processing_flag"]}')
                # else:
                #     logger.info(f'hourly footfall - {ev.reference_no} ref id - no behaviour_id 5 is not found')

            first_entry_dt = None
            last_exit_dt = None

            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.is_deleted == False,
                Events.behaviour_id == 1,
                func.date(Events.event_date) == target_date,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.event_metadata['direction'].as_integer() == 1,
            )
            if zone_id and zone_id != 0:
                q = q.filter(Events.zone_id == zone_id)

            # if unique_visitor_flag:
            #     q = q.distinct(Events.unique_reference_no)
                
            events_all_exit = q.all()

            ref_nos_exit = {e.reference_no for e in events_all_exit if e.reference_no is not None}
            excluded_ref_nos_exit = set()

            if ref_nos_exit:
                behaviour6_rows = session.query(Events).filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.reference_no.in_(list(ref_nos_exit)),
                    Events.event_metadata['person_type'].astext.notin_(person_types),
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                ).all()

                excluded_ref_nos_exit = {e.reference_no for e in behaviour6_rows if e.reference_no is not None}

            footfall_refs_exit = set()
            for ev in events_all_exit:
                if not ev.reference_no:
                    continue
                if ev.reference_no in excluded_ref_nos_exit:
                    continue
                # if valid_ref_nos is not None and ev.reference_no not in valid_ref_nos:
                #     continue
                footfall_refs_exit.add(ev.reference_no)

            logger.info(f"footfall_hourly_count - footfall_refs after filtering employees logs - exit - : {len(footfall_refs_exit)}")

            unique_ref_ids_entry_2 = []
            for ev in events_all: # entry logs check to get first entry time
                if not ev.reference_no or ev.reference_no not in footfall_refs:
                    continue
                    
                if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_ids_entry_2:
                    continue
                
                if ev.unique_reference_no and ev.unique_reference_no not in unique_ref_ids_entry_2:
                    unique_ref_ids_entry_2.append(ev.unique_reference_no)

                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')

                try:
                    dir_int = int(direction_val) if direction_val is not None else None
                except Exception:
                    dir_int = None

                event_dt = None
                try:
                    if ev.event_time and ev.event_date:
                        dt_date = ev.event_date.date() if isinstance(ev.event_date, datetime.datetime) else ev.event_date
                        event_dt = datetime.datetime.combine(dt_date, ev.event_time)
                    elif ev.event_date:
                        event_dt = ev.event_date if isinstance(ev.event_date, datetime.datetime) else datetime.datetime.combine(ev.event_date, datetime.time())
                except Exception:
                    event_dt = None

                if dir_int == 0:
                    if event_dt:
                        if first_entry_dt is None or event_dt < first_entry_dt:
                            first_entry_dt = event_dt
                # elif dir_int == 1:
                #     if event_dt:
                #         if last_exit_dt is None or event_dt > last_exit_dt:
                #             last_exit_dt = event_dt

            unique_ref_ids_exit = []
            for ev in events_all_exit: # exit log check to get the last exit time
                if not ev.reference_no or ev.reference_no not in footfall_refs_exit:
                    continue

                if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_ids_exit:
                    continue
                
                if ev.unique_reference_no and ev.unique_reference_no not in unique_ref_ids_exit:
                    unique_ref_ids_exit.append(ev.unique_reference_no)

                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')

                try:
                    dir_int = int(direction_val) if direction_val is not None else None
                except Exception:
                    dir_int = None

                event_dt = None
                try:
                    if ev.event_time and ev.event_date:
                        dt_date = ev.event_date.date() if isinstance(ev.event_date, datetime.datetime) else ev.event_date
                        event_dt = datetime.datetime.combine(dt_date, ev.event_time)
                    elif ev.event_date:
                        event_dt = ev.event_date if isinstance(ev.event_date, datetime.datetime) else datetime.datetime.combine(ev.event_date, datetime.time())
                except Exception:
                    event_dt = None

                if dir_int == 1:
                    if event_dt:
                        if last_exit_dt is None or event_dt > last_exit_dt:
                            last_exit_dt = event_dt

            first_entry_time = first_entry_dt.time().strftime('%H:%M:%S') if first_entry_dt else ""
            last_exit_time = last_exit_dt.time().strftime('%H:%M:%S') if last_exit_dt else ""

            return hourly, first_entry_time, last_exit_time

        except Exception as e:
            logger.exception(f"Failed in footfall_hourly_count-{e}")
            data_zero = {str(h): {"Total": 0} for h in range(24)}
            return data_zero, "", ""
        finally:
            session.close()
            
    def footfall_monthly_analysis(self, store_id, date, zone_id=0, person_types=None, unique_visitor_flag=0):
        import calendar
        session = self.Session()
        try:
            year = date.year
            month = date.month
            first_day = datetime.date(year, month, 1)
            last_day_num = calendar.monthrange(year, month)[1]
            last_day = datetime.date(year, month, last_day_num)

            result = {}
            cur = first_day
            while cur <= last_day:
                result[cur.strftime('%Y-%m-%d')] = 0
                cur += datetime.timedelta(days=1)

            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 1,
                Events.is_deleted == False,
                func.date(Events.event_date) >= first_day,
                func.date(Events.event_date) <= last_day,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.event_metadata['direction'].as_integer() == 0,
            )
            if zone_id and zone_id != 0:
                q = q.filter(Events.zone_id == zone_id)

            # if unique_visitor_flag:
            #     q = q.distinct(Events.unique_reference_no)

            # events = q.all()
            events_all = q.all()

            # --- person_type filter ---
            if person_types is not None:
                ref_nos = {e.reference_no for e in events_all if e.reference_no is not None}
                if ref_nos:
                    behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        Events.reference_no.in_(list(ref_nos)),
                        Events.event_metadata['person_type'].astext.notin_(person_types),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()
                    valid_ref_nos = {row.reference_no for row in behaviour6_rows}
                else:
                    valid_ref_nos = set()

                # events = [e for e in events if e.reference_no in valid_ref_nos]
                logger.info(f"footfall_monthly_analysis after employee ref nos - {len(valid_ref_nos)}")
            # --- end person_type filter ---

            unique_ref_ids = []
            for ev in events_all:
                if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_ids:
                    continue
                
                if ev.reference_no in valid_ref_nos:
                    continue
                
                if ev.unique_reference_no and ev.unique_reference_no not in unique_ref_ids:
                    unique_ref_ids.append(ev.unique_reference_no)

                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')

                try:
                    if direction_val is None:
                        continue
                    d = int(direction_val)
                except Exception:
                    continue

                # if d != 0:
                #     continue

                try:
                    ev_date = None
                    if isinstance(ev.event_date, datetime.datetime):
                        ev_date = ev.event_date.date()
                    elif isinstance(ev.event_date, datetime.date):
                        ev_date = ev.event_date
                    else:
                        continue
                    ev_date_str = ev_date.strftime('%Y-%m-%d')
                    if ev_date_str in result:
                        result[ev_date_str] += 1
                except Exception:
                    continue

            return {'data': result, 'msg': '', 'type': 1}

        except Exception as e:
            logger.exception('Failed to compute footfall_monthly_analysis')
            session.rollback()
            empty_result = {}
            cur = first_day
            while cur <= last_day:
                empty_result[cur.strftime('%Y-%m-%d')] = 0
                cur += datetime.timedelta(days=1)
            return {'data': empty_result, 'msg': 'internal error', 'type': 0}
        finally:
            session.close()

    def footfall_weekly_analysis(self, store_id, date, zone_id=0, person_types=None, unique_visitor_flag=0):
        session = self.Session()
        try:
            weekday = date.weekday()
            days_to_subtract = (weekday - 6) % 7
            sunday = date - datetime.timedelta(days=days_to_subtract)

            week_dates = [sunday + datetime.timedelta(days=i) for i in range(7)]
            counts_by_date = {d.strftime('%Y-%m-%d'): 0 for d in week_dates}

            start_date = week_dates[0]
            end_date = week_dates[-1]

            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 1,
                Events.is_deleted == False,
                func.date(Events.event_date) >= start_date,
                func.date(Events.event_date) <= end_date,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.event_metadata['direction'].as_integer() == 0
            )
            if zone_id and zone_id != 0:
                q = q.filter(Events.zone_id == zone_id)

            # if unique_visitor_flag:
            #     q = q.distinct(Events.unique_reference_no)
                            
            # events = q.all()
            events_all = q.all()

            # --- person_type filter ---
            if person_types is not None:
                ref_nos = {e.reference_no for e in events_all if e.reference_no is not None}
                if ref_nos:
                    behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        Events.reference_no.in_(list(ref_nos)),
                        Events.event_metadata['person_type'].astext.notin_(person_types),
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    ).all()
                    valid_ref_nos = {row.reference_no for row in behaviour6_rows}
                else:
                    valid_ref_nos = set()

                # events = [e for e in events if e.reference_no in valid_ref_nos]
                logger.info(f"footfall_weekly_analysis after employee ref nos - {len(valid_ref_nos)}")
            # --- end person_type filter ---

            unique_ref_ids = []
            for ev in events_all:
                if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_ids:
                    continue
                
                if ev.reference_no in valid_ref_nos:
                    continue
                
                if ev.unique_reference_no and ev.unique_reference_no not in unique_ref_ids:
                    unique_ref_ids.append(ev.unique_reference_no)

                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                direction_val = None
                if isinstance(meta, dict):
                    if 'direction' in meta:
                        direction_val = meta.get('direction')
                    elif 'dir' in meta:
                        direction_val = meta.get('dir')

                try:
                    if direction_val is None:
                        continue
                    d = int(direction_val)
                except Exception:
                    continue

                # if d != 0:
                #     continue

                try:
                    if isinstance(ev.event_date, datetime.datetime):
                        ev_date = ev.event_date.date()
                    elif isinstance(ev.event_date, datetime.date):
                        ev_date = ev.event_date
                    else:
                        continue
                    ev_date_str = ev_date.strftime('%Y-%m-%d')
                except Exception:
                    continue

                if ev_date_str in counts_by_date:
                    counts_by_date[ev_date_str] += 1

            counts_list = [counts_by_date[d.strftime('%Y-%m-%d')] for d in week_dates]
            days_list = [d.strftime('%a') for d in week_dates]
            dates_list = [d.strftime('%Y-%m-%d') for d in week_dates]

            if counts_list:
                max_idx = int(max(range(len(counts_list)), key=lambda i: counts_list[i]))
                max_day_abbr = days_list[max_idx]
            else:
                max_day_abbr = ""

            response = {
                'data': {
                    'count': counts_list,
                    'day': days_list, 
                    'dates':dates_list
                },
                'max_count_date': max_day_abbr,
                'msg': '',
                'type': 1
            }
            return response

        except Exception as e:
            logger.exception('Failed to compute footfall_weekly_analysis')
            session.rollback()
            return {'data': {'count': [0]*7, 'day': ['Sun','Mon','Tue','Wed','Thu','Fri','Sat']},'dates': [d.strftime('%Y-%m-%d') for d in week_dates], 'max_count_date': '', 'msg': 'internal error', 'type': 0}
        finally:
            session.close()

    def age_gender_distribution(self, store_id, from_date, to_date, zone_id=0, person_types=None, unique_visitor_flag=0):
        session = self.Session()
        try:
            q_refs = session.query(Events.reference_no).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 1,
                Events.is_deleted == False,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.event_metadata['direction'].as_integer() == 0
            )
            if zone_id and zone_id != 0:
                q_refs = q_refs.filter(Events.zone_id == zone_id)
            
            # if unique_visitor_flag:
            #     q_refs = q_refs.distinct(Events.unique_reference_no)

            refs_rows = q_refs.all()
            footfall_refs = {r.reference_no for r in refs_rows if r.reference_no}
            # logger.info(f"#t0 footfall_refs = {len(footfall_refs), footfall_refs}")

            buckets = ["Child [0-12]", "Teen [13-19]", "Young Adult [20-24]", "Adult [25-44]", "Middle Aged [45-64]", "Senior [65+]"]
            age_map = {b: {"Female": 0, "Male": 0, "Total": 0} for b in buckets}
            gender_totals = {"Female": 0, "Male": 0}

            if not footfall_refs:
                return {'Data': {'age': age_map, 'gender': gender_totals}, 'type': 1}

            # --- person_type filter ---
            if person_types is not None:
                behaviour6_rows = session.query(Events.reference_no).filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.reference_no.in_(list(footfall_refs)),
                    Events.event_metadata['person_type'].astext.notin_(person_types),
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                ).all()
                footfall_emp_refs = {row.reference_no for row in behaviour6_rows}
                logger.info(f"age_gender_distribution - person_type 'employee count' - {len(footfall_emp_refs), footfall_emp_refs}")

                # if not footfall_refs:
                #     return {'Data': {'age': age_map, 'gender': gender_totals}, 'type': 1}
            # --- end person_type filter ---

            refs_to_consider = result = [x for x in footfall_refs if x not in footfall_emp_refs]
            # logger.info(f"#t2 refs_to_consider={len(refs_to_consider), refs_to_consider}")
            
            q_age = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 5,
                Events.is_deleted == False,
                Events.reference_no.in_(list(refs_to_consider)),
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                Events.event_metadata['processing_flag'].as_integer() == 2
            )
            if zone_id and zone_id != 0:
                q_age = q_age.filter(Events.zone_id == zone_id)

            age_events = q_age.distinct(Events.reference_no).all()
            logger.info(f"age_events - {len(age_events)}")

            def _bucket_from_age(age_val):
                try:
                    a = int(age_val)
                except Exception:
                    return None
                if a <= 12:
                    return "Child [0-12]"
                if 13 <= a <= 19:
                    return "Teen [13-19]"
                if 20 <= a <= 24:
                    return "Young Adult [20-24]"
                if 25 <= a <= 44:
                    return "Adult [25-44]"
                if 45 <= a <= 64:
                    return "Middle Aged [45-64]"
                if a >= 65:
                    return "Senior [65+]"
                return None

            unique_ref_ids = []
            for ev in age_events:
                if unique_visitor_flag and ev.unique_reference_no and ev.unique_reference_no in unique_ref_ids:
                    continue
                
                if ev.unique_reference_no and ev.unique_reference_no not in unique_ref_ids:
                    unique_ref_ids.append(ev.unique_reference_no)
                
                meta = {}
                if ev.event_metadata:
                    if isinstance(ev.event_metadata, dict):
                        meta = ev.event_metadata
                    elif isinstance(ev.event_metadata, str):
                        try:
                            meta = json.loads(ev.event_metadata)
                        except Exception:
                            meta = {}

                age_val = None
                if isinstance(meta, dict):
                    if 'age' in meta and meta.get('age') is not None:
                        age_val = meta.get('age')
                    elif 'age_average' in meta and meta.get('age_average') is not None:
                        age_val = meta.get('age_average')

                bucket = _bucket_from_age(age_val)
                if not bucket:
                    continue

                gender_val = None
                if isinstance(meta, dict):
                    gender_val = meta.get('gender')

                try:
                    gender_int = int(gender_val) if gender_val is not None else None
                except Exception:
                    gender_int = None

                if gender_int == 1:
                    age_map[bucket]["Female"] += 1
                    age_map[bucket]["Total"] += 1
                    gender_totals["Female"] += 1
                elif gender_int == 0:
                    age_map[bucket]["Male"] += 1
                    age_map[bucket]["Total"] += 1
                    gender_totals["Male"] += 1
                else:
                    continue

            return {'Data': {'age': age_map, 'gender': gender_totals}, 'type': 1}

        except Exception as e:
            logger.exception('Failed to compute age_gender_distribution')
            session.rollback()
            buckets = ["Child [0-12]", "Teen [13-19]", "Young Adult [20-24]", "Adult [25-44]", "Middle Aged [45-64]", "Senior [65+]"]
            age_map = {b: {"Female": 0, "Male": 0, "Total": 0} for b in buckets}
            gender_totals = {"Female": 0, "Male": 0}
            return {'Data': {'age': age_map, 'gender': gender_totals}, 'type': 0, 'msg': 'internal error'}
        finally:
            session.close()

    def footfall_logs(self, store_id, from_date=None, to_date=None, page_no=1, page_limit=10, person_types=None, unique_visitor_flag=0,direction=None, zone_id=0, show_employee="yes"):
        session = self.Session()
        try:
            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 1,
                Events.is_deleted == False,
                Events.event_metadata['processing_flag'].as_integer() == 2
            )

            if from_date:
                q = q.filter(func.date(Events.event_date) >= from_date)
            if to_date:
                q = q.filter(func.date(Events.event_date) <= to_date)
            
            if zone_id:
                q = q.filter(Events.zone_id == zone_id)


            if direction:
                direction = direction.lower()

                if direction == "entry":
                    q = q.filter(
                        Events.event_metadata['direction'].as_integer() == 0
                    )

                elif direction == "exit":
                    q = q.filter(
                        Events.event_metadata['direction'].as_integer() == 1
                    )
            # print("?", len(q.all()))
            if unique_visitor_flag:
                # print("??", unique_visitor_flag)
                q = q.distinct(Events.unique_reference_no)
            # print("???", len(q.all()))

            # --- person_type filter ---
            if person_types is not None:
                all_refs_rows = q.with_entities(Events.reference_no).distinct().all()
                all_ref_nos = {r.reference_no for r in all_refs_rows if r.reference_no}

                if all_ref_nos:
                    behaviour6_rows = session.query(Events.reference_no).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        Events.reference_no.in_(list(all_ref_nos)),
                        Events.event_metadata['person_type'].astext.in_(person_types)
                    ).all()
                    valid_ref_nos = {row.reference_no for row in behaviour6_rows}
                else:
                    valid_ref_nos = set()

                q = q.filter(Events.reference_no.in_(list(valid_ref_nos)))
                logger.info(f"footfall_logs after person_type filter - valid refs: {len(valid_ref_nos)}")
            # --- end person_type filter ---
            
            if str(show_employee).lower() == "no":
                employee_refs = set()

                
                emp_b3_refs = session.query(Events.reference_no).filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 3,
                    Events.is_deleted == False,
                    Events.event_metadata['processing_flag'].as_integer() == 2
                ).all()

                employee_refs.update(
                    r.reference_no for r in emp_b3_refs if r.reference_no
                )

            
                emp_b6_refs = session.query(Events.reference_no).filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.event_metadata['person_type'].astext != "other"
                ).all()

                employee_refs.update(
                    r.reference_no for r in emp_b6_refs if r.reference_no
                )

                if employee_refs:
                    q = q.filter(
                        ~Events.reference_no.in_(list(employee_refs))
                    )
            total_count = q.count()

            offset_val = (page_no - 1) * page_limit
            sub_q = (
                q.order_by(Events.event_date.desc(), Events.event_time.desc(), Events.unique_reference_no)
                .offset(offset_val)
                .limit(page_limit)
                .subquery()
            )
            
            events = session.query(Events) \
                        .filter(Events.id.in_(session.query(sub_q.c.id))) \
                        .order_by(Events.event_date.desc(), Events.event_time.desc()) \
                        .all()

            if not events:
                return {"count": 0, "data": [], "type": 1}

            ref_nos = {ev.reference_no for ev in events if ev.reference_no}
            zone_ids = {ev.zone_id for ev in events if ev.zone_id}

            zone_map = {}
            if zone_ids:
                zones = session.query(Zone.id, Zone.name).filter(Zone.id.in_(list(zone_ids))).all()
                zone_map = {z.id: z.name for z in zones}

            age_gender_events = []
            emp_b3_events = []
            emp_b6_events = []

            if ref_nos:
                # behaviour_id = 5 → age & gender
                age_gender_events = (
                    session.query(Events)
                    .filter(
                        Events.reference_no.in_(list(ref_nos)),
                        Events.behaviour_id == 5,
                        Events.is_deleted == False,
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    )
                    .all()
                )

                # behaviour_id = 3 → employee check via employee_id
                emp_b3_events = (
                    session.query(Events)
                    .filter(
                        Events.reference_no.in_(list(ref_nos)),
                        Events.behaviour_id == 3,
                        Events.is_deleted == False,
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    )
                    .all()
                )

                # behaviour_id = 6 → employee check via person_type != "other"
                emp_b6_events = (
                    session.query(Events)
                    .filter(
                        Events.reference_no.in_(list(ref_nos)),
                        Events.behaviour_id == 6,
                        Events.is_deleted == False,
                        Events.event_metadata['processing_flag'].as_integer() == 2
                    )
                    .all()
                )

            # Build age/gender map
            ag_map = {}
            for e in age_gender_events:
                meta = e.event_metadata if isinstance(e.event_metadata, dict) else {}
                if isinstance(e.event_metadata, str):
                    try:
                        meta = json.loads(e.event_metadata)
                    except Exception:
                        meta = {}
                ag_map[e.reference_no] = meta

            # Build employee map from behaviour_id = 3 (has employee_id in metadata)
            emp_b3_map = {}
            for e in emp_b3_events:
                meta = e.event_metadata if isinstance(e.event_metadata, dict) else {}
                if isinstance(e.event_metadata, str):
                    try:
                        meta = json.loads(e.event_metadata)
                    except Exception:
                        meta = {}
                emp_b3_map[e.reference_no] = meta

            # Build employee map from behaviour_id = 6 (person_type != "other" means employee)
            emp_b6_map = {}
            for e in emp_b6_events:
                meta = e.event_metadata if isinstance(e.event_metadata, dict) else {}
                if isinstance(e.event_metadata, str):
                    try:
                        meta = json.loads(e.event_metadata)
                    except Exception:
                        meta = {}
                emp_b6_map[e.reference_no] = meta

            def _age_bucket(age_val):
                try:
                    a = int(age_val)
                except Exception:
                    return None
                if a <= 12:
                    return "Child"
                if 13 <= a <= 17:
                    return "Teen"
                if 18 <= a <= 24:
                    return "Young Adult"
                if 25 <= a <= 44:
                    return "Adult"
                if 45 <= a <= 64:
                    return "Middle Aged"
                if a >= 65:
                    return "Senior"
                return None

            data_list = []
            for ev in events:
                meta = ev.event_metadata if isinstance(ev.event_metadata, dict) else {}
                if isinstance(ev.event_metadata, str):
                    try:
                        meta = json.loads(ev.event_metadata)
                    except Exception:
                        meta = {}

                direction_val = meta.get("direction", meta.get("dir"))
                try:
                    dir_int = int(direction_val)
                except Exception:
                    dir_int = None
                direction = "Entry" if dir_int == 0 else "Exit" if dir_int == 1 else ""

                ag_meta = ag_map.get(ev.reference_no, {})
                gender_val = ag_meta.get("gender")
                gender = "Male" if gender_val == 0 else "Female" if gender_val == 1 else ""
                age_val = ag_meta.get("age") or ag_meta.get("age_average")
                age_bucket = _age_bucket(age_val) or ""

                # Check employee status from behaviour_id = 3 (employee_id present)
                emp_b3_meta = emp_b3_map.get(ev.reference_no, {})
                if emp_b3_meta:
                    is_employee_b3 = emp_b3_meta.get("employee_id", None) if isinstance(emp_b3_meta, dict) else None
                    if is_employee_b3:
                        is_employee_b3 = True
                    else:
                        is_employee_b3 = False

                else:
                    is_employee_b3 = None

                # Check employee status from behaviour_id = 6 (person_type != "other")
                emp_b6_meta = emp_b6_map.get(ev.reference_no, {})
                person_type = emp_b6_meta.get("person_type") if isinstance(emp_b6_meta, dict) else None
                is_employee_b6 = person_type != "other" if person_type else None
                # is_employee_b6 = person_type != "other"

                # Employee if either behaviour_id 3 or 6 indicates so
                if is_employee_b3 == None:
                    if is_employee_b6 == None:
                        is_employee = None
                    else:
                        is_employee = is_employee_b6
                else:
                    if is_employee_b6 == None:
                        is_employee = is_employee_b3
                    else:
                        is_employee = is_employee_b3 or is_employee_b6
                        
                zone_name = zone_map.get(ev.zone_id, "")

                date_str = (
                    ev.event_date.strftime("%Y-%m-%d")
                    if isinstance(ev.event_date, (datetime.date, datetime.datetime))
                    else ""
                )
                time_str = ev.event_time.strftime("%H:%M:%S") if ev.event_time else ""

                # logger.info(f"ev.image_paths - {ev.image_paths}")
                dash_image_path =""
                dash_image_path_thumbnail = ""
                try:
                    dash_image_path = image_util.get_image_url(eval(ev.image_paths)[0], thumbnail=False) or ""
                    dash_image_path_thumbnail = image_util.get_image_url(eval(ev.image_paths)[0], thumbnail=True),
                except:
                    ...

                record = {
                    "log_id": ev.id,
                    "zone_name": zone_name,
                    "date": date_str,
                    "time": time_str,
                    "direction": direction,
                    "gender": gender,
                    "age": age_bucket,
                    "image": dash_image_path,
                    "image_thumbnail": dash_image_path_thumbnail,
                    "is_employee": is_employee,
                    "metadata": meta
                }
    
                data_list.append(record)
            return {"count": total_count, "data": data_list, "type": 1}

        except Exception as e:
            logger.exception("Failed to compute footfall_logs")
            session.rollback()
            return {"count": 0, "data": [], "type": 0, "msg": "internal error"}
        finally:
            session.close()
    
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

    def average_dwellzone_chart(self, store_id, from_dt, to_dt, zone_details, zone_id):
        session = self.Session()
        data = {'data': {}, 'type': 0, 'msg': ''}

        try:
            zone_ids = []
            for zone in zone_details:
                if zone_id and zone["zone_id"] == zone_id:
                    zone_ids.append(zone["zone_id"])
                elif not zone_id:
                    zone_ids.append(zone["zone_id"])

            full_event_ts = cast(Events.event_date, DateTime) + cast(Events.event_time, Time)

            results_ref_ids = (
                session.query(
                    Events.reference_no
                )
                .outerjoin(Zone, Zone.id == Events.zone_id)
                .filter(
                    Events.behaviour_id == 2,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    full_event_ts.between(from_dt, to_dt),
                    Events.is_deleted == False
                )
                .all()
            )

            visitors_ref_ids = [row.reference_no for row in results_ref_ids]
            logger.info(f"average_dwellzone_chart visitors_ref_ids - {len(visitors_ref_ids), visitors_ref_ids}")
            
            employee_results = (
                session.query(
                    Events.reference_no, Events.unique_reference_no
                )
                .filter(
                    Events.behaviour_id == 6,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    full_event_ts.between(from_dt, to_dt),
                    Events.is_deleted == False,
                    Events.reference_no.in_(visitors_ref_ids),
                    Events.event_metadata['person_type'].astext != 'other',
                    Events.event_metadata['person_type'].astext != None,
                )
                .all()
            )

            employee_ref_ids = {ref_id for ref_id, unique_ref_id in employee_results}
            logger.info(f"average_dwellzone_chart employee_ref_ids - {len(employee_ref_ids)}")

            results = (
                session.query(
                    Zone.name,
                    func.count(Events.id).label('total_customers'),
                    func.avg(cast(Events.event_metadata['duration'], Float)),
                    func.sum(cast(Events.event_metadata['duration'], Float)),
                )
                .outerjoin(Zone, Zone.id == Events.zone_id)
                .filter(
                    Events.behaviour_id == 2,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    full_event_ts.between(from_dt, to_dt),
                    Events.is_deleted == False,
                    Events.reference_no.notin_(employee_ref_ids)
                )
                .group_by(Zone.name)
                .all()
            )

            for result in results:
                
                zone_name = result[0]
                avg_sec = result[2] or 0
                total_sec = result[3] or 0

                # String formats
                hours = int(avg_sec // 3600)
                minutes = int((avg_sec % 3600) // 60)
                average_dwell_time_str = f"{hours}hr {minutes}mins" if hours else f"{minutes}mins"

                hours = int(total_sec // 3600)
                minutes = int((total_sec % 3600) // 60)
                total_dwell_time_str = f"{hours}hr {minutes}mins" if hours else f"{minutes}mins"

                # Calculations
                total_dwell_time_in_mins = round(total_sec / 60, 2)
                total_dwell_time_in_hr = round(total_sec / 3600, 2)

                if total_dwell_time_in_mins > 60:
                    total_dwell_time_unit = 'hr'
                    total_dwell_time = total_dwell_time_in_hr
                else:
                    total_dwell_time_unit = 'mins'
                    total_dwell_time = total_dwell_time_in_mins

                average_dwell_time_in_mins = round(avg_sec / 60, 2)
                average_dwell_time_in_hr = round(avg_sec / 3600, 2)

                if average_dwell_time_in_mins > 60:
                    average_dwell_time = average_dwell_time_in_hr
                    average_dwell_time_unit = 'hr'
                else:
                    average_dwell_time = average_dwell_time_in_mins
                    average_dwell_time_unit = 'mins'

                data['data'][zone_name] = {
                    'total_visitor': result[1],
                    'average_dwell_time': average_dwell_time,
                    'average_dwell_time_unit': average_dwell_time_unit,
                    'average_dwell_time_in_mins': average_dwell_time_in_mins,
                    'average_dwell_time_in_hr': average_dwell_time_in_hr,
                    'total_dwell_time_in_mins': total_dwell_time_in_mins,
                    'total_dwell_time_in_hr': total_dwell_time_in_hr,
                    'total_dwell_time': total_dwell_time,
                    'total_dwell_time_unit': total_dwell_time_unit,
                    'average_dwell_time_str': average_dwell_time_str,
                    'total_dwell_time_str': total_dwell_time_str
                }

            data['type'] = 1

        except Exception as e:
            data['msg'] = 'Average Dwell Zone chart is not Generated'
            logger.exception(f"error to average_dwellzone_chart {e}")

        finally:
            session.close()

        return data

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

            # Query for average dwell time per zone per day
            result = session.query(
                    Zone.name.label('zone_name'),
                    func.date(Events.event_date).label('date'),
                    func.avg(
                        func.cast(Events.event_metadata['duration'].astext, Float)
                    ).label('average_dwell_time'),
                    Events.reference_no, Events.unique_reference_no
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,  # Dwell zone behaviour
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2
                ) \
                .group_by(Zone.name, func.date(Events.event_date), Events.reference_no, Events.unique_reference_no) \
                .all()

            visitors_ref_ids = []
            for zone_name, date, avg_dwell_time, reference_no, unique_reference_no in result:
                visitors_ref_ids.append(reference_no)

            employee_result = session.query(
                    Events.reference_no, Events.unique_reference_no
                ) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,  # person classification behaviour
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.reference_no.in_(visitors_ref_ids),
                    Events.event_metadata['person_type'].astext != 'other',
                    Events.event_metadata['person_type'].astext != None,
                ) \
                .all()

            
            employee_ref_ids = {ref_id for ref_id, unique_ref_id in employee_result}
            valid_ref_ids = []
            
            for zone_name, date, avg_dwell_time, reference_no, unique_reference_no in result:
                if reference_no in employee_ref_ids:
                    continue
                else:
                    valid_ref_ids.append(reference_no)
                    
                if zone_name not in average_dwell_time_data_zone:
                    average_dwell_time_data_zone[zone_name] = {}
                if avg_dwell_time:
                    average_dwell_time_data_zone[zone_name][str(date)] = round(avg_dwell_time/60, 2)  # in minutes
            
            average_dwell_time_data_zone['unit'] = 'mins'

            # Query for overall average dwell time
            average_dwell_time_data = session.query(
                    func.avg(
                        func.cast(Events.event_metadata['duration'].astext, Float)
                    ).label('average_dwell_time')
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.reference_no.in_(valid_ref_ids)
                ) \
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

            # Query for total dwell time and visitor count
            total_dwell_time_results = session.query(
                    Zone,
                    Events,
                    func.cast(Events.event_metadata['duration'].astext, Float).label('duration')
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.reference_no.in_(valid_ref_ids)
                ) \
                .all()

            total_dwell_time_sec = 0
            for result_row in total_dwell_time_results:
                if result_row.duration:
                    total_dwell_time_sec += result_row.duration

            total_dwell_time_sec_org = total_dwell_time_sec
            hours = int(total_dwell_time_sec // 3600)
            minutes = int((total_dwell_time_sec % 3600) // 60)
            remaining_seconds = int(total_dwell_time_sec % 60)
            
            if hours:
                total_dwell_time = str(hours)+'hr '+str(minutes)+'mins'
            else:
                total_dwell_time = str(minutes)+'mins'

            # Total visitors (count of dwell events)
            total_visitors = len(total_dwell_time_results)

            # Query for peak hour
            hr_result = session.query(
                    func.extract('hour', Events.event_time).label('h'),
                    func.count(Events.id).label('count')
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.reference_no.in_(valid_ref_ids)
                ) \
                .group_by(func.extract('hour', Events.event_time)) \
                .order_by(func.count(Events.id).desc()) \
                .limit(1) \
                .first()

            if hr_result:
                peak_hour_data['peak_hour'] = self.convert_to_12hr_format(hr_result[0]) + ' TO ' + self.convert_to_12hr_format(hr_result[0]+1)
                peak_hour_data['total_visitors_at_peak_hour'] = hr_result[1]

            # Calculate growth percentage compared to previous day
            previous_day_from_date = from_date - datetime.timedelta(days=1)
            previous_day_to_date = to_date - datetime.timedelta(days=1)

            previous_day_total_dwell_time_data_visitor = session.query(
                    Events
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,
                    Events.is_deleted == False,
                    Events.event_date >= previous_day_from_date,
                    Events.event_date <= previous_day_to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                ) \
                .all()
            previous_day_total_dwell_time_data_visitor_ref_ids = [r.reference_no for r in previous_day_total_dwell_time_data_visitor]

            previous_day_total_dwell_time_data_emp = session.query(
                    Events.reference_no
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.event_date >= previous_day_from_date,
                    Events.event_date <= previous_day_to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.reference_no.in_(previous_day_total_dwell_time_data_visitor_ref_ids),
                    Events.event_metadata['person_type'].astext != 'other',
                    Events.event_metadata['person_type'].astext != None,
                ) \
                .all()

            previous_day_total_dwell_time_data_emp_ref_ids = [ref_id for ref_id in previous_day_total_dwell_time_data_emp]
            
            previous_day_total_dwell_time_data = 0
            
            for r in previous_day_total_dwell_time_data_visitor:
                if r.reference_no in previous_day_total_dwell_time_data_emp_ref_ids:
                    continue
                
                previous_day_total_dwell_time_data += float(r.event_metadata['duration'])

            if previous_day_total_dwell_time_data:
                growth_percentage = ((total_dwell_time_sec_org - previous_day_total_dwell_time_data) / previous_day_total_dwell_time_data) * 100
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

            # Query for hourly visitor count and total dwell time per zone
            results = session.query(
                    Zone.name.label('zone_name'),
                    func.extract("hour", Events.event_time).label('hour'),
                    func.count(Events.id).label('visitor_count'),
                    func.sum(
                        func.cast(Events.event_metadata['duration'].astext, Float)
                    ).label('total_duration'),
                    Events.reference_no, Events.unique_reference_no
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,  # Dwell zone behaviour
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2
                ) \
                .group_by(Zone.name, func.extract("hour", Events.event_time), Events.reference_no, Events.unique_reference_no) \
                .all()

            visitors_ref_ids = []
            for result in results:
                visitors_ref_ids.append(result.reference_no)

            employee_results = session.query(
                    Events.reference_no, Events.unique_reference_no
                ) \
                .filter(
                    # Events.zone_id.in_(zone_ids),
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,  # Dwell zone behaviour
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.reference_no.in_(visitors_ref_ids),
                    Events.event_metadata['person_type'].astext != 'other',
                    Events.event_metadata['person_type'].astext != None,
                ) \
                .all()
            employee_ref_ids = {ref_id for ref_id, unique_ref_id in employee_results}

            for result in results:
                if result.reference_no in employee_ref_ids:
                    continue
                zone_name_ = result.zone_name
                if zone_name_ not in data:
                    data[zone_name_] = {}
                
                data_hr = int(result.hour)
                if data_hr not in data[zone_name_]:
                    data[zone_name_][data_hr] = {'total_visitor': 0, 'total_dwell_time': 0, 'total_dwell_time_str': ''}

                data[zone_name_][data_hr]['total_visitor'] += result.visitor_count
                if result.total_duration:
                    data[zone_name_][data_hr]['total_dwell_time'] += result.total_duration

            # Fill in missing hours and format time strings
            for key in data:
                for hr in range(24):
                    if hr not in data[key]:
                        data[key][hr] = {'total_visitor': 0, 'total_dwell_time': 0, 'total_dwell_time_str': ''}
                    else:
                        hours = int(data[key][hr]['total_dwell_time'] // 3600)
                        minutes = int((data[key][hr]['total_dwell_time'] % 3600) // 60)
                        remaining_seconds = int(data[key][hr]['total_dwell_time'] % 60)
                        
                        if hours:
                            data[key][hr]['total_dwell_time_str'] = str(hours) + 'hr ' + str(minutes) + 'mins'
                        else:
                            data[key][hr]['total_dwell_time_str'] = str(minutes) + 'mins'
                        
                        data[key][hr]['total_dwell_time'] = round(data[key][hr]['total_dwell_time'] / 60, 2)
                        data[key][hr]['total_dwell_time_unit'] = 'mins'

        except Exception as e:
            logger.exception(f"error to dwellzone_customer_hr_count_graph {e}")

        finally:
            session.close()
            return data

    # def raw_logs_dwell_zone_with_emotion_data(self, page_no, page_limit, store_id, from_date, to_date, dwell_zone_category_id=None):
    #     session = self.Session()
    #     try:
    #         data = []
    #         count = 0

    #         if page_no <= 0:
    #             page_no = 1

    #         page_limit = int(page_limit) if page_limit else 10
    #         starting = int(page_no-1) * int(page_limit)

    #         # Subquery to get emotion data for each dwell event by reference_no
    #         # emotion_subquery = session.query(
    #         #     Events.reference_no,
    #         #     Events.event_metadata['emotion_durations'].label('emotion_durations'),
    #         #     Events.event_metadata['emotion_engagement'].label('emotion_engagement'),
    #         #     Events.id.label('emotion_event_id')
    #         # ).filter(
    #         #     Events.behaviour_id == 4,
    #         #     Events.is_deleted == False,
    #         #     Events.event_metadata['processing_flag'].as_integer() == 2
    #         # ).subquery()

    #         # staff_subquery = session.query(
    #         #     Events.reference_no,
    #         #     Events.event_metadata['person_type'].label('person_type'),
    #         #     Events.event_metadata['staff_interaction_flag'].label('staff_interaction_flag'),
    #         #     Events.event_metadata['first_staff_interaction_timestamp'].label('first_staff_interaction_timestamp'),
    #         #     Events.event_metadata['staff_interaction_from_timestamp'].label('staff_interaction_from_timestamp'),
    #         #     Events.event_metadata['staff_interaction_to_timestamp'].label('staff_interaction_to_timestamp'),
    #         #     Events.event_metadata['staff_interaction_duration'].label('staff_interaction_duration'),
    #         #     Events.id.label('staff_event_id')
    #         # ).filter(
    #         #     Events.behaviour_id == 6,
    #         #     Events.is_deleted == False,
    #         #     Events.event_metadata['processing_flag'].as_integer() == 2
    #         # ).subquery()

    #         # Fix staff_subquery — use distinct on reference_no to avoid duplicates
    #         staff_subquery = (session.query(
    #             Events.reference_no,
    #             Events.event_metadata['person_type'].label('person_type'),
    #             Events.event_metadata['staff_interaction_flag'].label('staff_interaction_flag'),
    #             Events.event_metadata['first_staff_interaction_timestamp'].label('first_staff_interaction_timestamp'),
    #             Events.event_metadata['staff_interaction_from_timestamp'].label('staff_interaction_from_timestamp'),
    #             Events.event_metadata['staff_interaction_to_timestamp'].label('staff_interaction_to_timestamp'),
    #             Events.event_metadata['staff_interaction_duration'].label('staff_interaction_duration'),
    #             Events.id.label('staff_event_id')
    #         ).filter(
    #             Events.behaviour_id == 6,
    #             Events.is_deleted == False,
    #             Events.event_metadata['processing_flag'].as_integer() == 2
    #         ).distinct(Events.reference_no)
    #         .order_by(Events.reference_no, Events.id.desc()) 
    #         .subquery()
    #         )

    #         # Fix emotion_subquery same way
    #         emotion_subquery = session.query(
    #             Events.reference_no,
    #             Events.event_metadata['emotion_durations'].label('emotion_durations'),
    #             Events.event_metadata['emotion_engagement'].label('emotion_engagement'),
    #             Events.id.label('emotion_event_id')
    #         ).filter(
    #             Events.behaviour_id == 4,
    #             Events.is_deleted == False,
    #             Events.event_metadata['processing_flag'].as_integer() == 2
    #         ).distinct(Events.reference_no)\
    #         .order_by(Events.reference_no, Events.id.desc())\
    #         .subquery()
            
    #         # Main query for dwell events with emotion data joined
    #         results = session.query(
    #                 Events,
    #                 Zone,
    #                 Stores,
    #                 emotion_subquery.c.emotion_durations,
    #                 emotion_subquery.c.emotion_engagement,
    #                 emotion_subquery.c.emotion_event_id,
    #                 staff_subquery.c.person_type,
    #                 staff_subquery.c.staff_interaction_flag,
    #                 staff_subquery.c.first_staff_interaction_timestamp,
    #                 staff_subquery.c.staff_interaction_from_timestamp,
    #                 staff_subquery.c.staff_interaction_to_timestamp,
    #                 staff_subquery.c.staff_interaction_duration,
    #             ) \
    #             .join(Zone, Zone.id == Events.zone_id) \
    #             .join(Stores, Stores.id == Events.store_id) \
    #             .outerjoin(emotion_subquery, Events.reference_no == emotion_subquery.c.reference_no) \
    #             .outerjoin(staff_subquery, Events.reference_no == staff_subquery.c.reference_no) \
    #             .filter(
    #                 Events.behaviour_id == 2,  # Dwell events
    #                 Events.is_deleted == False,
    #                 Events.event_date >= from_date,
    #                 Events.event_date <= to_date,
    #                 Events.store_id == store_id,
    #                 Events.event_metadata['processing_flag'].as_integer() == 2
    #             )

    #         if dwell_zone_category_id:
    #             # Filter by zone_id if category is provided (assuming category maps to zone)
    #             results = results.filter(Events.zone_id == dwell_zone_category_id)

    #         count = results.count()
    #         results = results.distinct(Events.id).order_by(Events.id.desc()).limit(page_limit).offset(starting)
    #         logger.info(f"dwell raw logs - {results.count()}")
    #         for result in results:
    #             dwell_event = result.Events
                
    #             # Extract duration from event_metadata
    #             duration_seconds = 0
    #             from_time_str = ''
    #             to_time_str = ''
                
    #             if dwell_event.event_metadata:
    #                 duration_seconds = dwell_event.event_metadata.get('duration', 0)
    #                 from_time_str = dwell_event.event_metadata.get('from_time', '')
    #                 to_time_str = dwell_event.event_metadata.get('to_time', '')
                
    #             # Format duration
    #             hours = int(duration_seconds // 3600)
    #             minutes = int((duration_seconds % 3600) // 60)
    #             seconds = duration_seconds % 60
                
    #             if hours:
    #                 duration = f'{hours}H {minutes}M {seconds:.1f}S'
    #             elif minutes:
    #                 duration = f'{minutes}M {seconds:.1f}S'
    #             else:
    #                 duration = f'{seconds:.1f}S'
                
    #             # Parse start and end times from metadata
    #             start_date = ''
    #             start_time = ''
    #             end_date = ''
    #             end_time = ''
                
    #             if from_time_str:
    #                 try:
    #                     from_datetime = datetime.datetime.fromisoformat(from_time_str)
    #                     start_date = from_datetime.strftime('%Y-%m-%d')
    #                     start_time = from_datetime.strftime('%H:%M:%S')
    #                 except:
    #                     start_date = str(dwell_event.event_date.date()) if dwell_event.event_date else ''
    #                     start_time = str(dwell_event.event_time) if dwell_event.event_time else ''
                
    #             if to_time_str:
    #                 try:
    #                     to_datetime = datetime.datetime.fromisoformat(to_time_str)
    #                     end_date = to_datetime.strftime('%Y-%m-%d')
    #                     end_time = to_datetime.strftime('%H:%M:%S')
    #                 except:
    #                     end_date = str(dwell_event.event_date.date()) if dwell_event.event_date else ''
    #                     end_time = str(dwell_event.event_time) if dwell_event.event_time else ''
                
    #             # Process emotion data
    #             emotion_durations = {}
    #             emotion_engagement = None
    #             emotion_duration_percentage = {}
    #             emotion_log_id = result.emotion_event_id
                
    #             if result.emotion_durations:
    #                 # emotion_durations is already a dict from JSONB
    #                 if isinstance(result.emotion_durations, str):
    #                     emotion_durations = eval(result.emotion_durations)
    #                 else:
    #                     emotion_durations = result.emotion_durations
                    
    #                 emotion_engagement = result.emotion_engagement
                    
    #                 if emotion_durations:
    #                     total_duration = sum(emotion_durations.values())
    #                     if total_duration > 0:
    #                         for emo, ts in emotion_durations.items():
    #                             emotion_duration_percentage[emo] = str(round(ts / total_duration * 100, 2)) + '%'

    #             dash_image_path = image_util.get_image_url(eval(dwell_event.image_paths)[0], thumbnail=False) or ""
    #             dash_image_path_thumbnail = image_util.get_image_url(eval(dwell_event.image_paths)[0], thumbnail=True) or ""

    #             data.append({
    #                 'dwell_zone_log_id': dwell_event.id,
    #                 'emotion_log_id': emotion_log_id,
    #                 'start_date': start_date,
    #                 'start_time': start_time,
    #                 'end_date': end_date,
    #                 'end_time': end_time,
    #                 'duration': duration,
    #                 'zone_name': result.Zone.name,
    #                 'image': dash_image_path,
    #                 'image_thumbnail': dash_image_path_thumbnail,
    #                 'emotion_duration_percentage': emotion_duration_percentage,
    #                 'emotion_engagement': emotion_engagement,
    #                 'staff_interaction_flag': result.staff_interaction_flag,
    #                 'first_staff_interaction_timestamp': result.first_staff_interaction_timestamp,
    #                 'staff_interaction_from_timestamp': result.staff_interaction_from_timestamp,
    #                 'staff_interaction_to_timestamp': result.staff_interaction_to_timestamp,
    #                 'staff_interaction_duration': result.staff_interaction_duration,
    #             })

    #     except Exception as e:
    #         logger.exception(f'error in raw_logs_dwell_zone_with_emotion_data - {e}')

    #     finally:
    #         session.close()
    #         return count, data

    def raw_logs_dwell_zone_with_emotion_data(self, page_no, page_limit, store_id, from_date, to_date, dwell_zone_category_id=None):
        session = self.Session()
        try:
            data = []
            count = 0

            if page_no <= 0:
                page_no = 1

            page_limit = int(page_limit) if page_limit else 10
            starting = int(page_no - 1) * int(page_limit)

            # ── Base filter for main events (reused in subqueries too) ────────────
            base_filters = [
                Events.behaviour_id == 2,
                Events.is_deleted == False,
                Events.event_date >= from_date,
                Events.event_date <= to_date,
                Events.store_id == store_id,
                Events.event_metadata['processing_flag'].as_integer() == 2
            ]
            if dwell_zone_category_id:
                base_filters.append(Events.zone_id == dwell_zone_category_id)

            # ── Get reference_nos in date range first (narrow subqueries scope) ───
            ref_nos_subquery = session.query(
                Events.reference_no
            ).filter(*base_filters).subquery()

            # ── Emotion subquery — filtered to only relevant reference_nos ────────
            emotion_subquery = session.query(
                Events.reference_no,
                Events.event_metadata['emotion_durations'].label('emotion_durations'),
                Events.event_metadata['emotion_engagement'].label('emotion_engagement'),
                Events.id.label('emotion_event_id')
            ).filter(
                Events.behaviour_id == 4,
                Events.is_deleted == False,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.reference_no.in_(ref_nos_subquery)   # ← scoped to relevant refs
            ).distinct(Events.reference_no)\
            .order_by(Events.reference_no, Events.id.desc())\
            .subquery()

            # ── Staff subquery — filtered to only relevant reference_nos ──────────
            staff_subquery = session.query(
                Events.reference_no,
                Events.event_metadata['person_type'].label('person_type'),
                Events.event_metadata['staff_interaction_flag'].label('staff_interaction_flag'),
                Events.event_metadata['first_staff_interaction_timestamp'].label('first_staff_interaction_timestamp'),
                Events.event_metadata['staff_interaction_from_timestamp'].label('staff_interaction_from_timestamp'),
                Events.event_metadata['staff_interaction_to_timestamp'].label('staff_interaction_to_timestamp'),
                Events.event_metadata['staff_interaction_duration'].label('staff_interaction_duration'),
                Events.id.label('staff_event_id')
            ).filter(
                Events.behaviour_id == 6,
                Events.is_deleted == False,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.reference_no.in_(ref_nos_subquery)   # ← scoped to relevant refs
            ).distinct(Events.reference_no)\
            .order_by(Events.reference_no, Events.id.desc())\
            .subquery()

            # ── Main query ────────────────────────────────────────────────────────
            main_query = session.query(
                Events,
                Zone,
                Stores,
                emotion_subquery.c.emotion_durations,
                emotion_subquery.c.emotion_engagement,
                emotion_subquery.c.emotion_event_id,
                staff_subquery.c.person_type,
                staff_subquery.c.staff_interaction_flag,
                staff_subquery.c.first_staff_interaction_timestamp,
                staff_subquery.c.staff_interaction_from_timestamp,
                staff_subquery.c.staff_interaction_to_timestamp,
                staff_subquery.c.staff_interaction_duration,
            )\
            .join(Zone, Zone.id == Events.zone_id)\
            .join(Stores, Stores.id == Events.store_id)\
            .outerjoin(emotion_subquery, Events.reference_no == emotion_subquery.c.reference_no)\
            .outerjoin(staff_subquery, Events.reference_no == staff_subquery.c.reference_no)\
            .filter(*base_filters)

            # ── Single count query (no second .count() call) ──────────────────────
            count = session.query(func.count(Events.id))\
                .filter(*base_filters)\
                .scalar()

            # ── Paginated fetch ───────────────────────────────────────────────────
            #Events.id.desc()
            rows = main_query.order_by(
                Events.id.desc(), Events.event_date.desc(), Events.event_time.desc()
                ).distinct(Events.id).limit(page_limit).offset(starting).all()

            logger.info(f"dwell raw logs - fetched {len(rows)} rows, total count {count}")

            # ── Process rows ──────────────────────────────────────────────────────
            for result in rows:
                dwell_event = result.Events

                duration_seconds = 0
                from_time_str = ''
                to_time_str = ''

                if dwell_event.event_metadata:
                    duration_seconds = dwell_event.event_metadata.get('duration', 0)
                    from_time_str = dwell_event.event_metadata.get('from_time', '')
                    to_time_str = dwell_event.event_metadata.get('to_time', '')

                # Format duration
                hours = int(duration_seconds // 3600)
                minutes = int((duration_seconds % 3600) // 60)
                seconds = duration_seconds % 60

                if hours:
                    duration = f'{hours}H {minutes}M {seconds:.1f}S'
                elif minutes:
                    duration = f'{minutes}M {seconds:.1f}S'
                else:
                    duration = f'{seconds:.1f}S'

                # Parse start/end times
                start_date = start_time = end_date = end_time = ''

                if from_time_str:
                    try:
                        from_datetime = datetime.datetime.fromisoformat(from_time_str)
                        start_date = from_datetime.strftime('%Y-%m-%d')
                        start_time = from_datetime.strftime('%H:%M:%S')
                    except:
                        start_date = str(dwell_event.event_date.date()) if dwell_event.event_date else ''
                        start_time = str(dwell_event.event_time) if dwell_event.event_time else ''

                if to_time_str:
                    try:
                        to_datetime = datetime.datetime.fromisoformat(to_time_str)
                        end_date = to_datetime.strftime('%Y-%m-%d')
                        end_time = to_datetime.strftime('%H:%M:%S')
                    except:
                        end_date = str(dwell_event.event_date.date()) if dwell_event.event_date else ''
                        end_time = str(dwell_event.event_time) if dwell_event.event_time else ''

                # Process emotion data
                emotion_durations = {}
                emotion_engagement = None
                emotion_duration_percentage = {}
                emotion_log_id = result.emotion_event_id

                if result.emotion_durations:
                    emotion_durations = result.emotion_durations \
                        if not isinstance(result.emotion_durations, str) \
                        else json.loads(result.emotion_durations)   # json.loads instead of eval

                    emotion_engagement = result.emotion_engagement

                    if emotion_durations:
                        total_duration = sum(emotion_durations.values())
                        if total_duration > 0:
                            emotion_duration_percentage = {
                                emo: str(round(ts / total_duration * 100, 2)) + '%'
                                for emo, ts in emotion_durations.items()
                            }

                # image_paths — use json.loads instead of eval
                # try:
                #     image_paths = json.loads(dwell_event.image_paths) \
                #         if isinstance(dwell_event.image_paths, str) \
                #         else dwell_event.image_paths
                #     first_image = image_paths[0]
                # except:
                #     first_image = ""

                # dash_image_path = image_util.get_image_url(first_image, thumbnail=False) or ""
                # dash_image_path_thumbnail = image_util.get_image_url(first_image, thumbnail=True) or ""
                
                dash_image_path = image_util.get_image_url(eval(dwell_event.image_paths)[0], thumbnail=False) or ""
                dash_image_path_thumbnail = image_util.get_image_url(eval(dwell_event.image_paths)[0], thumbnail=True) or ""

                data.append({
                    'dwell_zone_log_id': dwell_event.id,
                    'emotion_log_id': emotion_log_id,
                    'start_date': start_date,
                    'start_time': start_time,
                    'end_date': end_date,
                    'end_time': end_time,
                    'duration': duration,
                    'zone_name': result.Zone.name,
                    'image': dash_image_path,
                    'image_thumbnail': dash_image_path_thumbnail,
                    'emotion_duration_percentage': emotion_duration_percentage,
                    'emotion_engagement': emotion_engagement,
                    'staff_interaction_flag': result.staff_interaction_flag,
                    'first_staff_interaction_timestamp': result.first_staff_interaction_timestamp,
                    'staff_interaction_from_timestamp': result.staff_interaction_from_timestamp,
                    'staff_interaction_to_timestamp': result.staff_interaction_to_timestamp,
                    'staff_interaction_duration': result.staff_interaction_duration,
                    'metadata': result.Events.event_metadata
                })

        except Exception as e:
            logger.exception(f'error in raw_logs_dwell_zone_with_emotion_data - {e}')

        finally:
            session.close()
            return count, data
        
    def get_store_details(self,organization_id):
        session = self.Session()
        data = []

        try:
            if not organization_id:
                result = session.query(Stores.id,Stores.name,Organizations.id,Organizations.name)\
                        .join(Organizations, Organizations.id==Stores.organization_id)\
                            .filter(Stores.is_deleted==False)\
                        .all()

            else:
                result = session.query(Stores.id,Stores.name,Organizations.id,Organizations.name)\
                        .join(Organizations, Organizations.id==Stores.organization_id)\
                            .filter(Stores.is_deleted==False)\
                        .filter(Stores.organization_id == organization_id).all()

            for st_id,st_name,org_id,org_name in result:
                data.append({"store_label":st_name,"store_value":st_id,"organization_label":org_name,"organization_value":org_id})

        except Exception as e:
            logger.exception(f"Failed to get store details {e}")
            session.rollback()

        finally:
            session.close()
            return data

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

    def get_feedback_cards_1(self, store_id, from_date, to_date, with_open_feedbacks=False):
        try:
            data = {
                'type': 0,
                'total_rating_count': 0,
                'total_postive_rating_count': 0,
                'total_negative_rating_count': 0,
                'average_ratings': 0
            }
            session = self.Session()
            with_open_feedbacks = True

            results = session.query(FeedbackAnswers)\
                    .filter(FeedbackAnswers.store_id==store_id)\
                    .filter(FeedbackAnswers.timestamp>=from_date)\
                    .filter(FeedbackAnswers.timestamp<=to_date)

            if with_open_feedbacks:
                results = results.filter(FeedbackAnswers.is_open_feedback==True)\
                    .filter(FeedbackAnswers.is_processed==True)
            else:
                results = results.filter(FeedbackAnswers.is_open_feedback==False)

            results = results.all()

            total_rating = 0
            for result in results:
                data['total_rating_count'] += 1
                rating_id = 0
                
                if not result.is_open_feedback:
                    if result.rating_id:
                        rating_id = result.rating_id
                else:
                    if result.customer_feedback_sentiment:
                        rating_id = result.customer_feedback_sentiment

                total_rating += rating_id

                if rating_id>=3:
                    data['total_postive_rating_count'] += 1
                else:
                    data['total_negative_rating_count'] += 1
            
            if data['total_rating_count']:
                data['average_ratings'] = total_rating/data['total_rating_count']
            else:
                data['average_ratings'] = 0
            data['type'] = 1

        except Exception as e:
            logger.exception(f'error in get_feedback_cards_1 - {e}')

        finally:
            session.close()
            return data

    def get_feedback_charts_1(self, store_id, from_date, to_date, with_open_feedbacks=False):
        try:
            data = {
                'type': 0,
                'all_ratings':{'1':0, '2':0, '3':0, '4':0, '5':0},
                'feedback_counts':{'other':0},
                'question_data': {}
            }
            session = self.Session()
            feedback_questions = {}
            with_open_feedbacks = True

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
                    .filter(FeedbackAnswers.timestamp<=to_date)

            if with_open_feedbacks:
                results = results.filter(FeedbackAnswers.is_open_feedback==True)\
                    .filter(FeedbackAnswers.is_processed==True)
            else:
                results = results.filter(FeedbackAnswers.is_open_feedback==False)

            results = results.all()

            for result in results:
                if not result.is_open_feedback:
                    if result.rating_id == 0 and not result.rating_id:
                        continue
                        
                    # logger.info(f"?? - result.rating_id, {result.rating_id, type(result.rating_id)}")
                    data['all_ratings'][str(result.rating_id)] += 1

                    if result.question_ids:
                        question_ids = result.question_ids.replace(' ','')
                        question_ids = question_ids.split(',')

                        for question_id in question_ids:
                            if question_id not in data['feedback_counts']:
                                data['feedback_counts'][question_id] = 0

                            data['feedback_counts'][question_id] += 1

                else:
                    if result.customer_feedback_sentiment:
                        data['all_ratings'][str(result.customer_feedback_sentiment)] += 1

                        if result.question_ids:

                            question_ids = result.question_ids.replace(' ','')
                            question_ids = question_ids.split(',')

                            for question_id in question_ids:
                                if question_id not in data['feedback_counts']:
                                    data['feedback_counts'][question_id] = 0

                                data['feedback_counts'][question_id] += 1

                        else:
                            data['feedback_counts']['other'] += 1


            data['type'] = 1

        except Exception as e:
            logger.exception(f'error in get_feedback_charts_1 - {e}')

        finally:
            session.close()
            return data

    def get_feedback_graphs_1(self, store_id, from_date, to_date, with_open_feedbacks=False):
        try:
            with_open_feedbacks = True
            data = {'type':0, 'data':{}}
            session = self.Session()
            results = session.query(FeedbackAnswers)\
                    .filter(FeedbackAnswers.store_id==store_id)\
                    .filter(FeedbackAnswers.timestamp>=from_date)\
                    .filter(FeedbackAnswers.timestamp<=to_date)

            if with_open_feedbacks:
                results = results.filter(FeedbackAnswers.is_open_feedback==True)\
                    .filter(FeedbackAnswers.is_processed==True)
            else:
                results = results.filter(FeedbackAnswers.is_open_feedback==False)

            results = results.all()
            
            # print(len(results), from_date, to_date)
            for result in results:
                date_str = str(result.timestamp.date())

                if date_str not in data['data']:
                    data['data'][date_str] = {'average_ratings':0, 'total_count_ratings':0, 'total_rating':0}

                data['data'][date_str]['total_rating'] += 1
                if result.is_open_feedback:
                    if result.customer_feedback_sentiment:
                        data['data'][date_str]['total_count_ratings'] += result.customer_feedback_sentiment
                else:
                    data['data'][date_str]['total_count_ratings'] += result.rating_id

            for key, val in data['data'].items():
                val['average_ratings'] = val['total_count_ratings']/val['total_rating']

            data['type'] = 1

        except Exception as e:
            logger.exception(f'error in get_feedback_graphs_1 - {e}')

        finally:
            session.close()
            return data

    def get_all_feedbacks(self, store_id, from_date, to_date, with_open_feedbacks=False):
        try:
            session = self.Session()

            data = {'type':0, 'data':{'1':{}, '2':{}, '3':{}, '4':{}, '5':{}, 'other':{}}, 'question_data':{}}

            data['question_data'] = {}
            questions = session.query(FeedbackQuestions).all()
            for question in questions:
                data['question_data'][question.id] = question.question

            results = session.query(FeedbackAnswers)\
                    .filter(FeedbackAnswers.store_id==store_id)\
                    .filter(func.date(FeedbackAnswers.timestamp)>=from_date)\
                    .filter(func.date(FeedbackAnswers.timestamp)<=to_date)

            if with_open_feedbacks:
                results = results.filter(FeedbackAnswers.is_open_feedback==True)\
                    .filter(FeedbackAnswers.is_processed==True)
            else:
                results = results.filter(FeedbackAnswers.is_open_feedback==False)

            results = results.all()

            for result in results:
                feedbacks = []
                
                if result.is_open_feedback:

                    if result.question_ids:
                        
                        for question_id in result.question_ids.split(','):
                            feedbacks.append(data['question_data'][int(question_id)])
                            
                        if result.customer_feedback_sentiment:
                            data['data'][str(result.customer_feedback_sentiment)][result.id] = {'timestamp':result.timestamp.isoformat(), 'feedbacks':feedbacks}

                    else:
                        feedbacks.append(result.customer_feedback_summary)

                        data['data']['other'][result.id] = {'timestamp':result.timestamp.isoformat(), 'feedbacks':feedbacks}

                else:
                    if result.question_ids:

                        for question_id in result.question_ids.split(','):
                            feedbacks.append(data['question_data'][int(question_id)])

                    data['data'][str(result.rating_id)][result.id] = {'timestamp':result.timestamp.isoformat(), 'feedbacks':feedbacks}

            data['type'] = 1

        except Exception as e:
            session.rollback()
            logger.exception(f'error in get_all_feedbacks - {e}')

        finally:
            session.close()
            return data


    def add_person_type(self, name, embedding_data):
        session = self.Session()
        try:
            saved_data = []
            
            for filename, embedding_list in embedding_data.items():
                
                # CRITICAL LINE: This turns [] into the string "[]"
                # If this line is missing, the DB might save NULL or crash.
                embedding_str = json.dumps(embedding_list) 
                
                new_person = PersonType(
                    person_type_name=name,
                    embedding=embedding_str, # Saves "[]" if empty
                    image_path=filename
                )
                session.add(new_person)
                saved_data.append({'name': name, 'image': filename, 'embedding': embedding_list})
            
            session.commit()
            return True, "Person type added successfully", saved_data
            
        except Exception as e:
            logger.exception(f'Failed to add person type: {e}')
            session.rollback()
            return False, f"Failed to add person type: {str(e)}", []
        finally:
            session.close()


    def get_all_person_types(self):
        session = self.Session()
        try:
            # 1. Update SQL to select 'embedding' (Index 3)
            result = session.execute(text("SELECT id, person_type_name, image_path, embedding FROM person_type"))
            rows = result.fetchall()
            
            data = []
            for row in rows:
                # Convert the stored string "[]" back into a real list []
                # If the DB has NULL, default to empty list
                emb_str = row[3] if row[3] else "[]"
                try:
                    emb_list = json.loads(emb_str)
                except:
                    emb_list = []

                data.append({
                    'id': row[0],
                    'usertype': row[1],
                    'image_path': row[2],
                    'embedding': emb_list  # <--- Added this field
                })
            return True, "Data fetched", data
            
        except Exception as e:
            logger.exception(f"Fetch error: {e}")
            return False, str(e), []
        finally:
            session.close()

    def delete_person_type(self, person_type_name):
        """
        Delete all person_type records matching the given name.
        Returns: (status, message, person_type_name, image_paths)
        """
        session = self.Session()
        try:
            # Query all records with this person_type_name
            records = session.query(PersonType).filter(
                PersonType.person_type_name == person_type_name
            ).all()
            
            if not records:
                return False, f"Person type '{person_type_name}' not found", None, []
            
            # Collect all image paths for filesystem cleanup
            image_paths = [record.image_path for record in records]
            
            # Delete all records
            for record in records:
                session.delete(record)
            
            session.commit()
            
            return True, f"Person type '{person_type_name}' deleted successfully", person_type_name, image_paths
            
        except Exception as e:
            logger.exception(f"Failed to delete person type: {e}")
            session.rollback()
            return False, f"Failed to delete person type: {str(e)}", None, []
        finally:
            session.close()

    def update_person_type(self, old_name, new_name=None, embedding_data=None, remove_image_ids=None):
        """
        Update a person type with support for:
        - Renaming (old_name -> new_name)
        - Adding new images (embedding_data)
        - Removing specific images (remove_image_ids)
        
        Returns: (status, message, result_dict)
        result_dict contains: {
            'renamed': bool,
            'old_name': str,
            'new_name': str,
            'old_directory': str,  # for filesystem rename
            'new_directory': str,  # for filesystem rename
            'added_count': int,
            'removed_count': int,
            'removed_paths': [str]  # for filesystem deletion
        }
        """
        session = self.Session()
        try:
            # Validate that the person type exists
            existing = session.query(PersonType).filter(
                PersonType.person_type_name == old_name
            ).first()
            
            if not existing:
                return False, f"Person type '{old_name}' not found", {}
            
            result = {
                'renamed': False,
                'old_name': old_name,
                'new_name': old_name,
                'old_directory': None,
                'new_directory': None,
                'added_count': 0,
                'removed_count': 0,
                'removed_paths': []
            }
            
            # 1. REMOVE IMAGES (if requested)
            if remove_image_ids and len(remove_image_ids) > 0:
                records_to_remove = session.query(PersonType).filter(
                    PersonType.id.in_(remove_image_ids),
                    PersonType.person_type_name == old_name
                ).all()
                
                if records_to_remove:
                    removed_paths = [record.image_path for record in records_to_remove]
                    for record in records_to_remove:
                        session.delete(record)
                    
                    result['removed_count'] = len(removed_paths)
                    result['removed_paths'] = removed_paths
            
            # 2. RENAME (if requested)
            if new_name and new_name != old_name:
                # Check if new_name already exists
                conflict = session.query(PersonType).filter(
                    PersonType.person_type_name == new_name
                ).first()
                
                if conflict:
                    session.rollback()
                    return False, f"Person type '{new_name}' already exists", {}
                
                # Update all records with the old name
                records_to_rename = session.query(PersonType).filter(
                    PersonType.person_type_name == old_name
                ).all()
                
                # Track file renaming mapping: old_path -> new_path
                file_rename_map = {}
                
                for idx, record in enumerate(records_to_rename):
                    record.person_type_name = new_name
                    
                    # Get old path and construct new path with new naming convention
                    old_path = record.image_path
                    
                    # Extract file extension
                    file_ext = os.path.splitext(old_path)[1]  # e.g., '.png'
                    
                    # Create new filename: new_name_index.ext
                    new_filename = f'{new_name}_{idx}{file_ext}'
                    new_path = f'./data/person_types/{new_name}/{new_filename}'
                    
                    # Normalize paths for consistency
                    new_path = new_path.replace('\\', '/')
                    
                    # Store mapping for filesystem operations
                    file_rename_map[old_path] = new_path
                    
                    # Update database record
                    record.image_path = new_path
                
                result['renamed'] = True
                result['new_name'] = new_name
                result['old_directory'] = f'./data/person_types/{old_name}/'
                result['new_directory'] = f'./data/person_types/{new_name}/'
                result['file_rename_map'] = file_rename_map  # Add this for filesystem operations
            
            # 3. ADD IMAGES (if requested)
            if embedding_data and len(embedding_data) > 0:
                # Use new_name if renamed, otherwise use old_name
                target_name = new_name if (new_name and new_name != old_name) else old_name
                
                for filename, embedding_list in embedding_data.items():
                    embedding_str = json.dumps(embedding_list)
                    
                    new_person = PersonType(
                        person_type_name=target_name,
                        embedding=embedding_str,
                        image_path=filename
                    )
                    session.add(new_person)
                    result['added_count'] += 1
            
            session.commit()
            
            # Build success message
            operations = []
            if result['renamed']:
                operations.append(f"renamed to '{new_name}'")
            if result['added_count'] > 0:
                operations.append(f"added {result['added_count']} image(s)")
            if result['removed_count'] > 0:
                operations.append(f"removed {result['removed_count']} image(s)")
            
            message = f"Person type updated: {', '.join(operations)}" if operations else "No changes made"
            
            return True, message, result
            
        except Exception as e:
            logger.exception(f"Failed to update person type: {e}")
            session.rollback()
            return False, f"Failed to update person type: {str(e)}", {}
        finally:
            session.close()

    def add_open_feedbacks(self, store_id, feedback_data, feedback_summary, feedback_sentiment, pre_defined_feedback_ids):
        try:
            feedback_id = None
            session = self.Session()

            if pre_defined_feedback_ids:
                feedback = FeedbackAnswers(store_id=store_id, question_ids=pre_defined_feedback_ids,
                                            is_open_feedback=True, customer_feedback=feedback_data,
                                            customer_feedback_summary=feedback_summary, customer_feedback_sentiment=feedback_sentiment
                )

            else:
                feedback = FeedbackAnswers(store_id=store_id, 
                        is_open_feedback=True, customer_feedback=feedback_data, 
                        customer_feedback_summary=feedback_summary, customer_feedback_sentiment=feedback_sentiment
                        )

            session.add(feedback)
            session.commit()
            feedback_id = feedback.id

        except Exception as e:
            session.rollback()
            logger.exception(f'error in add_open_feedbacks - {e}')

        finally:
            session.close()
            return feedback_id

    def get_open_feedbacks(self, store_id, page_no, page_limit, rating):
        try:
            session = self.Session()

            data = {'type':0, 'data':[], 'total_count':0}

            questions = {}
            results = session.query(FeedbackQuestions).all()
            for result in results:
                questions[result.id] = {'feedback': result.question, 'rating_id': result.rating_id}

            answers = session.query(FeedbackAnswers).filter(FeedbackAnswers.store_id==store_id)\
                        .filter(FeedbackAnswers.is_open_feedback==True)\
                        .filter(FeedbackAnswers.is_processed==True)

            if rating:
                answers = answers.filter(FeedbackAnswers.customer_feedback_sentiment==rating)

            data['total_count'] = answers.count()

            answers = answers.order_by(FeedbackAnswers.id.desc()).limit(page_limit).offset(page_no*page_limit).all()

            for answer in answers:

                # if answer.customer_feedback_sentiment not in data['data']:
                #     data['data'][answer.customer_feedback_sentiment] = {}

                pre_defined_feedbacks = {}

                if answer.question_ids:
                    question_ids = answer.question_ids.split(',')
                    
                    for x in question_ids:
                        # logger.info(f"?? - x - {x}")
                        x = "".join(filter(str.isdigit, x))
                        pre_defined_feedbacks[int(x)] = questions[int(x)]

                # data['data'][answer.customer_feedback_sentiment][answer.id] = {"summary": answer.customer_feedback_summary,
                #                                                         "timestamp": answer.timestamp.isoformat(),
                #                                                         "pre_defined_feedbacks": pre_defined_feedbacks,
                # }

                data['data'].append(
                    {
                        "summary": answer.customer_feedback_summary,
                        "timestamp": answer.timestamp.isoformat(),
                        "pre_defined_feedbacks": pre_defined_feedbacks,
                        "raw_customer_feedback": answer.customer_feedback,
                        "rating_id": answer.customer_feedback_sentiment
                    }
                )

            data['type'] = 1

        except Exception as e:
            session.rollback()
            logger.exception(f'error in get_open_feedbacks - {e}')

        finally:
            session.close()
            return data

    def get_all_embeddings(self, from_id=0):
        try:
            all_embeddings = []
            users = []
            employee_ids = []
            blacklisted = []
            last_id = from_id

            session = self.Session()
            if False:
                result = engine.execute(f'SELECT * FROM embeddings WHERE embedding_id > {from_id}')
            else:
                with engine.begin() as conn:
                    result = conn.execute(text(f'SELECT * FROM embeddings WHERE embedding_id > {from_id}'))

            for row in result:
                user_id = row[2]
                user_result = session.query(RegisteredUsers).get(user_id)
                if not user_result:
                    continue
                    
                emb = list(row[3:])
                all_embeddings.append(emb)
                users.append(user_result.name)
                employee_ids.append(user_result.employee_id)
                blacklisted.append(user_result.blacklist)
                last_id = row[0]

        except Exception as e:
            logger.exception(f"Error in get_all_embeddings - {e}")
        
        finally:
            session.close()
            return np.array(all_embeddings), users, employee_ids, blacklisted, last_id

    def get_person_embeddings(self):
        session = self.Session()
        
        person_type = []
        employee_embeddings = []
        try:
            result = session.query(PersonType)
                
            for row in result:
                if row.embedding is not None:
                    embedding = eval(row.embedding)
                    employee_embeddings.append(embedding)
                    person_type.append(row.person_type_name)
        except Exception as e:
            logger.exception(f'Failed to get employee embeddings - {e}')
            session.rollback()
            
        session.close()
        return employee_embeddings, person_type

    def get_unprocessed_data_logs(self, store_id=None, limit=100):
        try:
            session = self.Session()
            result = session.query(Events).filter(Events.event_metadata['processing_flag'].as_integer() == 1)\
                .filter(Events.is_deleted == False)
                
            if store_id:
                result = result.filter(Events.store_id==store_id)
            
            result = result\
                .order_by(Events.id)\
                .limit(limit)\
                .all()

            logs = []
            for row in result:
                logs.append(row.__dict__)

            return logs
        except Exception as e:
            logger.exception(f"Failed to get_unprocessed_data_logs - {e}")
            return []
        finally:
            session.close()

    def get_unprocessed_data_logs_v3(self, store_id=None, limit=100):
        try:
            session = self.Session()
            result = session.query(Events).filter(Events.event_metadata['processing_flag'].as_integer() == 1)\
                .filter(Events.is_deleted == False)
                
            if store_id:
                result = result.filter(Events.store_id==store_id)
            
            result = result\
                .order_by(Events.id)\
                .all()

            logs = []
            for row in result:
                if row.image_paths:
                    image_paths = eval(row.image_paths)
                    image_saved_flag = []
                    for img_path in image_paths:
                        image_saved_flag.append(os.path.exists(os.path.join("data", "img", img_path)))

                    if all(image_saved_flag):
                        logs.append(row.__dict__)
            
            if limit:
                logs = logs[:limit]
                        
            return logs
        except Exception as e:
            logger.exception(f"Failed to get_unprocessed_data_logs_v3 - {e}")
            return []
        finally:
            session.close()

    def get_unprocessed_data_logs_v2(self, store_id, limit=100):
        try:
            session = self.Session()

            # Subquery: get all reference_nos that have at least one event with behaviour_id=1
            reference_nos_with_behaviour_1 = session.query(Events.reference_no)\
                .filter(Events.behaviour_id == 1)\
                .filter(Events.is_deleted == False)\
                .filter(Events.reference_no != None)\
                .filter(Events.store_id==store_id)\
                .distinct()\
                .subquery()

            # Main query: processing_flag=1 AND person (reference_no) exists in subquery
            result = session.query(Events)\
                .filter(Events.event_metadata['processing_flag'].as_integer() == 1)\
                .filter(Events.is_deleted == False)\
                .filter(Events.reference_no.in_(reference_nos_with_behaviour_1))\
                .filter(Events.store_id==store_id)\
                .order_by(Events.id)\
                .limit(limit)\
                .all()

            logs = []
            for row in result:
                logs.append(row.__dict__)
            return logs

        except Exception as e:
            logger.exception(f"Failed to get_unprocessed_data_logs - {e}")
            return []
        
        finally:
            session.close()
            
    def mark_zone_log_as_processed(self, log_id, process_flag, metadata):
        session = self.Session()
        try:
            row = session.query(Events).filter(Events.id == log_id).first()
            if not row:
                return False

            if process_flag:
                metadata['processing_flag'] = 2
                row.event_metadata = metadata
            else:
                metadata = row.event_metadata
                metadata['processing_flag'] = 2
                row.event_metadata = metadata

            session.commit()
            return True

        except Exception as e:
            session.rollback()
            logger.exception(f"Failed to mark_zone_log_as_processed - {e}")
            return False

        finally:
            session.close()

    def check_event_by_reference_no_and_behaviour(self, reference_no, behaviour_id):
        if not reference_no:
            return False
        try:
            session = self.Session()
            query = session.query(Events).filter(
                Events.reference_no == reference_no,
                Events.behaviour_id == behaviour_id,
                Events.is_deleted == False
            )
            # if behaviour_id == 1:
            #     query = query.filter(Events.event_metadata['direction'].as_integer() == 0)
            exists = query.first() is not None
            return exists
        except Exception as e:
            logger.exception(f"Failed to check_event_by_reference_no_and_behaviour - {e}")
            return False
        finally:
            session.close()

    def add_camera_log(self, camera_id, store_id, offline_timestamp, online_timestamp, duration, camera_status):
        try:
            session = self.Session()
            camera_log_id = None

            camera_log = CameraLogs(
                camera_id=camera_id,
                store_id=store_id,
                offline_timestamp=offline_timestamp,
                online_timestamp=online_timestamp,
                duration=duration,
                camera_status=camera_status
            )

            session.add(camera_log)
            session.commit()
            camera_log_id = camera_log.id

            #update the current_camera_status in Camera table
            camera_data = session.query(Camera).get(camera_id)
            if camera_data:
                camera_data.current_camera_status = camera_status
            session.commit()

        except Exception as e:
            session.rollback()
            logger.exception(f"Failed to add_camera_log - {e}")

        finally:
            session.close()
            return camera_log_id

    def get_camera_current_status_by_store_id(self, store_id):
        try:
            output = []
            session = self.Session()
            data = session.query(Camera)\
                    .filter(Camera.is_deleted==False)\
                    .filter(Camera.store_id==store_id)\
                    .all()

            for datum in data:
                output.append({
                    "id": datum.id,
                    "name": datum.name,
                    "ip_address": datum.ip_address,
                    "device_id": datum.device_id,
                    "rtsp_url": datum.rtsp_url,
                    "current_camera_status": datum.current_camera_status
                })

        except Exception as e:
            logger.exception(f"get_camera_current_status error - {e}")

        finally:
            session.close()
            return output

    def get_unprocessed_open_feedbacks(self):
        try:
            session = self.Session()

            result = session.query(FeedbackAnswers).filter(FeedbackAnswers.is_open_feedback==True, \
                                        FeedbackAnswers.is_processed==False, \
                                        FeedbackAnswers.audio_filename!=None, \
                                        ).first()

            return result

        except Exception as e:
            logger.exception(f"get_unprocessed_open_feedbacks error - {e}")
            return None

        finally:
            session.close()

    def mark_feedback_as_processed(self, feedback_id):
        session = self.Session()
        try:
            feedback = session.query(FeedbackAnswers).get(feedback_id)
            if not feedback:
                return False

            feedback.is_processed = True
            session.commit()
            return True

        except Exception as e:
            session.rollback()
            logger.exception(f"mark_feedback_as_processed error - {e}")
            return False

        finally:
            session.close()

    def add_open_feedbacks_with_audio(self, store_id, feedback_data, audio_filename=None):
        try:
            feedback_id = None
            session = self.Session()

            feedback = FeedbackAnswers(store_id=store_id, 
                    is_open_feedback=True, customer_feedback=feedback_data, 
                    audio_filename=audio_filename
                    )

            session.add(feedback)
            session.commit()
            feedback_id = feedback.id

        except Exception as e:
            session.rollback()
            logger.exception(f'error in add_open_feedbacks_with_audio - {e}')

        finally:
            session.close()
            return feedback_id

    def update_open_feedbacks_with_audio_transcription(self, feedback_id, feedback_data=None, feedback_summary=None, feedback_sentiment=None, pre_defined_feedback_ids=None):
        try:
            flag = False
            session = self.Session()
            feedback = session.query(FeedbackAnswers).get(feedback_id)
            if feedback:
                if feedback_data:
                    feedback.customer_feedback = feedback_data
                    feedback.is_processed = True
                if feedback_summary:
                    feedback.customer_feedback_summary = feedback_summary
                if feedback_sentiment:
                    feedback.customer_feedback_sentiment = feedback_sentiment
                if pre_defined_feedback_ids:
                    feedback.question_ids = pre_defined_feedback_ids
                session.commit()
                flag = True

        except Exception as e:
            session.rollback()
            logger.exception(f'error in update_open_feedbacks_with_audio_transcription - {e}')

        finally:
            session.close()
            return flag
        
        

    def generate_footfall_report(self, store_id, from_date=None, to_date=None,zone_id=None):
        session = self.Session()
        try:
            q = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 1,
                Events.is_deleted == False,
                Events.event_metadata['processing_flag'].as_integer() == 2
            )
            if zone_id is not None:
                q = q.filter(Events.zone_id == zone_id)
            if from_date:
                q = q.filter(func.date(Events.event_date) >= from_date)
            if to_date:
                q = q.filter(func.date(Events.event_date) <= to_date)

            events = q.order_by(Events.event_date.desc(), Events.event_time.desc()).all()

            if not events:
                logger.info(f"No footfall data found for store_id={store_id} in the given date range - {from_date} to {to_date}.")
                return {"status": False, "msg": "No data found"}

            # Collect reference + zones
            ref_nos = {ev.reference_no for ev in events if ev.reference_no}
            zone_ids = {ev.zone_id for ev in events if ev.zone_id}

            zone_map = {}
            if zone_ids:
                zones = session.query(Zone.id, Zone.name).filter(Zone.id.in_(list(zone_ids))).all()
                zone_map = {z.id: z.name for z in zones}

            # Fetch related data
            age_gender_events = session.query(Events).filter(
                Events.reference_no.in_(list(ref_nos)),
                Events.behaviour_id == 5,
                Events.is_deleted == False
            ).all()

            emp_b3_events = session.query(Events).filter(
                Events.reference_no.in_(list(ref_nos)),
                Events.behaviour_id == 3,
                Events.is_deleted == False
            ).all()

            emp_b6_events = session.query(Events).filter(
                Events.reference_no.in_(list(ref_nos)),
                Events.behaviour_id == 6,
                Events.is_deleted == False
            ).all()

            # Maps
            def parse_meta(meta):
                if isinstance(meta, dict):
                    return meta
                if isinstance(meta, str):
                    try:
                        return json.loads(meta)
                    except:
                        return {}
                return {}

            ag_map = {e.reference_no: parse_meta(e.event_metadata) for e in age_gender_events}
            emp_b3_map = {e.reference_no: parse_meta(e.event_metadata) for e in emp_b3_events}
            emp_b6_map = {e.reference_no: parse_meta(e.event_metadata) for e in emp_b6_events}

            # Age bucket
            def age_bucket(age):
                try:
                    a = int(age)
                except:
                    return ""
                if a <= 12: return "Child"
                if a <= 17: return "Teen"
                if a <= 24: return "Young Adult"
                if a <= 44: return "Adult"
                if a <= 64: return "Middle Aged"
                return "Senior"

            # Build report rows
            rows = []

            for ev in events:
                meta = parse_meta(ev.event_metadata)

                # Direction
                direction = "Entry" if meta.get("direction") == 0 else "Exit"

                # Age/Gender
                ag_meta = ag_map.get(ev.reference_no, {})
                gender = "Male" if ag_meta.get("gender") == 0 else "Female" if ag_meta.get("gender") == 1 else ""
                age = age_bucket(ag_meta.get("age") or ag_meta.get("age_average"))

                # Employee
                emp_b3 = emp_b3_map.get(ev.reference_no, {})
                emp_b6 = emp_b6_map.get(ev.reference_no, {})

                is_employee = False
                if emp_b3.get("employee_id"):
                    is_employee = True
                elif emp_b6.get("person_type") and emp_b6.get("person_type") != "other":
                    is_employee = True

                # Date & Time
                date_str = ev.event_date.strftime("%Y-%m-%d") if ev.event_date else ""
                time_str = ev.event_time.strftime("%H:%M:%S") if ev.event_time else ""

                # Zone
                zone_name = zone_map.get(ev.zone_id, "")

                rows.append({
                    "Zone": zone_name,
                    "Time": time_str,
                    "Date": date_str,
                    "Age": age,
                    "Gender": gender,
                    "Direction": direction,
                    "Is Employee": "Yes" if is_employee else "No",
                })

            
            # Convert to DataFrame
            df = pd.DataFrame(rows)

            # Create file name
            now = datetime.datetime.now()
            file_name = f"footfall_report_{now.strftime('%Y%m%d_%H%M%S')}.csv"

            # Save to data folder
            folder_path = os.path.join("data","report")
            os.makedirs(folder_path, exist_ok=True)

            file_path = os.path.join(folder_path, file_name)
            df.to_csv(file_path, index=False)

            return {
                "status": True,
                "file_path": file_path,
                "total_records": len(df)
            }

        except Exception as e:
            logger.exception(f"Error generating report-{e}")
            session.rollback()
            return {"status": False, "msg": "Error generating report"}

        finally:
            session.close()
    
    def generate_dwell_zone_report(self,store_id, from_date, to_date, dwell_zone_category_id=None):
        session = self.Session()
        try:
            data = []
            count = 0

            # Subquery to get emotion data for each dwell event by reference_no
            emotion_subquery = session.query(
                Events.reference_no,
                Events.event_metadata['emotion_durations'].label('emotion_durations'),
                Events.event_metadata['emotion_engagement'].label('emotion_engagement'),
                Events.id.label('emotion_event_id')
            ).filter(
                Events.behaviour_id == 4,
                Events.is_deleted == False,
                Events.event_metadata['processing_flag'].as_integer() == 2
            ).subquery()

            # Main query for dwell events with emotion data joined
            results = session.query(
                    Events,
                    Zone,
                    Stores,
                    emotion_subquery.c.emotion_durations,
                    emotion_subquery.c.emotion_engagement,
                    emotion_subquery.c.emotion_event_id
                ) \
                .join(Zone, Zone.id == Events.zone_id) \
                .join(Stores, Stores.id == Events.store_id) \
                .outerjoin(emotion_subquery, Events.reference_no == emotion_subquery.c.reference_no) \
                .filter(
                    Events.behaviour_id == 2,  # Dwell events
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.store_id == store_id,
                    Events.event_metadata['processing_flag'].as_integer() == 2
                )
            
            if dwell_zone_category_id:
                # Filter by zone_id if category is provided (assuming category maps to zone)
                results = results.filter(Events.zone_id == dwell_zone_category_id)

            count = results.count()
            if count == 0:
                return {
                    "status": False,
                    "message": "No dwell zone data found",
                    "data": [],
                    "total_records": 0
                }
            results = results.order_by(Events.id.desc())
            logger.info(f"dwell raw logs - {results.count()}")
            for result in results:
                dwell_event = result.Events
                
                # Extract duration from event_metadata
                duration_seconds = 0
                from_time_str = ''
                to_time_str = ''
                
                if dwell_event.event_metadata:
                    duration_seconds = dwell_event.event_metadata.get('duration', 0)
                    from_time_str = dwell_event.event_metadata.get('from_time', '')
                    to_time_str = dwell_event.event_metadata.get('to_time', '')
                
                # Format duration
                hours = int(duration_seconds // 3600)
                minutes = int((duration_seconds % 3600) // 60)
                seconds = duration_seconds % 60
                
                if hours:
                    duration = f'{hours}H {minutes}M {seconds:.1f}S'
                elif minutes:
                    duration = f'{minutes}M {seconds:.1f}S'
                else:
                    duration = f'{seconds:.1f}S'
                
                # Parse start and end times from metadata
                start_date = ''
                start_time = ''
                end_date = ''
                end_time = ''
                
                if from_time_str:
                    try:
                        from_datetime = datetime.datetime.fromisoformat(from_time_str)
                        start_date = from_datetime.strftime('%Y-%m-%d')
                        start_time = from_datetime.strftime('%H:%M:%S')
                    except:
                        start_date = str(dwell_event.event_date.date()) if dwell_event.event_date else ''
                        start_time = str(dwell_event.event_time) if dwell_event.event_time else ''
                
                if to_time_str:
                    try:
                        to_datetime = datetime.datetime.fromisoformat(to_time_str)
                        end_date = to_datetime.strftime('%Y-%m-%d')
                        end_time = to_datetime.strftime('%H:%M:%S')
                    except:
                        end_date = str(dwell_event.event_date.date()) if dwell_event.event_date else ''
                        end_time = str(dwell_event.event_time) if dwell_event.event_time else ''
                
                # Process emotion data
                emotion_durations = {}
                emotion_engagement = None
                emotion_duration_percentage = {}
                emotion_log_id = result.emotion_event_id
                
                if result.emotion_durations:
                    # emotion_durations is already a dict from JSONB
                    if isinstance(result.emotion_durations, str):
                        emotion_durations = eval(result.emotion_durations)
                    else:
                        emotion_durations = result.emotion_durations
                    
                    emotion_engagement = result.emotion_engagement
                    
                    if emotion_durations:
                        total_duration = sum(emotion_durations.values())
                        if total_duration > 0:
                            for emo, ts in emotion_durations.items():
                                emotion_duration_percentage[emo] = str(round(ts / total_duration * 100, 2)) + '%'

                data.append({
                    'zone_name': result.Zone.name,
                    'start_date': start_date,
                    'end_date': end_date,
                    'start_time': start_time,
                    'end_time': end_time,
                    'duration': duration,
                })

               
            # Convert to DataFrame
            df = pd.DataFrame(data)

            # Create file name
            now = datetime.datetime.now()
            file_name = f"dwell_zone_report_{now.strftime('%Y%m%d_%H%M%S')}.csv"

            # Save to data folder
            folder_path = os.path.join("data","report")
            os.makedirs(folder_path, exist_ok=True)

            file_path = os.path.join(folder_path, file_name)
            df.to_csv(file_path, index=False)

            return {
                "status": True,
                "file_path": file_path,
                "total_records": len(df)
            }



        except Exception as e:
            logger.exception(f'error in raw_logs_dwell_zone_with_emotion_data - {e}')
            return{
                "status":False,
                "message":str(e),
                "data":[],
                "total_records":0
            }

        finally:
            session.close()
            
    def get_organizations(self):
        session = self.Session()
        try:
            organizations = session.query(Organizations).filter(Organizations.is_deleted == False).all()
            return [{"value": org.id, "label": org.name} for org in organizations]
        except Exception as e:
            logger.exception(f"Failed to get organizations - {e}")
            return []
        finally:
            session.close()

    def get_events_by_date_and_zone(self, store_id=None, date=None, zone_ids=None):
        
        if date is None:
            date = datetime.date.today()
        
        session = self.Session()
        
        try:

            query = session.query(Events, EventsPersonEmbeddings).outerjoin(
                EventsPersonEmbeddings,
                Events.id == EventsPersonEmbeddings.event_id
            ).filter(
                Events.is_deleted == False,
                # Events.behaviour_id.in_([1,2,5,6]),
            )
            
            if date:
                query = query.filter(func.date(Events.event_date) == date)
                
            if store_id:
                query = query.filter(Events.store_id == store_id)
            
            if zone_ids:
                query = query.filter(Events.zone_id.in_(zone_ids))
            
            rows = query.all()
            
            result = []
            for event, emb in rows:
                event_dict = {c.name: getattr(event, c.name) for c in Events.__table__.columns}
                event_dict['event_person_embedding'] = None
                if emb:
                    event_dict['event_person_embedding'] = emb.embedding
                else:
                    logger.info(f"get_events_by_date_and_zone - no embeddings - {event.id}")
                result.append(event_dict)
                
            return result
         
        except Exception as e:
            logger.exception(f"Error fetching events by date and behaviours - {e}")
            
            return []
        
        finally:
            session.close()

    def get_events_by_date_and_behaviours(self, store_id=None, date=None, behaviour_ids=None):
        
        if date is None:
            date = datetime.date.today()
        
        session = self.Session()
        
        try:
            if behaviour_ids is None:
                all_behaviours = session.query(ZoneBehaviours).all()
                behaviour_ids = [b.id for b in all_behaviours]

            query = session.query(Events, EventsPersonEmbeddings).outerjoin(
                EventsPersonEmbeddings,
                Events.id == EventsPersonEmbeddings.event_id
            ).filter(
                func.date(Events.event_date) == date,
                Events.behaviour_id.in_(behaviour_ids),
                Events.is_deleted == False
            )
            
            if store_id:
                query = query.filter(Events.store_id == store_id)
                
            rows = query.all()
            
            result = []
            for event, emb in rows:
                event_dict = {c.name: getattr(event, c.name) for c in Events.__table__.columns}
                event_dict['event_person_embedding'] = None
                if emb:
                    event_dict['event_person_embedding'] = emb.embedding
                result.append(event_dict)
                
            return result
        
        except Exception as e:
            logger.exception(f"Error fetching events by date and behaviours - {e}")
            
            return []
        
        finally:
            session.close()

    def get_events_for_embedding(self, store_id=None, date=None, limit=None, latest=True):
        session = self.Session()
        try:
            query = session.query(Events).filter(
                or_(
                        Events.is_embeddings_saved == False,
                        Events.is_embeddings_saved == None
                    ),
                Events.behaviour_id.in_([1,2]),
                Events.is_deleted == False
            )
            
            if store_id:
                query = query.filter(Events.store_id == store_id)

            if date is not None:
                if isinstance(date, str):
                    try:
                        date = datetime.datetime.fromisoformat(date).date()
                    except ValueError:
                        date = timestamp_parse(date).date()
                elif isinstance(date, datetime.datetime):
                    date = date.date()

                query = query.filter(func.date(Events.event_date) == date)

            if latest:
                query = query.order_by(Events.event_date.desc(), Events.id.desc())
            else:
                query = query.order_by(Events.event_date.asc(), Events.id.asc())

            if False:
                if limit is not None:
                    query = query.limit(limit)
                logs = query.all()

            else:
                events = query.all()
                logs = []
                for row in events:
                    if row.image_paths:
                        image_paths = eval(row.image_paths)
                        image_saved_flag = []
                        for img_path in image_paths:
                            image_saved_flag.append(os.path.exists(os.path.join("data", "img", img_path)))

                        if all(image_saved_flag):
                            logs.append(row)
                
                if limit:
                    logs = logs[:limit]
                            

            result = []
            behaviour_ids_count = {}
            for event in logs:
                if event.behaviour_id not in behaviour_ids_count:
                    behaviour_ids_count[event.behaviour_id] = 0
                behaviour_ids_count[event.behaviour_id] += 1
                event_dict = {c.name: getattr(event, c.name) for c in Events.__table__.columns}
                result.append(event_dict)

            # logger.info(f"get_events_for_embedding - behaviour_ids_count = {behaviour_ids_count}")
            return result
        except Exception as e:
            logger.exception(f"Error fetching embedding events - {e}")
            return []
        finally:
            session.close()

    def save_event_person_embedding(self, event_id, embedding):
        session = self.Session()
        try:
            event = session.query(Events).filter_by(id=event_id, is_deleted=False).first()
            if not event:
                logger.warning(f"Event not found or deleted for event_id={event_id}")
                return None

            record = EventsPersonEmbeddings(event_id=event_id, embedding=embedding)
            session.add(record)
            event.is_embeddings_saved = True
            session.commit()
            session.refresh(record)
            return record.id
        
        except Exception as e:
            logger.exception(f"Failed to save event person embedding - {e}")
            session.rollback()
            return None
        
        finally:
            session.close()

    def save_event_person_embedding_v2(self, event_id, embedding):
        session = self.Session()
        try:
            reference_no = (
                session.query(Events.reference_no)
                .filter_by(id=event_id, is_deleted=False)
                .scalar()
            )

            if not reference_no:
                logger.warning(f"No event or reference_no found for event_id={event_id}")
                return None

            event_ids = (
                session.query(Events)
                .filter(
                    Events.reference_no == reference_no,
                    Events.is_deleted == False
                )
                .all()
            )

            for event in event_ids:
                record = EventsPersonEmbeddings(event_id=event.id, embedding=embedding)
                session.add(record)
                event.is_embeddings_saved = True
                session.commit()

            return True
        
        except Exception as e:
            logger.exception(f"Failed to save_event_person_embedding_v2 - {e}")
            session.rollback()
            return None
        
        finally:
            session.close()

    def save_event_person_embedding_by_reference_id(self, reference_id, embedding):
        session = self.Session()
        try:
            if not reference_id:
                logger.warning(f"save_event_person_embedding_by_reference_id - Reference ID is required to save embeddings - reference_id: {reference_id}")
                return None
            
            event_ids = (
                session.query(Events)
                .filter(
                    Events.reference_no == reference_id,
                    Events.is_deleted == False
                )
                .all()
            )

            for event in event_ids:
                record = EventsPersonEmbeddings(event_id=event.id, embedding=embedding)
                session.add(record)
                session.commit()

                event.is_embeddings_saved = True
                session.commit()

            return True
        
        except Exception as e:
            logger.exception(f"Failed to save_event_person_embedding_by_reference_id - {e}")
            session.rollback()
            return None
        
        finally:
            session.close()

    def save_unique_person_embeddings(self, unique_reference_nos):
        try:
            session = self.Session()
            
            for log_id, unique_reference_no in unique_reference_nos.items():
                events = session.query(Events).filter(Events.id == log_id, Events.is_deleted == False).first()
                if events:
                    events.unique_reference_no = unique_reference_no

            session.commit()
            return True
        
        except Exception as e:
            logger.exception(f"Failed to save unique person embeddings - {e}")
            session.rollback()
            return False
    
    def get_staff_interaction_counts(self, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            with_interaction_count = 0
            without_interaction_count = 0

            session = self.Session()

            results = session.query(Zone.name.label('zone_name'), Events)\
                .join(Zone, Zone.id == Events.zone_id)\
                .filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['person_type'].astext.in_(person_types),
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.event_metadata.has_key('staff_interaction_flag')
                )
            
            if zone_id:
                results = results.filter(Events.zone_id==zone_id)
            
            results = results.all()
                        
            for result in results:
                
                # logger.info(f"result.Events.reference_no - {result.Events.reference_no, result.Events.behaviour_id}")
                # logger.info(f"result.Events.event_metadata - {result.Events.event_metadata}")
                meta = {}
                if result.Events.event_metadata:
                    if isinstance(result.Events.event_metadata, dict):
                        meta = result.Events.event_metadata
                    elif isinstance(result.Events.event_metadata, str):
                        try:
                            meta = json.loads(result.Events.event_metadata)
                        except Exception:
                            meta = {}

                try:
                    if meta["staff_interaction_flag"]:
                        with_interaction_count += 1
                    else:
                        without_interaction_count += 1

                except Exception as e1:
                    logger.exception(f"error in key {result.Events.reference_no}, {type(meta), meta}")
                    break

            flag = True
            
        except Exception as e:
            logger.exception(f" error in get_staff_interaction_counts - {e}")
            
        finally:
            session.close()
            return flag, with_interaction_count, without_interaction_count

    def get_data_to_map_staff_interactions(self, store_id, from_date, to_date, zone_id):
        try:
            logger.info(f"get_data_to_map_staff_interactions - {store_id, from_date, to_date, zone_id}")
            session = self.Session()

            # get employee data
            employee_results_dwell = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 2,
                Events.is_deleted == False,
                Events.event_date >= from_date,
                Events.event_date <= to_date,
                Events.event_metadata['processing_flag'].as_integer() == 2,
            )

            if zone_id:
                employee_results_dwell = employee_results_dwell.filter(Events.zone_id==zone_id)
            
            employee_results_dwell = employee_results_dwell.all()
            employee_ref_nos = {row.reference_no for row in employee_results_dwell}

            logger.info(f"get_data_to_map_staff_interactions employee_results_dwell - {len(employee_ref_nos)}")
            
            # get the employee interactions with behaviour_id 6
            employee_results_staff = session.query(Events).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 6,
                Events.is_deleted == False,
                Events.event_date >= from_date,
                Events.event_date <= to_date,
                Events.event_metadata['processing_flag'].as_integer() == 2,
                Events.event_metadata['person_type'].astext.notin_(["other"]),
            )

            if zone_id:
                employee_results_staff = employee_results_staff.filter(Events.zone_id==zone_id)
            
            employee_results_staff = employee_results_staff.all()
            employee_ref_nos_staff = {row.reference_no for row in employee_results_staff}

            logger.info(f"get_data_to_map_staff_interactions employee_ref_nos_staff - {len(employee_ref_nos_staff)}")

            employee_data_to_consider = []
            employee_ref_nos_to_consider = []
            for employee_result in employee_results_dwell:
                if employee_result.reference_no in employee_ref_nos_staff:
                    employee_data_to_consider.append(employee_result)
                    employee_ref_nos_to_consider.append(employee_result.reference_no)

            logger.info(f"get_data_to_map_staff_interactions employee data - {len(employee_ref_nos_to_consider)}")

            # get visitor data where the staff_interaction_flag is False
            visitor_results = session.query(Events)\
                .filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 2,  # Dwell zone behaviour
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                )
                
            if zone_id:
                visitor_results = visitor_results.filter(Events.zone_id==zone_id)

            if employee_ref_nos_to_consider:
                visitor_results = visitor_results.filter(Events.reference_no.notin_(employee_ref_nos_to_consider))
            
            visitor_ref_nos = [result.reference_no for result in visitor_results.all()]

            logger.info(f"get_data_to_map_staff_interactions visitor_ref_nos - {len(visitor_ref_nos)}")
            
            behaviour6_visitor_results = session.query(Events)\
                .filter(
                    Events.store_id == store_id,
                    Events.behaviour_id == 6,
                    Events.is_deleted == False,
                    Events.event_date >= from_date,
                    Events.event_date <= to_date,
                    Events.event_metadata['processing_flag'].as_integer() == 2,
                    Events.event_metadata.has_key('staff_interaction_flag'),
                    Events.event_metadata['staff_interaction_flag'].as_boolean() != True,
                )
                
            if zone_id:
                behaviour6_visitor_results = behaviour6_visitor_results.filter(Events.zone_id==zone_id)

            if visitor_ref_nos:
                behaviour6_visitor_results = behaviour6_visitor_results.filter(Events.reference_no.in_(visitor_ref_nos))
            
            behaviour6_visitor_results = behaviour6_visitor_results.all()

            behaviour6_visitor_rf_ids = [b_result.reference_no for b_result in behaviour6_visitor_results]

            logger.info(f"get_data_to_map_staff_interactions behaviour6_visitor_rf_ids - {len(behaviour6_visitor_rf_ids)}")

            if behaviour6_visitor_rf_ids:
                visitor_results = visitor_results.filter(Events.reference_no.in_(behaviour6_visitor_rf_ids))
            
            visitor_results = visitor_results.all()

            logger.info(f"get_data_to_map_staff_interactions visitor_results after filtering with its behaviour_id 6 - {len(visitor_results)}")

            return visitor_results, visitor_ref_nos, employee_data_to_consider, employee_ref_nos_to_consider, behaviour6_visitor_results
            
        except Exception as e:
            logger.exception(f" error in get_data_to_map_staff_interactions - {e}")
            return [], [], [], [], []
        
    def update_staff_interaction_flag(self, data):
        try:
            flag = False
            session = self.Session()
            for event_id, update_data in data.items():
                
                event_row = session.query(Events)\
                    .filter(Events.id == event_id).first()
                    
                meta = dict(event_row.event_metadata)
                meta["staff_interaction_flag"] = update_data["staff_interaction_flag"]
                meta["staff_interaction_from_timestamp"] = str(update_data["interaction_from_time"])
                meta["staff_interaction_to_timestamp"] = str(update_data["interaction_to_time"])
                meta["staff_interaction_duration"] = str(update_data["interaction_duration"])
                
                event_row.event_metadata = meta
                
                session.commit()

            flag = True
            
        except Exception as e:
            session.rollback()
            logger.exception(f"error in update_staff_interaction_flag - {e}")
            
        finally:
            session.close()
            return flag

    def get_shoppers_journey(self, store_id, target_date, person_types=None, check_zone_id=None):
        def parse_target_date(date_value):
            if date_value is None:
                return None
            if isinstance(date_value, str):
                try:
                    parsed = timestamp_parse(date_value)
                    return parsed.date()
                except Exception:
                    return None
            if isinstance(date_value, datetime.datetime):
                return date_value.date()
            if isinstance(date_value, datetime.date):
                return date_value
            return None

        def parse_event_timestamp(event):
            if event.get('event_date') is not None and event.get('event_time') is not None:
                try:
                    return datetime.datetime.combine(event['event_date'].date(), event['event_time'])
                except Exception:
                    return event['event_date']
            return event.get('event_date')

        def parse_metadata(metadata):
            if not metadata:
                return {}
            if isinstance(metadata, dict):
                return metadata
            try:
                return json.loads(metadata)
            except Exception:
                return {}

        try:
            target_date = parse_target_date(target_date)
            if target_date is None:
                return {
                    'type': 0,
                    'total_groups': 0,
                    'average_time': 0,
                    'no_of_groups_have_check_zone_id': 0,
                    'no_of_groups_do_not_have_check_zone_id': 0,
                    'data': [],
                    'msg': 'target date is not provided'
                }

            session = self.Session()
            query = session.query(Events, Zone.name.label('zone_name'))\
                .join(Zone, Events.zone_id == Zone.id, isouter=True)\
                .filter(
                    Events.store_id == store_id,
                    Events.is_deleted == False,
                    func.date(Events.event_date) == target_date,
                    Events.unique_reference_no.isnot(None),
                    Events.unique_reference_no != ''
                ).order_by(Events.event_date.desc(), Events.event_time.desc())
            
            logger.info(f'#t1 - {query.count()}')

            rows = []
            for event, zone_name in query.all():
                row = {c.name: getattr(event, c.name) for c in Events.__table__.columns}
                row['zone_name'] = zone_name
                rows.append(row)

            grouped = {}
            for row in rows:
                grouped.setdefault(row['unique_reference_no'], []).append(row)

            logger.info(f'#grouped - {len(grouped)}')
            # person_types = None
            if person_types is not None:
                if isinstance(person_types, str):
                    person_types_set = {person_types}
                else:
                    person_types_set = set(person_types)

                logger.info(f"get_shopper_journey - person_types_set - {person_types_set}")
                valid_groups = set()
                employee_unique_res = []
                for unique_ref, events in grouped.items():
                    for row in events:
                        if row.get('behaviour_id') == 6:
                            metadata = parse_metadata(row.get('event_metadata'))
                            if metadata.get('person_type') in person_types_set or metadata.get('person_type') is None:
                                valid_groups.add(unique_ref)
                                break
                            else:
                                logger.info(f"get_shopper_journey - unique_ref {unique_ref} filtered out because person_type {metadata.get('person_type')} is not in the provided person_types_set")
                                employee_unique_res.append(unique_ref)
                
                logger.info(f"employee_unique_res - {employee_unique_res}")
                
                grouped = {k: v for k, v in grouped.items() if k in valid_groups}
                
                if False:
                    combained_uids = list(set(grouped.keys())) + list(set(employee_unique_res))
                    left_uids = []
                    for uid, events in grouped.items():
                        if uid not in combained_uids:
                            left_uids.append(uid)

                    logger.info(f"get_shopper_journey - left_uids - {left_uids}")
        
            logger.info(f"get_shopper_journey - grouped after filter the employees - {len(grouped)}")

            result_groups = []
            total_duration_seconds = 0.0
            groups_with_check_zone = 0
            groups_without_check_zone = 0

            for unique_ref, events in grouped.items():
                events.sort(key=lambda item: (
                    item.get('event_date') or datetime.datetime.min,
                    item.get('event_time') or datetime.time.min
                ))

                if not events:
                    logger.info(f"get_shopper_journey - no events {len(events)}")
                    continue

                # if events[0].get('behaviour_id') != 1 or events[-1].get('behaviour_id') != 1:
                #     logger.info(f"get_shopper_journey - no events because the 1st and last behaviour id is not footfall")
                #     continue

                zone_data = []
                group_duration = 0.0
                has_check_zone = False
                has_billing_counter_log = False
                reference_no_list = [] # to check only one log per person - no need to add all behaviours logs for the same person
                # bh ids - 1,2,9
                # reference_no_map = {}
                events_to_consider = []
                behaviours_logs = []
                for idx, row in enumerate(events):
                    # if row['reference_no'] not in reference_no_map:
                    #     reference_no_map[row['reference_no']] = []

                    if row['behaviour_id'] in [1, 2, 9]:
                        # reference_no_map[row['reference_no']].append(row['id'])
                        events_to_consider.append(row)
                        behaviours_logs.append(row['behaviour_id'])

                # if 2 not in behaviours_logs:
                #     continue
                
                for idx, row in enumerate(events_to_consider):
                    
                    # if row['reference_no'] in reference_no_list:
                    #     continue
                    
                    # if row['id'] not in reference_no_map[row['reference_no']]:
                    #     continue
                    
                    # reference_no_list.append(row['reference_no'])
                    
                    entry_timestamp = parse_event_timestamp(row)
                    next_timestamp = parse_event_timestamp(events[idx + 1]) if idx + 1 < len(events) else None

                    if row['behaviour_id'] == 1:
                        duration = None
                    else:
                        if False:
                            duration = 0.0
                            logger.info(f"ts - {entry_timestamp, next_timestamp}")
                            if entry_timestamp and next_timestamp:
                                duration = (next_timestamp - entry_timestamp).total_seconds()
                                logger.info(f'duration - {duration}')
                                if duration < 0:
                                    duration = 0.0
                        
                        else:
                            event_metadata = row['event_metadata']
                            if isinstance(row['event_metadata'], str):
                                event_metadata = eval(event_metadata)
                            duration = event_metadata['duration']

                    row_entry_time = entry_timestamp.isoformat() if entry_timestamp else None
                    zone_data.append({
                        'id': row.get('id'),
                        'zone_name': row.get('zone_name'),
                        'entry_time': row_entry_time,
                        'duration': duration,
                        'image_path': row.get('image_paths')
                    })
                    group_duration += duration if duration else 0
                    if check_zone_id is not None and row.get('zone_id') == check_zone_id:
                        has_check_zone = True
                        
                    if not has_billing_counter_log and row["behaviour_id"] == 9:
                        has_billing_counter_log = True

                if has_check_zone:
                    groups_with_check_zone += 1
                else:
                    groups_without_check_zone += 1

                total_duration_seconds += group_duration

                first_event_ts = parse_event_timestamp(events[0])
                last_event_ts = parse_event_timestamp(events[-1])
                total_duration_bw_first_n_last = (last_event_ts - first_event_ts).total_seconds() if first_event_ts and last_event_ts else 0.0
                
                result_groups.append({
                    'id': unique_ref,
                    'entry_time': first_event_ts.isoformat() if first_event_ts else None,
                    'exit_time': last_event_ts.isoformat() if last_event_ts else None,
                    'total_duration': total_duration_bw_first_n_last, #group_duration,
                    'visited_check_zone_id': has_check_zone,
                    'zone_data': zone_data,
                    'has_billing_counter_log': has_billing_counter_log
                })

            total_groups = len(result_groups)
            average_time = total_duration_seconds / total_groups if total_groups else 0.0

            return {
                'type': 1,
                'total_groups': total_groups,
                'average_time': average_time,
                'no_of_groups_have_check_zone_id': groups_with_check_zone,
                'no_of_groups_do_not_have_check_zone_id': groups_without_check_zone,
                'data': result_groups
            }
        except Exception as e:
            logger.exception(f"get_shoppers_journey - {e}")
            return {
                'type': 0,
                'total_groups': 0,
                'average_time': 0,
                'no_of_groups_have_check_zone_id': 0,
                'no_of_groups_do_not_have_check_zone_id': 0,
                'data': [],
                'msg': 'not successfull data extraction'
            }
        finally:
            try:
                session.close()
            except Exception:
                pass
            
    def get_logs_by_behaviour_ids(self, primary_behaviour_id:int, secondary_behaviour_ids:list, from_date, to_date, store_ids=None):
        def parse_date(value, end_of_day=False):
            if value is None:
                return None
            if isinstance(value, datetime.datetime):
                parsed = value
            elif isinstance(value, datetime.date):
                parsed = datetime.datetime.combine(value, datetime.time.max if end_of_day else datetime.time.min)
            elif isinstance(value, str):
                try:
                    parsed = timestamp_parse(value)
                except Exception:
                    return None
                if end_of_day and parsed.time() == datetime.time.min:
                    parsed = parsed.replace(hour=23, minute=59, second=59, microsecond=999999)
            else:
                return None
            return parsed

        def serialize_event(event_row):
            return {c.name: getattr(event_row, c.name) for c in Events.__table__.columns}

        try:
            if secondary_behaviour_ids is None:
                secondary_behaviour_ids = []
            elif isinstance(secondary_behaviour_ids, (str, int)):
                secondary_behaviour_ids = [int(secondary_behaviour_ids)]
            else:
                secondary_behaviour_ids = [int(item) for item in secondary_behaviour_ids if item is not None]

            start_dt = parse_date(from_date, end_of_day=False)
            end_dt = parse_date(to_date, end_of_day=True)
            if start_dt is None or end_dt is None:
                return []

            session = self.Session()
            primary_query = session.query(Events).filter(
                Events.behaviour_id == primary_behaviour_id,
                Events.is_deleted == False,
                Events.event_date >= start_dt,
                Events.event_date <= end_dt,
                Events.unique_reference_no.isnot(None),
                Events.unique_reference_no != ''
            )
            if store_ids:
                primary_query = primary_query.filter(Events.store_id.in_(store_ids))
                
            primary_query = primary_query.order_by(Events.event_date.asc(), Events.event_time.asc())

            primary_rows = primary_query.all()
            if not primary_rows:
                return []

            reference_nos = {row.reference_no for row in primary_rows if row.reference_no}
            secondary_event_map = {}
            if reference_nos and secondary_behaviour_ids:
                secondary_query = session.query(Events).filter(
                    Events.behaviour_id.in_(secondary_behaviour_ids),
                    Events.is_deleted == False,
                    Events.event_date >= start_dt,
                    Events.event_date <= end_dt,
                    Events.reference_no.in_(reference_nos)
                )

                if store_ids:
                    secondary_query = secondary_query.filter(Events.store_id.in_(store_ids))

                secondary_query = secondary_query.order_by(
                    Events.reference_no.asc(),
                    Events.behaviour_id.asc(),
                    Events.event_date.asc(),
                    Events.event_time.asc()
                )

                for event_row in secondary_query.all():
                    reference_no = event_row.reference_no
                    behaviour_id = event_row.behaviour_id
                    secondary_event_map.setdefault(reference_no, {})
                    if behaviour_id not in secondary_event_map[reference_no]:
                        secondary_event_map[reference_no][behaviour_id] = serialize_event(event_row)

            result = []
            for primary_row in primary_rows:
                reference_no = primary_row.reference_no
                secondary_behaviour = {}
                for behaviour_id in secondary_behaviour_ids:
                    secondary_behaviour[behaviour_id] = None
                    if reference_no and reference_no in secondary_event_map:
                        secondary_behaviour[behaviour_id] = secondary_event_map[reference_no].get(behaviour_id)

                result.append({
                    'primary_behaviour_id': serialize_event(primary_row),
                    'secondary_behaviour': secondary_behaviour
                })

            return result
        except Exception as e:
            logger.exception(f"get_logs_by_behaviour_ids error - {e}")
            return []
        finally:
            try:
                session.close()
            except Exception:
                pass

    def mark_logs_as_employee(self, unique_ref_no):
        try:
            session = self.Session()
            results = session.query(Events).filter(Events.unique_reference_no==unique_ref_no,
                                        Events.behaviour_id==6,
                                        Events.is_deleted==False,
            ).all()
            
            logger.info(f"mark_logs_as_employee - {unique_ref_no, len(results)}")
            if results:
                for result in results:
                    meta = result.event_metadata if result.event_metadata else {}
                    if isinstance(meta, str):
                        try:
                            meta = json.loads(meta)
                        except Exception:
                            meta = {}
                            
                    meta_new = meta.copy()

                    meta_new["person_type"] = "Employee_detected_from_logs"
                    result.event_metadata = meta_new

                session.commit()
                
                for result in results:
                    session.refresh(result)
                    logger.info(f"mark_logs_as_employee - Marked log id {result.id} as employee for unique_ref_no - {unique_ref_no} - {result.event_metadata}")
                    
                return True
            
            else:
                logger.warning(f"mark_logs_as_employee - No behaviour_id 6 found to mark as employee for unique_ref_no - {unique_ref_no}")
                return False
                
        except Exception as e:
            logger.exception(f"Failed to mark logs as employee - {e}")
            session.rollback()
            return False
        finally:
            session.close()

    def get_zones_by_store_id_n_behaviour_id(self, store_id, behaviour_id, camera_id=None):
        """
        Get all footfall zones (zones with behaviour_id = 1) for a given store.
        Optionally filter by camera_id.
        
        Returns formatted zone data with camera info, features, and other metadata.
        """
        session = self.Session()
        try:
            # Query zones for the store with footfall behaviour (behaviour_id = 1)
            query = session.query(Zone, Camera, ZoneBehaviourAssignment, ZoneBehaviours).join(
                Camera, Zone.camera_id == Camera.id
            ).outerjoin(
                ZoneBehaviourAssignment, and_(
                    Zone.id == ZoneBehaviourAssignment.zone_id,
                    ZoneBehaviourAssignment.is_deleted == False
                )
            ).outerjoin(
                ZoneBehaviours, ZoneBehaviourAssignment.behaviour_id == ZoneBehaviours.id
            ).filter(
                Camera.store_id == store_id,
                Zone.is_deleted == False,
                # Camera.is_deleted == False,
                ZoneBehaviourAssignment.behaviour_id == behaviour_id  # Filter for footfall zones (behaviour_id = 1)
            )
            
            # Filter by camera_id if provided
            if camera_id:
                query = query.filter(Zone.camera_id == camera_id)
            
            results = query.all()
            
            # Format the response data
            formatted_data = []
            for zone, camera, zba, behaviour in results:
                # Get features/tags for this zone
                zone_tags = []
                zone_tag_names = []
                tag_assignments = session.query(ZoneTagAssignment).filter(
                    ZoneTagAssignment.zone_id == zone.id,
                    ZoneTagAssignment.is_deleted == False
                ).all()
                for tag_assn in tag_assignments:
                    tag = session.query(ZoneTags).filter(ZoneTags.id == tag_assn.tag_id).first()
                    if tag:
                        zone_tags.append(str(tag.id))
                        zone_tag_names.append(tag.name)
                
                zone_data = {
                    'camera_id': camera.id if camera else None,
                    'camera_name': camera.name if camera else None,
                    'features_ids': zone_tags,
                    'features_names': zone_tag_names,
                    'roi': zone.roi,
                    'zone_category_id': behaviour.id if behaviour else 1,
                    'zone_category_name': 'footfall_zone' if behaviour and behaviour.id == 1 else (behaviour.name if behaviour else 'footfall_zone'),
                    'zone_id': zone.id,
                    'zone_name': zone.name
                }
                formatted_data.append(zone_data)
            
            logger.info(f"Found {len(formatted_data)} footfall zones for store_id={store_id}, camera_id={camera_id}")
            return formatted_data
        except Exception as e:
            logger.exception(f'get_zones_by_store_id_n_behaviour_id error: {e}')
            return []
        finally:
            session.close()

    def get_shoe_trials_cards(self, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Pull all behaviour_id=8 rows filtered by zone/store/date ──
            behaviour_8_rows = session.query(Events)\
                .filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 8,
                    # Combine event_date (date part) + event_time into a single timestamp
                    func.date(Events.event_date) >= from_date,
                    func.date(Events.event_date) <= to_date,
                    text("""
                        EXTRACT(EPOCH FROM (
                            (event_metadata->>'to_time')::timestamp - 
                            (event_metadata->>'from_time')::timestamp
                        )) >= 15
                    """)
                )

            if store_id:
                behaviour_8_rows = behaviour_8_rows.filter(Events.store_id == store_id)

            if zone_id:
                behaviour_8_rows = behaviour_8_rows.filter(Events.zone_id == zone_id)
            else:
                zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 8)
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
                behaviour_8_rows = behaviour_8_rows.filter(Events.zone_id.in_(zone_ids))

            behaviour_8_rows = behaviour_8_rows.all()

            visitor_ref_nos = {row.reference_no for row in behaviour_8_rows if row.reference_no}

            # ── Step 2: Find employee reference_nos (behaviour_id=6, person_type != 'other', not NULL) ──
            employee_rows = session.query(Events.reference_no) \
                .filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 6,
                    Events.reference_no.in_(visitor_ref_nos),
                    # person_type must exist and must not be 'other'
                    Events.event_metadata["person_type"].astext.isnot(None),
                    Events.event_metadata["person_type"].astext != "other",
                )

            if store_id:
                employee_rows = employee_rows.filter(Events.store_id == store_id)

            if zone_id:
                employee_rows = employee_rows.filter(Events.zone_id == zone_id)

            employee_rows = employee_rows.all()

            employee_ref_nos = {row.reference_no for row in employee_rows if row.reference_no}

            # ── Step 3: Exclude employees from visitors ──
            final_visitor_ref_nos = [ref_no for ref_no in visitor_ref_nos if ref_no not in employee_ref_nos]

            # Filter behaviour_8_rows to only final visitors
            visitor_rows = [
                row for row in behaviour_8_rows
                if row.reference_no in final_visitor_ref_nos
            ]

            # ── Step 4: Metrics ──

            # 4a. total_visitors
            total_visitors = len(visitor_rows)

            # 4a-ii. Previous day comparison ──
            prev_date = from_date - datetime.timedelta(days=1)
            
            prev_rows = session.query(Events)\
                .filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 8,
                    func.date(Events.event_date) == prev_date,
                    text("""
                        EXTRACT(EPOCH FROM (
                            (event_metadata->>'to_time')::timestamp - 
                            (event_metadata->>'from_time')::timestamp
                        )) >= 15
                    """)
                )
            if store_id:
                prev_rows = prev_rows.filter(Events.store_id == store_id)
            if zone_id:
                prev_rows = prev_rows.filter(Events.zone_id == zone_id)
            else:
                prev_rows = prev_rows.filter(Events.zone_id.in_(zone_ids))

            prev_rows = prev_rows.all()

            prev_visitor_ref_nos = {row.reference_no for row in prev_rows if row.reference_no}
#
            prev_employee_rows = session.query(Events.reference_no) \
                .filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 6,
                    Events.reference_no.in_(prev_visitor_ref_nos),
                    # person_type must exist and must not be 'other'
                    Events.event_metadata["person_type"].astext.isnot(None),
                    Events.event_metadata["person_type"].astext != "other",
                )

            if store_id:
                prev_employee_rows = prev_employee_rows.filter(Events.store_id == store_id)

            if zone_id:
                prev_employee_rows = prev_employee_rows.filter(Events.zone_id == zone_id)

            prev_employee_rows = prev_employee_rows.all()

            prev_employee_ref_nos = {row.reference_no for row in prev_employee_rows if row.reference_no}
#
            prev_final_visitor_ref_nos = [ref_no for ref_no in prev_visitor_ref_nos if ref_no not in prev_employee_ref_nos]
            prev_total_visitors = len(prev_final_visitor_ref_nos)

            visitor_growth_percentage = "0.0"
            try:
                if prev_total_visitors == 0:
                    visitor_growth_percentage = "100.0" if total_visitors > 0 else "0.0"
                else:
                    gp = ((total_visitors - prev_total_visitors) / prev_total_visitors) * 100.0
                    visitor_growth_percentage = f"{gp:.1f}"
            except Exception:
                visitor_growth_percentage = "0.0"

            # 4b. shoe_trials — rows where event_metadata["trials"] is a non-empty list
            def has_trials(row):
                try:
                    trials = (row.event_metadata or {}).get("trials", [])
                    return isinstance(trials, list) and len(trials) > 0
                except Exception:
                    return False

            trial_rows = [row for row in visitor_rows if has_trials(row)]
            shoe_trials = len(trial_rows)

            # 4c. Peak hour — bucket each visitor row into a 1-hr slot using event_date + event_time

            def get_hour_bucket(row):
                """Return the hour (0-23) by combining event_date and event_time."""
                try:
                    if row.event_time is not None:
                        return row.event_time.hour
                    elif row.event_date is not None:
                        return row.event_date.hour
                except Exception:
                    pass
                return None

            hour_all_counts = defaultdict(int)      # all visitor rows per hour
            hour_trial_counts = defaultdict(int)    # trial rows per hour

            for row in visitor_rows:
                h = get_hour_bucket(row)
                if h is not None:
                    hour_all_counts[h] += 1

            for row in trial_rows:
                h = get_hour_bucket(row)
                if h is not None:
                    hour_trial_counts[h] += 1

            peak_hour = None
            peak_hour_count = 0
            if hour_all_counts:
                logger.info(f"hour_all_counts - {hour_all_counts}")
                peak_hour_int = max(hour_all_counts, key=hour_all_counts.get)

                # max(hour_all_counts, key=lambda h: hour_trial_counts.get(h, 0))
                logger.info(f"peak_hour_int - {peak_hour_int}")
                
                def fmt_hour(h):
                    start = datetime.time(h, 0)
                    end_h = (h + 1) % 24
                    end = datetime.time(end_h, 0)
                    fmt = lambda t: datetime.datetime.combine(datetime.date.today(), t).strftime("%-I%p")
                    return f"{fmt(start)} to {fmt(end)}"

                if peak_hour_int:
                    peak_hour = fmt_hour(peak_hour_int)
                    peak_hour_count = hour_trial_counts.get(peak_hour_int, 0)
            logger.info(f"peak_hour - {peak_hour, peak_hour_count}")

            # 4d. Average trial duration across all trial items in all trial rows
            total_duration_seconds = 0
            total_trial_items = 0

            for row in trial_rows:
                trials = (row.event_metadata or {}).get("trials", [])
                for trial in trials:
                    try:
                        from_ts = trial.get("from_timestamp")
                        to_ts = trial.get("to_timestamp")
                        if from_ts and to_ts:
                            # Support both datetime objects and ISO strings
                            if isinstance(from_ts, str):
                                from_ts = datetime.datetime.fromisoformat(from_ts)
                            if isinstance(to_ts, str):
                                to_ts = datetime.datetime.fromisoformat(to_ts)
                            duration = (to_ts - from_ts).total_seconds()
                            if duration > 0:
                                total_duration_seconds += duration
                                total_trial_items += 1
                    except Exception:
                        continue

            avg_trial_duration_seconds = (
                round(total_duration_seconds / total_trial_items, 2)
                if total_trial_items > 0 else 0
            )

            # Convert to mm:ss for readability
            avg_mins = int(avg_trial_duration_seconds // 60)
            avg_secs = int(avg_trial_duration_seconds % 60)
            avg_trial_duration_fmt = f"{avg_mins}m {avg_secs}s"

            flag = True
            return flag, {
                "total_visitors": total_visitors,
                "prev_day_total_visitors": prev_total_visitors,
                "growth_percentage": visitor_growth_percentage,  # +ve growth, -ve decline, None if no prev data
                "shoe_trials": shoe_trials,
                "peak_hour": peak_hour,
                "peak_hour_count": peak_hour_count,
                "avg_trial_duration_seconds": avg_trial_duration_seconds,
                "avg_trial_duration": avg_trial_duration_fmt,
            }

        except Exception as e:
            logger.exception(f"get_shoe_trials_cards error - {e}")
            return flag, {
                "total_visitors": None,
                "prev_day_total_visitors": None,
                "growth_percentage": None,
                "shoe_trials": None,
                "peak_hour": None,
                "peak_hour_count": None,
                "avg_trial_duration_seconds": None,
                "avg_trial_duration": None,
            }
        finally:
            session.close()

    def get_shoe_trial_charts(self, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Get all zones filtered by zone_id list ──
            # zone_query = (
            #     session.query(Zone)
            #     .filter(Zone.is_deleted == False)
            # )
            # if zone_id:
            #     zone_ids = zone_id if isinstance(zone_id, list) else [zone_id]
            #     zone_query = zone_query.filter(Zone.id.in_(zone_ids))

            # zones = zone_query.all()
            # zone_map = {zone.id: zone.name for zone in zones}
            # zone_ids = list(zone_map.keys())

            zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 8)
            if zone_id:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data if zone_id==zone_datum['zone_id']]
            else:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
            logger.info(f"zone_ids - {zone_ids}")
            zone_map = {zone_datum['zone_id']: zone_datum['zone_name'] for zone_datum in zone_data}

            # ── Step 2: Pull ALL behaviour_id=8 rows for all zones in one query ──
            behaviour_8_rows = session.query(Events) \
                .filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 8,
                    func.date(Events.event_date) >= from_date,
                    func.date(Events.event_date) <= to_date,
                    text("""
                        EXTRACT(EPOCH FROM (
                            (event_metadata->>'to_time')::timestamp - 
                            (event_metadata->>'from_time')::timestamp
                        )) >= 15
                    """)
                )

            if store_id:
                behaviour_8_rows = behaviour_8_rows.filter(Events.store_id == store_id)

            if zone_ids:
                behaviour_8_rows = behaviour_8_rows.filter(Events.zone_id.in_(zone_ids))

            behaviour_8_rows = behaviour_8_rows.all()
            
            # Group rows by zone_id
            rows_by_zone = defaultdict(list)
            for row in behaviour_8_rows:
                rows_by_zone[row.zone_id].append(row)

            # Collect all visitor ref_nos across all zones for a single employee query
            all_visitor_ref_nos = {row.reference_no for row in behaviour_8_rows if row.reference_no}

            # ── Step 3: Single bulk employee exclusion query across all zones ──
            employee_rows = session.query(Events.reference_no, Events.zone_id) \
                .filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 6,
                    Events.reference_no.in_(all_visitor_ref_nos),
                    Events.event_metadata["person_type"].astext.isnot(None),
                    Events.event_metadata["person_type"].astext != "other",
                )

            if store_id:
                employee_rows = employee_rows.filter(Events.store_id == store_id)

            if zone_ids:
                employee_rows = employee_rows.filter(Events.zone_id.in_(zone_ids))

            employee_rows = employee_rows.all()
            
            # Group employee ref_nos by zone_id
            employee_ref_nos_by_zone = defaultdict(set)
            for row in employee_rows:
                if row.reference_no:
                    employee_ref_nos_by_zone[row.zone_id].add(row.reference_no)

            # ── Step 4: Per zone, exclude employees and compute avg trial duration ──
            result = []
            trial_counts = {"trailed":0, "not_trailed": 0}
            
            for zid in zone_ids:
                zone_rows = rows_by_zone.get(zid, [])
                visitor_ref_nos = {row.reference_no for row in zone_rows if row.reference_no}
                employee_ref_nos = employee_ref_nos_by_zone.get(zid, set())

                # Exclude employee ref_nos
                final_visitor_ref_nos = [ref_no for ref_no in visitor_ref_nos if ref_no not in employee_ref_nos]

                # Filter zone rows to final visitors only
                visitor_rows = [
                    row for row in zone_rows
                    if row.reference_no in final_visitor_ref_nos
                ]

                total_visitors = len(visitor_rows)

                # ── Step 5: Compute average trial duration for this zone ──
                total_duration_seconds = 0
                total_trial_items = 0

                for row in visitor_rows:
                    trials = (row.event_metadata or {}).get("trials", [])
                    if not isinstance(trials, list):
                        continue
                    for trial in trials:
                        try:
                            from_ts = trial.get("from_timestamp")
                            to_ts = trial.get("to_timestamp")
                            if from_ts and to_ts:
                                if isinstance(from_ts, str):
                                    from_ts = datetime.datetime.fromisoformat(from_ts)
                                if isinstance(to_ts, str):
                                    to_ts = datetime.datetime.fromisoformat(to_ts)
                                duration = (to_ts - from_ts).total_seconds()
                                if duration > 0:
                                    total_duration_seconds += duration
                                    total_trial_items += 1
                        except Exception:
                            continue
                
                    if trials:
                        trial_counts['trailed'] += 1
                    else:
                        trial_counts['not_trailed'] += 1

                avg_duration_minutes = (
                    round((total_duration_seconds / total_trial_items) / 60, 2)
                    if total_trial_items > 0 else 0
                )

                result.append({
                    "zone_id": zid,
                    "zone_name": zone_map[zid],
                    "total_visitors": total_visitors,
                    "average_trial_duration_minutes": avg_duration_minutes,
                    "total_trial_duration_minutes": round(total_duration_seconds / 60, 2),  # ← add this
                })

            flag = True
            return flag, {"data": result, "trial_counts": trial_counts}

        except Exception as e:
            logger.exception(f"get_shoe_trial_charts error - {e}")
            return flag, {"data": [], "trial_counts": {"trailed":0, "not_trailed": 0}}
        finally:
            session.close()

    def get_shoe_trial_graphs(self, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Get all zones filtered by zone_id list ──
            # zone_query = session.query(Zone).filter(Zone.is_deleted == False)
            # if zone_id:
            #     zone_ids = zone_id if isinstance(zone_id, list) else [zone_id]
            #     zone_query = zone_query.filter(Zone.id.in_(zone_ids))

            # zones = zone_query.all()
            # zone_map = {zone.id: zone.name for zone in zones}
            # zone_ids = list(zone_map.keys())

            zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 8)
            if zone_id:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data if zone_id==zone_datum['zone_id']]
            else:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
            logger.info(f"zone_ids - {zone_ids}")
            zone_map = {zone_datum['zone_id']: zone_datum['zone_name'] for zone_datum in zone_data}

            # ── Step 2: Pull ALL behaviour_id=8 rows ──
            behaviour_8_rows = session.query(Events).filter(
                Events.is_deleted == False,
                Events.behaviour_id == 8,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                text("""
                    EXTRACT(EPOCH FROM (
                        (event_metadata->>'to_time')::timestamp - 
                        (event_metadata->>'from_time')::timestamp
                    )) >= 15
                """)
            )
            if store_id:
                behaviour_8_rows = behaviour_8_rows.filter(Events.store_id == store_id)
            if zone_ids:
                behaviour_8_rows = behaviour_8_rows.filter(Events.zone_id.in_(zone_ids))

            behaviour_8_rows = behaviour_8_rows.all()

            # ── Step 3: Bulk employee exclusion ──
            all_visitor_ref_nos = {row.reference_no for row in behaviour_8_rows if row.reference_no}

            employee_rows = session.query(Events.reference_no, Events.zone_id).filter(
                Events.is_deleted == False,
                Events.behaviour_id == 6,
                Events.reference_no.in_(all_visitor_ref_nos),
                Events.event_metadata["person_type"].astext.isnot(None),
                Events.event_metadata["person_type"].astext != "other",
            )
            if store_id:
                employee_rows = employee_rows.filter(Events.store_id == store_id)
            if zone_ids:
                employee_rows = employee_rows.filter(Events.zone_id.in_(zone_ids))

            employee_rows = employee_rows.all()

            employee_ref_nos_by_zone = defaultdict(set)
            for row in employee_rows:
                if row.reference_no:
                    employee_ref_nos_by_zone[row.zone_id].add(row.reference_no)

            # ── Step 4: Build per-zone final visitor rows ──
            rows_by_zone = defaultdict(list)
            for row in behaviour_8_rows:
                rows_by_zone[row.zone_id].append(row)

            final_visitor_rows_by_zone = {}
            for zid in zone_ids:
                zone_rows = rows_by_zone.get(zid, [])
                visitor_ref_nos = {row.reference_no for row in zone_rows if row.reference_no}
                employee_ref_nos = employee_ref_nos_by_zone.get(zid, set())
                final_visitor_ref_nos = [ref_no for ref_no in visitor_ref_nos if ref_no not in employee_ref_nos]
                final_visitor_rows_by_zone[zid] = [
                    row for row in zone_rows
                    if row.reference_no in final_visitor_ref_nos
                ]

            # ── Step 5: Build hourly structures ──
            def get_hour(row):
                try:
                    if row.event_time is not None:
                        return row.event_time.hour
                    elif row.event_date is not None:
                        return row.event_date.hour
                except Exception:
                    pass
                return None

            # Initialise both graphs with all 24 hours
            hourly_visitor_counts = {
                h: {"hour": h, "total": 0, **{zone_map[zid]: 0 for zid in zone_ids}}
                for h in range(24)
            }
            hourly_trial_duration = {
                h: {"hour": h, "total": 0.0, **{zone_map[zid]: 0.0 for zid in zone_ids}}
                for h in range(24)
            }

            for zid in zone_ids:
                zone_name = zone_map[zid]
                for row in final_visitor_rows_by_zone[zid]:
                    hour = get_hour(row)
                    if hour is None:
                        continue

                    # Graph 1 — visitor count
                    hourly_visitor_counts[hour][zone_name] += 1
                    hourly_visitor_counts[hour]["total"] += 1

                    # Graph 2 — trial duration
                    trials = (row.event_metadata or {}).get("trials", [])
                    if not isinstance(trials, list):
                        continue
                    for trial in trials:
                        try:
                            from_ts = trial.get("from_timestamp")
                            to_ts = trial.get("to_timestamp")
                            if from_ts and to_ts:
                                if isinstance(from_ts, str):
                                    from_ts = datetime.datetime.fromisoformat(from_ts)
                                if isinstance(to_ts, str):
                                    to_ts = datetime.datetime.fromisoformat(to_ts)
                                duration_minutes = (to_ts - from_ts).total_seconds() / 60
                                if duration_minutes > 0:
                                    hourly_trial_duration[hour][zone_name] += round(duration_minutes, 2)
                                    hourly_trial_duration[hour]["total"] += round(duration_minutes, 2)
                        except Exception:
                            continue

            # Round totals and convert to sorted lists
            for h in range(24):
                hourly_trial_duration[h]["total"] = round(hourly_trial_duration[h]["total"], 2)
                for zid in zone_ids:
                    zone_name = zone_map[zid]
                    hourly_trial_duration[h][zone_name] = round(hourly_trial_duration[h][zone_name], 2)

            flag = True
            return flag, {
                "hourly_visitor_counts": list(hourly_visitor_counts.values()),
                "hourly_trial_duration": list(hourly_trial_duration.values()),
            }

        except Exception as e:
            logger.exception(f"get_shoe_trial_graphs error - {e}")
            return flag, {"hourly_visitor_counts": [], "hourly_trial_duration": []}
        finally:
            session.close()

    def get_shoe_trial_raw_logs(self, page_no, page_limit, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Get all zones filtered by zone_id list ──
            # zone_query = session.query(Zone).filter(Zone.is_deleted == False)
            # if zone_id:
            #     zone_ids = zone_id if isinstance(zone_id, list) else [zone_id]
            #     zone_query = zone_query.filter(Zone.id.in_(zone_ids))

            # zones = zone_query.all()
            # zone_map = {zone.id: zone.name for zone in zones}
            # zone_ids = list(zone_map.keys())

            zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 8)
            if zone_id:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data if zone_id==zone_datum['zone_id']]
            else:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
            logger.info(f"zone_ids - {zone_ids}")
            zone_map = {zone_datum['zone_id']: zone_datum['zone_name'] for zone_datum in zone_data}

            # ── Step 2: Pull ALL behaviour_id=8 rows ordered latest first ──
            behaviour_8_rows = session.query(Events).filter(
                Events.is_deleted == False,
                Events.behaviour_id == 8,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                    text("""
                        EXTRACT(EPOCH FROM (
                            (event_metadata->>'to_time')::timestamp - 
                            (event_metadata->>'from_time')::timestamp
                        )) >= 15
                    """)
            )
            if store_id:
                behaviour_8_rows = behaviour_8_rows.filter(Events.store_id == store_id)
            if zone_ids:
                behaviour_8_rows = behaviour_8_rows.filter(Events.zone_id.in_(zone_ids))

            total_counts = behaviour_8_rows.count()  # Get total count before pagination
            logger.info(f"Total behaviour_id=8 rows fetched for raw logs: {total_counts}")
            
            offset_val = (page_no - 1) * page_limit
            
            behaviour_8_rows = behaviour_8_rows.order_by(
                Events.event_date.desc(),
                Events.event_time.desc()
            )\
                .offset(offset_val)\
                .limit(page_limit)\
                .all()

            # ── Step 3: Bulk employee exclusion ──
            all_visitor_ref_nos = {row.reference_no for row in behaviour_8_rows if row.reference_no}

            employee_rows = session.query(Events.reference_no, Events.zone_id).filter(
                Events.is_deleted == False,
                Events.behaviour_id == 6,
                Events.reference_no.in_(all_visitor_ref_nos),
                Events.event_metadata["person_type"].astext.isnot(None),
                Events.event_metadata["person_type"].astext != "other",
            )
            if store_id:
                employee_rows = employee_rows.filter(Events.store_id == store_id)
            if zone_ids:
                employee_rows = employee_rows.filter(Events.zone_id.in_(zone_ids))

            employee_ref_nos_by_zone = defaultdict(set)
            for row in employee_rows.all():
                if row.reference_no:
                    employee_ref_nos_by_zone[row.zone_id].add(row.reference_no)

            # ── Step 4: Build raw logs preserving order ──
            raw_logs = []

            for row in behaviour_8_rows:
                zid = row.zone_id
                employee_ref_nos = employee_ref_nos_by_zone.get(zid, set())

                # Skip employees
                if row.reference_no in employee_ref_nos:
                    continue

                # ── Event date and time ──
                event_date = str(row.event_date.date()) if row.event_date else None
                event_time = str(row.event_time) if row.event_time else (
                    str(row.event_date.time()) if row.event_date else None
                )

                # ── First image path ──
                try:
                    image_paths = row.image_paths
                    if isinstance(image_paths, str):
                        image_paths = eval(image_paths)
                    first_image = "data/img/"+image_paths[0] if image_paths else None
                except Exception:
                    first_image = None

                # ── Trials — all elements collapsed into a list ──
                trials = (row.event_metadata or {}).get("trials", [])
                has_trials = isinstance(trials, list) and len(trials) > 0

                trial_details = []
                total_duration_seconds = 0
                total_duration_minutes = 0
                
                event_metadata = row.event_metadata
                if isinstance(event_metadata, str):
                    try:
                        event_metadata = json.loads(event_metadata)
                    except Exception:
                        pass
                                                    
                from_event_timestamp, to_event_timestamp, visited_time_duration_seconds = None, None, None
                
                from_event_timestamp = dateutil_parse(event_metadata["from_time"]) if event_metadata.get("from_time") else 0
                to_event_timestamp = dateutil_parse(event_metadata["to_time"]) if event_metadata.get("to_time") else 0
                visited_time_duration_seconds = (to_event_timestamp - from_event_timestamp).total_seconds() if from_event_timestamp and to_event_timestamp else None

                if has_trials:
                    
                    for trial in trials:
                        try:
                            from_ts = trial.get("from_timestamp")
                            to_ts = trial.get("to_timestamp")

                            if isinstance(from_ts, str):
                                from_ts = datetime.datetime.fromisoformat(from_ts)
                            if isinstance(to_ts, str):
                                to_ts = datetime.datetime.fromisoformat(to_ts)

                            duration_seconds = None
                            duration_minutes = None
                            if from_ts and to_ts:
                                diff = (to_ts - from_ts).total_seconds()
                                if diff > 0:
                                    duration_seconds = round(diff, 2)
                                    duration_minutes = round(diff / 60, 2)

                            trial_details.append({
                                "from_time": from_ts.isoformat() if from_ts else None,
                                "to_time": to_ts.isoformat() if to_ts else None,
                                "duration_seconds": duration_seconds,
                                "duration_minutes": duration_minutes,
                            })
                            total_duration_seconds += duration_seconds if duration_seconds else 0
                            total_duration_minutes += duration_minutes if duration_minutes else 0

                        except Exception as e1:
                            logger.warning(f"get_shoe_trail_raw_logs error loop - {e1}")
                            continue

                raw_logs.append({
                    "id": row.id,
                    "from_event_timestamp": from_event_timestamp,
                    "to_event_timestamp": to_event_timestamp,
                    "zone_id": zid,
                    "zone_name": zone_map.get(zid),
                    "image_path": first_image,
                    "trials": trial_details if trial_details else None,
                    "total_duration_seconds_shoe_trial": total_duration_seconds,
                    "total_duration_minutes_shoe_trial": total_duration_minutes,
                    "visited_time_duration_seconds": visited_time_duration_seconds,
                    "shoe_trial_flag": has_trials
                })

            flag = True
            return flag, raw_logs, total_counts

        except Exception as e:
            logger.exception(f"get_shoe_trial_raw_logs error - {e}")
            return flag, [], 0
        finally:
            session.close()

    def get_billing_counter_cards(self, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Get zones for behaviour_id=9 ──
            zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 9)
            if zone_id:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data if zone_id == zone_datum['zone_id']]
            else:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
            logger.info(f"zone_ids - {zone_ids}")
            zone_map = {zone_datum['zone_id']: zone_datum['zone_name'] for zone_datum in zone_data}

            total_zones = len(zone_ids)

            if not zone_ids:
                return True, {
                    "total_zones": 0,
                    "active_zones": 0,
                    "total_average_wait_time_minutes": 0,
                    "average_visitors_per_hour": 0,
                }

            # ── Step 2: Pull ALL behaviour_id=9 rows ──
            behaviour_9_rows = session.query(Events).filter(
                Events.is_deleted == False,
                Events.behaviour_id == 9,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
            )
            if store_id:
                behaviour_9_rows = behaviour_9_rows.filter(Events.store_id == store_id)
            if zone_ids:
                behaviour_9_rows = behaviour_9_rows.filter(Events.zone_id.in_(zone_ids))

            behaviour_9_rows = behaviour_9_rows.all()

            if not behaviour_9_rows:
                return True, {
                    "total_zones": total_zones,
                    "active_zones": 0,
                    "total_average_wait_time_minutes": 0,
                    "average_visitors_per_hour": 0,
                }
                
            visitors_ref_ids = [ev.reference_no for ev in behaviour_9_rows if ev.reference_no]
            
            employee_behaviour_6_rows = session.query(Events.reference_no).filter(
                Events.is_deleted == False,
                Events.behaviour_id == 6,
                func.date(Events.event_date) >= from_date,
                func.date(Events.event_date) <= to_date,
                Events.reference_no.in_(visitors_ref_ids),
                Events.event_metadata["person_type"].astext.isnot(None),
                Events.event_metadata["person_type"].astext != "other",
            ).all()

            employee_ref_ids = [row.reference_no for row in employee_behaviour_6_rows if row.reference_no]
            behaviour_9_rows_to_consider = []
            for row in behaviour_9_rows:
                if row.reference_no in employee_ref_ids:
                    continue
                behaviour_9_rows_to_consider.append(row)
            
            behaviour_9_rows = behaviour_9_rows_to_consider

            # ── Step 3: Active zones — zones that have at least one log ──
            active_zone_ids = {row.zone_id for row in behaviour_9_rows}
            active_zones = len(active_zone_ids)

            total_duration_seconds = 0
            duration_count = 0
            hourly_counts = defaultdict(int)

            for row in behaviour_9_rows:
                # ── Step 4: Average wait time across all rows ──
                # duration is directly available in event_metadata as seconds
                try:
                    duration = (row.event_metadata or {}).get("duration")
                    if duration is not None and float(duration) > 0:
                        total_duration_seconds += float(duration)
                        duration_count += 1
                except Exception:
                    continue

                # ── Step 5: Average visitors per hour ──
                # Bucket all rows into hours and compute mean across occupied hours
                try:
                    if row.event_time is not None:
                        hour = row.event_time.hour
                    elif row.event_date is not None:
                        hour = row.event_date.hour
                    else:
                        continue
                    hourly_counts[hour] += 1
                except Exception:
                    continue

            avg_wait_time_minutes = (
                round((total_duration_seconds / duration_count) / 60, 2)
                if duration_count > 0 else 0
            )

            avg_visitors_per_hour = (
                round(sum(hourly_counts.values()) / len(hourly_counts), 2)
                if hourly_counts else 0
            )

            # ── Peak hour ──
            if hourly_counts:
                peak_hour_int = max(hourly_counts, key=lambda h: hourly_counts[h])
                peak_hour_count = hourly_counts[peak_hour_int]
                start = datetime.datetime.strptime(str(peak_hour_int), "%H")
                end = datetime.datetime.strptime(str((peak_hour_int + 1) % 24), "%H")
                peak_hour = f"{start.strftime('%-I%p')} to {end.strftime('%-I%p')}"
            else:
                peak_hour = None
                peak_hour_count = 0

            flag = True
            return flag, {
                "total_zones": total_zones,
                "active_zones": active_zones,
                "total_average_wait_time_minutes": avg_wait_time_minutes,
                "average_visitors_per_hour": avg_visitors_per_hour,
                "peak_hour": peak_hour,
                "peak_hour_count": peak_hour_count
            }

            
        except Exception as e:
            logger.exception(f"get_billing_counter_cards error - {e}")
            return False, {
                "total_zones": None,
                "active_zones": None,
                "total_average_wait_time_minutes": None,
                "average_visitors_per_hour": None,
                "peak_hour": None,
                "peak_hour_count": None
            }
        finally:
            session.close()

    def get_billing_counter_graph_n_chart(self, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Get zones for behaviour_id=9 ──
            zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 9)
            if zone_id:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data if zone_id == zone_datum['zone_id']]
            else:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
            logger.info(f"zone_ids - {zone_ids}")

            if not zone_ids:
                return True, {
                    "wait_time_distribution": [],
                    "hourly_distribution": [],
                    "weekly_peak_hours": [],
                }

            # ── Step 2: Pull behaviour_id=9 rows for given date range ──
            def fetch_rows(start, end):
                q = session.query(Events).filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 9,
                    func.date(Events.event_date) >= start,
                    func.date(Events.event_date) <= end,
                    Events.zone_id.in_(zone_ids),
                )
                if store_id:
                    q = q.filter(Events.store_id == store_id)
                
                q = q.all()
                visitors_ref_ids = [ev.reference_no for ev in q if ev.reference_no]
                
                emp_q = session.query(Events).filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 6,
                    func.date(Events.event_date) >= start,
                    func.date(Events.event_date) <= end,
                    Events.zone_id.in_(zone_ids),
                    Events.reference_no.in_(visitors_ref_ids),
                    Events.event_metadata["person_type"].astext.isnot(None),
                    Events.event_metadata["person_type"].astext != "other",
                ).all()
                
                employee_ref_ids = [ev.reference_no for ev in emp_q if ev.reference_no]
                
                rows_to_consider = []
                for row in q:
                    if row.reference_no in employee_ref_ids:
                        continue
                    rows_to_consider.append(row)

                return rows_to_consider

            behaviour_9_rows = fetch_rows(from_date, to_date)

            # ── Helper: get duration in minutes from event_metadata ──
            def get_duration_minutes(row):
                try:
                    duration = (row.event_metadata or {}).get("duration")
                    if duration is not None:
                        return float(duration) / 60
                except Exception:
                    pass
                return None

            # ── Helper: get hour from row ──
            def get_hour(row):
                try:
                    if row.event_time is not None:
                        return row.event_time.hour
                    elif row.event_date is not None:
                        return row.event_date.hour
                except Exception:
                    pass
                return None

            # ── Helper: format hour as "3PM to 4PM" ──
            def fmt_hour(h):
                start = datetime.datetime.strptime(str(h), "%H")
                end = datetime.datetime.strptime(str((h + 1) % 24), "%H")
                return f"{start.strftime('%-I%p')} to {end.strftime('%-I%p')}"

            # ──────────────────────────────────────────────
            # Output 1: Wait time distribution (pie chart)
            # ──────────────────────────────────────────────
            buckets = {
                "< 5 mins":      0,
                "5 - 10 mins":   0,
                "10 - 15 mins":  0,
                "15 - 20 mins":  0,
                "> 20 mins":     0,
            }

            for row in behaviour_9_rows:
                mins = get_duration_minutes(row)
                if mins is None:
                    continue
                if mins < 5:
                    buckets["< 5 mins"] += 1
                elif mins < 10:
                    buckets["5 - 10 mins"] += 1
                elif mins < 15:
                    buckets["10 - 15 mins"] += 1
                elif mins < 20:
                    buckets["15 - 20 mins"] += 1
                else:
                    buckets["> 20 mins"] += 1

            wait_time_distribution = [
                {"label": label, "count": count}
                for label, count in buckets.items()
            ]

            # ──────────────────────────────────────────────
            # Output 2: Hourly distribution (0–23)
            # ──────────────────────────────────────────────
            hourly_counts = defaultdict(int)

            for row in behaviour_9_rows:
                h = get_hour(row)
                if h is not None:
                    hourly_counts[h] += 1

            hourly_distribution = [
                {"hour": h, "hour_label": fmt_hour(h), "count": hourly_counts.get(h, 0)}
                for h in range(24)
            ]

            # ──────────────────────────────────────────────
            # Output 3: Peak hour count for last 7 weekdays
            # ──────────────────────────────────────────────
            # Build list of last 7 dates going back from to_date
            if isinstance(to_date, str):
                to_date_dt = datetime.date.fromisoformat(to_date)
            else:
                to_date_dt = to_date

            last_7_dates = [to_date_dt - datetime.timedelta(days=i) for i in range(6, -1, -1)]

            # Fetch all rows for the last 7 days in one query
            week_start = last_7_dates[0]
            week_rows = fetch_rows(week_start, to_date_dt)

            # Group rows by date
            rows_by_date = defaultdict(list)
            for row in week_rows:
                try:
                    row_date = row.event_date.date() if row.event_date else None
                    if row_date:
                        rows_by_date[row_date].append(row)
                except Exception:
                    continue

            weekly_peak_hours = []
            for day_date in last_7_dates:
                day_rows = rows_by_date.get(day_date, [])

                day_hourly = defaultdict(int)
                for row in day_rows:
                    h = get_hour(row)
                    if h is not None:
                        day_hourly[h] += 1

                if day_hourly:
                    peak_h = max(day_hourly, key=day_hourly.get)
                    peak_count = day_hourly[peak_h]
                    peak_hour_label = fmt_hour(peak_h)
                else:
                    peak_h = None
                    peak_count = 0
                    peak_hour_label = None

                weekly_peak_hours.append({
                    "date": str(day_date),
                    "day": day_date.strftime("%A"),      # Monday, Tuesday, ...
                    "peak_hour": peak_hour_label,        # e.g. "3PM to 4PM"
                    "peak_hour_count": peak_count,
                })

            flag = True
            return flag, {
                "wait_time_distribution": wait_time_distribution,
                "hourly_distribution": hourly_distribution,
                "weekly_peak_hours": weekly_peak_hours,
            }

        except Exception as e:
            logger.exception(f"get_billing_counter_graph_n_chart error - {e}")
            return False, {
                "wait_time_distribution": [],
                "hourly_distribution": [],
                "weekly_peak_hours": [],
            }
        finally:
            session.close()

    def get_billing_counter_raw_logs(self, page_no, page_limit, store_id, from_date, to_date, zone_id, person_types=None):
        try:
            flag = False
            session = self.Session()

            # ── Step 1: Get zones for behaviour_id=9 ──
            zone_data = self.get_zones_by_store_id_n_behaviour_id(store_id, 9)
            if zone_id:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data if zone_id == zone_datum['zone_id']]
            else:
                zone_ids = [zone_datum['zone_id'] for zone_datum in zone_data]
            logger.info(f"zone_ids - {zone_ids}")

            if not zone_ids:
                return True, {
                    "wait_time_distribution": [],
                    "hourly_distribution": [],
                    "weekly_peak_hours": [],
                }

            # ── Step 2: Pull behaviour_id=9 rows for given date range ──
            def fetch_rows(start, end):                
                q = session.query(Events).filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 9,
                    func.date(Events.event_date) >= start,
                    func.date(Events.event_date) <= end,
                    Events.zone_id.in_(zone_ids),
                )
                if store_id:
                    q = q.filter(Events.store_id == store_id)
                
                q = q.order_by(
                    Events.event_date.desc(),
                    Events.event_time.desc()
                )
                
                q = q.all()
                visitors_ref_ids = [ev.reference_no for ev in q if ev.reference_no]
                
                emp_q = session.query(Events).filter(
                    Events.is_deleted == False,
                    Events.behaviour_id == 6,
                    func.date(Events.event_date) >= start,
                    func.date(Events.event_date) <= end,
                    Events.zone_id.in_(zone_ids),
                    Events.reference_no.in_(visitors_ref_ids),
                    Events.event_metadata["person_type"].astext.isnot(None),
                    Events.event_metadata["person_type"].astext != "other",
                ).all()
                
                employee_ref_ids = [ev.reference_no for ev in emp_q if ev.reference_no]
                
                rows_to_consider = []
                for row in q:
                    if row.reference_no in employee_ref_ids:
                        continue
                    rows_to_consider.append(row)
                
                return rows_to_consider

            behaviour_9_rows = fetch_rows(from_date, to_date)
            offset_val = (page_no - 1) * page_limit
            total_logs = len(behaviour_9_rows)
            behaviour_9_rows = behaviour_9_rows[offset_val:offset_val + page_limit]

            data = []
            
            for row in behaviour_9_rows:
                if row.event_metadata:
                    duration_seconds = row.event_metadata.get('duration', 0)
                    from_time_str = row.event_metadata.get('from_time', '')
                    to_time_str = row.event_metadata.get('to_time', '')

                try:
                    dash_image_path, dash_image_path_thumbnail = "", ""
                    dash_image_path = image_util.get_image_url(eval(row.image_paths)[0], thumbnail=False) or ""
                    dash_image_path_thumbnail = image_util.get_image_url(eval(row.image_paths)[0], thumbnail=True) or ""
                except:
                    pass

                data.append({
                    "id": row.id,
                    "zone_id": row.zone_id,
                    "zone_name": next((zd['zone_name'] for zd in zone_data if zd['zone_id'] == row.zone_id), None),
                    "from_time": from_time_str,
                    "to_time": to_time_str,
                    "duration_minutes": duration_seconds / 60 if duration_seconds else None,
                    "image": dash_image_path,
                    "image_thumbnail": dash_image_path_thumbnail,
                })

            flag = True
            return flag, data, total_logs
        
        except Exception as e:
            logger.warning(f"get_billing_counter_raw_logs error - {e}")
            return False, [], 0
        
        finally:
            session.close()
            
    def find_corrupt_row(self, store_id=18, step=50000):
        session = self.Session()
        try:
            # get min and max id for store
            min_id, max_id = session.query(
                func.min(Events.id), 
                func.max(Events.id)
            ).filter(Events.store_id == store_id).one()
            print(f"ID range: {min_id} - {max_id}")

            corrupt_ranges = []
            current = min_id

            while current < max_id:
                end = min(current + step, max_id)
                try:
                    session.query(Events).filter(
                        Events.store_id == store_id,
                        Events.id.between(current, end)
                    ).all()
                    print(f"✅ OK: {current} - {end}")

                except Exception as e:
                    print(f"❌ CORRUPT range found: {current} - {end} → {e}")
                    corrupt_ranges.append((current, end))

                    # binary search to narrow down
                    lo, hi = current, end
                    while lo < hi:
                        mid = (lo + hi) // 2
                        try:
                            # need a fresh session after every error
                            session.close()
                            session = self.Session()
                            session.query(Events).filter(
                                Events.store_id == store_id,
                                Events.id.between(lo, mid)
                            ).all()
                            lo = mid + 1  # left half fine, move right
                        except Exception:
                            session.close()
                            session = self.Session()
                            hi = mid  # corrupt in left half

                    print(f"🔍 Corrupt row likely near id: {lo}")

                    # fresh session before continuing outer loop
                    session.close()
                    session = self.Session()

                current = end + 1

            print(f"\nSummary - Corrupt ranges: {corrupt_ranges}")
            return corrupt_ranges

        except Exception as e:
            print(f"Error: {e}")
            return []
        finally:
            session.close()

    def find_corrupt_metadata_row(self, store_id=18, step=10000):
        session = self.Session()
        try:
            min_id, max_id = session.query(
                func.min(Events.id),
                func.max(Events.id)
            ).filter(Events.store_id == store_id).one()
            print(f"ID range: {min_id} - {max_id}")

            corrupt_ranges = []
            current = min_id

            while current < max_id:
                end = min(current + step, max_id)
                try:
                    session.query(
                        Events.id,
                        Events.event_metadata
                    ).filter(
                        Events.store_id == store_id,
                        Events.behaviour_id == 1,
                        Events.is_deleted == False,
                        Events.id.between(current, end)
                    ).all()
                    print(f"✅ OK: {current} - {end}")

                except Exception as e:
                    print(f"❌ CORRUPT range found: {current} - {end} → {e}")
                    corrupt_ranges.append((current, end))

                    # binary search to narrow down
                    lo, hi = current, end
                    while lo < hi:
                        mid = (lo + hi) // 2
                        try:
                            session.close()
                            session = self.Session()
                            session.query(
                                Events.id,
                                Events.event_metadata
                            ).filter(
                                Events.store_id == store_id,
                                Events.behaviour_id == 1,
                                Events.is_deleted == False,
                                Events.id.between(lo, mid)
                            ).all()
                            lo = mid + 1
                        except Exception:
                            session.close()
                            session = self.Session()
                            hi = mid

                    print(f"🔍 Corrupt metadata row likely near id: {lo}")

                    # check the exact row
                    try:
                        session.close()
                        session = self.Session()
                        row = session.query(
                            Events.id,
                            Events.event_metadata
                        ).filter(Events.id == lo).first()
                        print(f"🔍 Corrupt row data: {row}")
                    except Exception as ex:
                        print(f"🔍 Cannot read row {lo}: {ex}")

                    session.close()
                    session = self.Session()

                current = end + 1

            print(f"\nSummary - Corrupt ranges: {corrupt_ranges}")
            return corrupt_ranges

        except Exception as e:
            print(f"Error: {e}")
            return []
        finally:
            session.close()
            


    def get_customer_dwell_logs(self, store_id, target_date='2026-06-12'):
        """
        Retrieves customer dwell zone events by filtering out employee events,
        along with their person embeddings.
        """
        session = self.Session()
        try:
            if isinstance(target_date, str):
                target_date = datetime.datetime.strptime(target_date, "%Y-%m-%d").date()
            
            # Query Events joined with EventsPersonEmbeddings to get person embeddings
            dwell_query = session.query(Events, EventsPersonEmbeddings).outerjoin(
                EventsPersonEmbeddings,
                Events.id == EventsPersonEmbeddings.event_id
            ).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 2,
                Events.is_deleted == False,
                func.date(Events.event_date) == target_date
            )
            dwell_rows = dwell_query.all()
            
            # Map query tuples to dictionaries and attach embeddings
            dwell_events = []
            for event, emb in dwell_rows:
                event_dict = {c.name: getattr(event, c.name) for c in Events.__table__.columns}
                event_dict['event_person_embedding'] = None
                if emb:
                    event_dict['event_person_embedding'] = emb.embedding
                dwell_events.append(event_dict)
            
            visitors_ref_ids = [event['reference_no'] for event in dwell_events if event['reference_no']]
            if not visitors_ref_ids:
                return []
                
            # Query employee reference numbers (behaviour_id = 6)
            employee_query = session.query(Events.reference_no).filter(
                Events.store_id == store_id,
                Events.behaviour_id == 6,
                Events.is_deleted == False,
                func.date(Events.event_date) == target_date,
                Events.reference_no.in_(visitors_ref_ids),
                Events.event_metadata['person_type'].astext.isnot(None),
                Events.event_metadata['person_type'].astext != 'other'
            )
            employee_ref_ids = {row[0] for row in employee_query.all()}
            
            customer_events = [
                event for event in dwell_events 
                if event['reference_no'] not in employee_ref_ids
            ]
            return customer_events
        except Exception as e:
            logger.exception(f"Error in get_customer_dwell_logs: {e}")
            return []
        finally:
            session.close()

    def get_dwell_logs_with_embeddings(self, store_id=18, date="2026-06-12", zone_ids=None):
        
        if date is None:
            date = datetime.date.today()
        
        session = self.Session()
        
        try:

            query = session.query(Events, EventsPersonEmbeddings).outerjoin(
                EventsPersonEmbeddings,
                Events.id == EventsPersonEmbeddings.event_id
            ).filter(
                Events.is_deleted == False,
                Events.behaviour_id==2
            )
            
            if date:
                query = query.filter(func.date(Events.event_date) == date)
                
            if store_id:
                query = query.filter(Events.store_id == store_id)
            
            if zone_ids:
                query = query.filter(Events.zone_id.in_(zone_ids))
            
            rows = query.all()
            
            result = []
            for event, emb in rows:
                event_dict = {c.name: getattr(event, c.name) for c in Events.__table__.columns}
                event_dict['event_person_embedding'] = None
                if emb:
                    event_dict['event_person_embedding'] = emb.embedding
                else:
                    logger.info(f"get_dwell_logs_with_embeddings - no embeddings - {event.id}")
                result.append(event_dict)
                
            return result
         
        except Exception as e:
            logger.exception(f"Error fetching dwell logs with embeddings - {e}")
            
            return []
        
        finally:
            session.close()
   

   



   
