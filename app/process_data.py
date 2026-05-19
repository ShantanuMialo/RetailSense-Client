import os
import json
from database_config import Database
import logging
from logging.handlers import RotatingFileHandler
import datetime
import time
import shutil
from dateutil.parser import parse as dateutil_parse

import config
logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/process_data.log', maxBytes=25 * 1024 * 1024, backupCount=3)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)

class ProcessData:
    def __init__(self):
        self.db = Database()

    def process_staff_interactions(self):
        from_date = datetime.datetime.now().date()
        to_date = datetime.datetime.now().date()

        # stores_data = self.db.get_stores_by_organization_id(config.ORGANIZATION_ID)
        stores_data = self.db.get_all_stores_dict()
        
        for stores_datum in stores_data:
            store_id = stores_datum['id']
            store_name = stores_datum['name']
            zones_data = self.db.get_zones_by_store_id(store_id)
            for zones_datum in zones_data:
                zone_id = zones_datum['id']
                zone_name = zones_datum['name']
                
                visitor_results, visitor_ref_nos, employee_results, employee_ref_nos, behaviour6_visitor_results = \
                    self.db.get_data_to_map_staff_interactions(store_id, from_date, to_date, zone_id)
                
                employee_data = []
                for employee_result in employee_results:
                    meta = {}
                    if employee_result.event_metadata:
                        if isinstance(employee_result.event_metadata, dict):
                            meta = employee_result.event_metadata
                        elif isinstance(employee_result.event_metadata, str):
                            try:
                                meta = json.loads(employee_result.event_metadata)
                            except Exception:
                                meta = {}
                    
                    employee_data.append({
                        "id": employee_result.id,
                        "reference_no": employee_result.reference_no,
                        "from_time": meta["from_time"],
                        "to_time": meta["to_time"],
                        "duration": meta["duration"],})
                
                behaviour6_visitor_data = {}
                for behaviour6_visitor_result in behaviour6_visitor_results:
                    behaviour6_visitor_data[behaviour6_visitor_result.reference_no] = behaviour6_visitor_result.id
                
                update_data = {}
                for visitor_result in visitor_results:
                    meta = {}
                    if visitor_result.event_metadata:
                        if isinstance(visitor_result.event_metadata, dict):
                            meta = visitor_result.event_metadata
                        elif isinstance(visitor_result.event_metadata, str):
                            try:
                                meta = json.loads(visitor_result.event_metadata)
                            except Exception:
                                meta = {}
                    
                    if not meta:
                        continue

                    visitor_from_time = dateutil_parse(meta["from_time"])
                    visitor_to_time = dateutil_parse(meta["to_time"])
                    
                    staff_interaction_flag = False
                    # logger.info(f"???????????? {type(visitor_from_time), type(visitor_to_time), visitor_from_time, visitor_to_time}")

                    for employee_datum in employee_data:
                        employee_from_time = dateutil_parse(employee_datum["from_time"])
                        employee_to_time = dateutil_parse(employee_datum["to_time"])
                        # logger.info(f"!!!!!!!!!!!!!!!! {type(employee_from_time), type(employee_to_time), employee_from_time, employee_to_time}")

                        if visitor_from_time <= employee_to_time and employee_from_time <= visitor_to_time:
                            logger.info(f"process_staff_interactions - interaction found for the visitor event_id - {visitor_result.id} with the employee event_id - {employee_datum.id}")
                            staff_interaction_flag = True

                            # overlap start = latest of the two start times
                            interaction_from_time = max(visitor_from_time, employee_from_time)
                            # overlap end = earliest of the two end times
                            interaction_to_time = min(visitor_to_time, employee_to_time)
                            # duration of interaction
                            interaction_duration = interaction_to_time - interaction_from_time

                            update_id = behaviour6_visitor_data.get(visitor_result.reference_no, None)
                            if update_id:
                                update_data[update_id] = {
                                    "staff_interaction_flag": staff_interaction_flag,
                                    "interaction_from_time": interaction_from_time,
                                    "interaction_to_time": interaction_to_time,
                                    "interaction_duration": interaction_duration,   
                                }
                                
                            break
                        
                update_flag = self.db.update_staff_interaction_flag(update_data)
                logger.info(f"update the staff interaction flag - {update_flag}")
                
                
obj = ProcessData()
if config.process_data_event_flag:
    while True:
        obj.process_staff_interactions()
        time.sleep(config.process_data_event_interval)