import os
import json
from database_config import Database
from flask import Flask, jsonify, send_from_directory, request
from flask_cors import CORS
import jwt
from functools import wraps
import logging 
import ssl
import traceback
import base64
import datetime
import cv2
from flask_sock import Sock
import time

heatmap_data = {
  "data": [
    {"value": 9.8, "x": 509.7, "y": 388.1},
    {"value": 9.7, "x": 510.2, "y": 387.9},
    {"value": 9.5, "x": 508.9, "y": 389.2},
    {"value": 9.2, "x": 511.3, "y": 386.5},
    {"value": 8.9, "x": 507.2, "y": 390.1},
    {"value": 8.9, "x": 507.2, "y": 390.1},
    
    {"value": 9.8, "x": 640.9, "y": 243.5},
    {"value": 9.6, "x": 641.7, "y": 242.8},
    {"value": 9.4, "x": 639.5, "y": 244.2},
    {"value": 9.1, "x": 643.1, "y": 241.9},
    {"value": 8.8, "x": 638.2, "y": 245.3},
    {"value": 8.8, "x": 611.2, "y": 215.3},
    {"value": 9.8, "x": 620.9, "y": 253.5},
    {"value": 9.6, "x": 631.7, "y": 262.8},
    {"value": 9.4, "x": 649.5, "y": 274.2},
    {"value": 9.1, "x": 653.1, "y": 281.9},
    {"value": 8.8, "x": 611.2, "y": 255.3},
    {"value": 9.8, "x": 622.9, "y": 253.5},
    {"value": 9.6, "x": 633.7, "y": 262.8},
    {"value": 9.4, "x": 644.5, "y": 274.2},
    {"value": 9.1, "x": 655.1, "y": 281.9},
    {"value": 8.8, "x": 666.2, "y": 255.3},
    {"value": 8.8, "x": 677.2, "y": 255.3},
    {"value": 9.8, "x": 688.9, "y": 253.5},
    {"value": 9.6, "x": 699.7, "y": 262.8},
    {"value": 9.4, "x": 600.5, "y": 274.2},
    {"value": 9.1, "x": 660.1, "y": 281.9},
    {"value": 8.8, "x": 669.2, "y": 255.3},
    
    {"value": 9.8, "x": 376.6, "y": 267.4},
    {"value": 9.5, "x": 377.2, "y": 266.8},
    {"value": 9.3, "x": 375.1, "y": 268.1},
    {"value": 9.0, "x": 378.3, "y": 265.9},
    {"value": 8.7, "x": 374.2, "y": 269.2},
    
    {"value": 9.9, "x": 342.3, "y": 11.7},
    {"value": 9.7, "x": 334.1, "y": 12.2},
    {"value": 9.4, "x": 344.5, "y": 10.9},
    {"value": 9.2, "x": 355.0, "y": 13.0},
    {"value": 8.9, "x": 366.4, "y": 10.1},
    {"value": 8.9, "x": 377.4, "y": 10.1},
    
    {"value": 9.8, "x": 392.2, "y": 254.8},
    {"value": 9.6, "x": 393.1, "y": 254.0},
    {"value": 9.4, "x": 391.3, "y": 255.6},
    {"value": 9.1, "x": 394.2, "y": 253.2},
    {"value": 8.8, "x": 390.1, "y": 256.4},
    
    {"value": 9.9, "x": 675.3, "y": 21.6},
    {"value": 9.7, "x": 616.1, "y": 22.1},
    {"value": 9.5, "x": 624.4, "y": 21.0},
    {"value": 9.2, "x": 637.2, "y": 22.8},
    {"value": 8.9, "x": 643.5, "y": 20.4},
    {"value": 9.2, "x": 657.2, "y": 22.8},
    {"value": 8.9, "x": 663.5, "y": 20.4},
    {"value": 9.2, "x": 677.2, "y": 22.8},
    {"value": 8.9, "x": 683.5, "y": 20.4},
  
  ]
}

from storage import Storage
storage = Storage()

image_util = storage.storage_class()

ssl._create_default_https_context = ssl._create_unverified_context


logger = logging.getLogger(__name__)
app = Flask(__name__)
CORS(app)
sock = Sock(app)
app.config['SOCK_SERVER_OPTIONS'] = {'ping_interval': 25}

db = Database()

app.config['SECRET_KEY'] = 'samplesecretkey'
os.makedirs('data/live_snapshot', exist_ok=True)
os.makedirs('data/reports', exist_ok=True)

@app.route('/dashboard/')
def send_dash_home():
    return send_from_directory('dashboard', 'index.html')

@app.route('/dashboard/<path:path>')
def send_dash_all(path):
    return send_from_directory('dashboard', path)

@app.route('/assets/<path:path>')
def send_assets_all(path):
    return send_from_directory('dashboard/assets', path)

@app.route('/floormap/<path:path>')
def send_floormap(path):
    return send_from_directory('data/floormap/', path)

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token,credentials = None, None

        if 'x-access-token' in request.headers:
            token = request.headers['x-access-token']

        if not token:
            return jsonify({'message': 'Token is missing!'}), 401
        try:
            # credentials = {}
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            # current_user = User.query.filter_by(public_id=data['public_id']).first()
            credentials = {'user_id': data['user_id'], 
                           'access_level_data':{}
                           }

            access_level_data = db.get_raw_access_levels()

            user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id=0)

            credentials['user_organization_id'] = user_organization_id
            credentials['user_store_permission'] = user_store_permission
            
            if credentials['user_organization_id'] != None:
                for access_level_id, access_level_name in access_level_data.items():
                    access_level_flag = db.check_user_access_level(credentials['user_id'], credentials['user_organization_id'], access_level_name)
                    credentials['access_level_data'][access_level_name] = access_level_flag

            else:
                for access_level_id, access_level_name in access_level_data.items():
                    credentials['access_level_data'][access_level_name] = True                

        except:
            traceback.print_exc()
            return jsonify({'message': 'Token is invalid!'}), 401

        return f(credentials, *args, **kwargs)

    return decorated


@app.route('/dwell_zone_log_sync', methods=['POST'])
def dwell_zone_log_sync():
    try:
        data = request.get_json()
        # data = json.loads(data)
        key = list(data.keys())[0]
        
        added_keys = []
        
        store_id = db.authorize_device(key) # check device key authentication and fetch lane_id

        if store_id:
            data = data[key]

            for key, value in data.items():
                
                log_id = db.add_dwell_log(value['camera_id'],
                                          value['zone_id'],
                                          value['track_id'],
                                          value['start_times'],
                                          value['end_times'],
                                          value['duration'],
                                          value['person_type'],
                                          value['timestamp'],
                                          value['image'])

                if log_id > 0:
                    added_keys.append(key)
                    
                return jsonify({'type': 1, 'keys': added_keys})
        return jsonify({'type': 0})
    except Exception as e:
        logger.exception('dwell_zone_log_sync FAILED')
        return jsonify({'type': 0})
    

@app.route('/dwell_zone_unmanned_log_sync', methods=['POST'])
def dwell_zone_unmanned_log_sync():
    try:
        data = request.get_json()
        data = json.loads(data)
        key = list(data.keys())[0]
        
        added_keys = []
        
        store_id = db.authorize_device(key) # check device key authentication and fetch lane_id

        if store_id:
            data = data[key]

            for key, value in data.items():
                
                log_id = db.add_dwell_unmanned_log(value['camera_id'],
                                                    value['zone_id'],
                                                    value['start_time'],
                                                    value['end_time'],
                                                    value['person_type'],
                                                    value['alert_type'])

                if log_id > 0:
                    added_keys.append(key)
                    
                return jsonify({'type': 1, 'keys': added_keys})
        return jsonify({'type': 0})
    except Exception as e:
        logger.exception('dwell_zone_unmanned_log_sync FAILED')
        return jsonify({'type': 0})
    

@app.route('/manned_log_sync', methods=['POST'])
def manned_log_sync():
    try:
        data = request.get_json()
        data = json.loads(data)
        key = list(data.keys())[0]
        
        added_keys = []
        
        store_id = db.authorize_device(key) # check device key authentication and fetch lane_id

        if store_id:
            data = data[key]

            for key, value in data.items():
                
                log_id = db.add_unmanned_log(value['camera_id'],
                                             value['zone_id'],
                                             value['start_time'],
                                             value['end_time'])

                if log_id > 0:
                    added_keys.append(key)
                    
                return jsonify({'type': 1, 'keys': added_keys})
        return jsonify({'type': 0})
    except Exception as e:
        logger.exception('manned_log_sync FAILED')
        return jsonify({'type': 0})
    
@app.route('/getCashCounter',methods=['GET'])
def get_cashcounter():
    try:
        store_id = request.args.get('store_id')
        up_result = {"status":1}
        data = db.cash_counter_details(store_id)
        up_result["Data"] = data
        return jsonify(up_result)
        
    except Exception as e:
        logger.exception('get_cashcounter FAILED')
        up_result["status"] = 0
        return jsonify(up_result)
    
@app.route('/getCashCounterOverviewGraph',methods=['GET'])
def get_cashcounter_overviewgraph():
    try:
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        store_id = request.args.get('store_id')
        up_result = {"status":1}
        
        if from_date == '' or to_date == '':
            up_result["status"] = 0
            return jsonify(up_result)
        
        data = db.cash_counter_overview(from_date,to_date,store_id)

        up_result["Data"] = data
        return jsonify(up_result)
        
    except Exception as e:
        logger.exception("getcashcounteroverviewgraph FAILED")
        up_result["status"] = 0
        return jsonify(up_result)

@app.route('/getCashCounterOverviewTable',methods=['GET'])
def get_cashcounter_overviewtable():
    try:
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        store_id = request.args.get('store_id')
        up_result = {"status":1}
        
        if from_date == '' or to_date == '':
            up_result["status"] = 0
            return jsonify(up_result)
        
        data = db.cash_counter_overview_table(from_date,to_date,store_id)

        up_result["Data"] = data
        return jsonify(up_result)

    except Exception as e:
        logger.exception("getcashcounteroverviewtable FAILED")
        up_result["status"] = 0
        return jsonify(up_result)

@app.route('/getHourlyCashCounter',methods=['GET'])
def get_houlry_cashcounter():
    try:
        date = request.args.get('date')
        zone_id = request.args.get('zone_id')
        up_result = {"status":1}
        
        if date == '':
            up_result["status"] = 0
            return jsonify(up_result)
        
        data = db.cash_counter_hourly_count(zone_id,date)

        up_result["Data"] = data
        return jsonify(up_result)

    except Exception as e:
        logger.exception("getHourlyCashCounter FAILED")
        up_result["status"] = 0
        return jsonify(up_result)
    
@app.route('/getStore',methods=['GET'])
@token_required
def get_store(credentials):
    try:
    
        user_id = credentials['user_id']
        #!user_organization_id, user_store_permission = db.check_user_permission(user_id, 0)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        up_result = {"status":1}
        data = db.get_store_details(user_organization_id)

        up_result["Data"] = data
        return jsonify(up_result)
    
    except Exception as e:
        logger.exception(f"getStore FAILED {e}")
        up_result["status"] = 0
        return jsonify(up_result)
    
@app.route('/getUnmannedLogs',methods=['GET'])
def get_unmanned_logs():
    try:
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        zone_id =  request.args.get('zone_id')
        up_result = {"status":1}
        
        if from_date == '' or to_date == '':
            up_result["status"] = 0
            return jsonify(up_result)
        data,bagger_0,bagger_1,cashier_0,cashier_1 = db.unmanned_log_table(from_date,to_date,zone_id)
        data_0 = db.manned_log_table(from_date,to_date,zone_id)

        data.extend(data_0)

        up_result["bagger_unmanned"] = bagger_0
        up_result["bagger_unattended"] = bagger_1
        up_result["cashier_unmanned"] = cashier_0
        up_result["cashier_unattended"] = cashier_1
        
        up_result["Data"] = data
        return jsonify(up_result)
    
    except Exception as e:
        logger.exception(f"getunmannedlogs FAILED {e}")
        up_result["status"] = 0
        return jsonify(up_result)
    
@app.route('/getEntryExitCount_old',methods = ['GET'])
@token_required
def get_entry_exit_count_old():
    try:
        store_id = request.args.get('store_id')
        up_result = {"status":1}

        entry_count,occupied_count = db.get_entry_occupancy_count_old(store_id)

        up_result['Entry_count'] = entry_count
        up_result['Total_occupied'] = occupied_count
        return jsonify(up_result)

    except Exception as e:
        logger.exception(f"getEntryExitCount FAILED {e}")
        up_result["status"] = 0
        return jsonify(up_result)

@app.route('/getHourlyFootfall',methods = ['GET'])
@token_required
def get_hourly_footfall(credentials):
    try:
        date = request.args.get('date', None)
        store_id = int(request.args.get('store_id'))
        zone_id = int(request.args.get('zone_id', 0))
        up_result = {"type":1}

        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
            if not credentials['access_level_data']['Analytics']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        if not date:
            date = datetime.datetime.now().date().strftime('%Y-%m-%d')

        if date == '':
            up_result["type"] = 0
            return jsonify(up_result)
        
        data,first_entry_time,last_exit_time = db.footfall_hourly_count(date,store_id,zone_id)

        up_result["Data"] = data
        up_result["first_entry_time"] = first_entry_time
        up_result["last_exit_time"] = last_exit_time
        return jsonify(up_result)

    except Exception as e:
        logger.exception("getHourlyfootfall FAILED")
        up_result["type"] = 0
        return jsonify(up_result)
    
@app.route('/getDemographics',methods = ['GET'])
@token_required
def get_demographics(credentials):
    try:
        from_date = request.args.get('from_date', None)
        to_date = request.args.get('to_date', None)

        store_id = int(request.args.get('store_id'))
        zone_id = int(request.args.get('zone_id', 0))

        up_result = {"type":1}

        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
            if not credentials['access_level_data']['Analytics']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        if from_date:
            from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
        else:
            from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0)
        
        if to_date:
            to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
        else:
            to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)
       
        data_gender = db.get_demographics_gender_data(from_date,to_date,store_id,zone_id)
        data_age = db.get_demographics_age_data(from_date,to_date,store_id,zone_id)
        
        up_result["Data"] = {"gender":data_gender,"age":data_age}
        return jsonify(up_result)
    
    except Exception as e:
        logger.exception("getDemographics FAILED {e}")
        up_result["type"] = 0
        return jsonify(up_result)

@app.route('/footfall_zone_log_sync', methods=['POST'])
def footfall_zone_log_sync():
    try:
        data = request.get_json()
        # data = json.loads(data)
        key = list(data.keys())[0]
        
        added_keys = []
        
        store_id = db.authorize_device(key) # check device key authentication and fetch store_id

        if store_id:
            data = data[key]

            for key, value in data.items():
                
                log_id = db.add_footfall_log(value['camera_id'],
                                          value['zone_id'],
                                          value['track_id'],
                                          value['age'],
                                          value['gender'],
                                          value['direction'],
                                          value['person_distance'],
                                          value['person_type'],
                                          value['timestamp'],
                                          value['image_path'],
                                          value['image'],
                                          value['bbox'],
                                          value['user_id'],
                                          value['user_name'],
                                          value['is_allowed'])

                if log_id > 0:
                    added_keys.append(key)
                    
                return jsonify({'type': 1, 'keys': added_keys})
        return jsonify({'type': 0})
    except Exception as e:
        logger.exception('footfall_zone_log_sync FAILED')
        return jsonify({'type': 0})
    
@app.route('/sync_image', methods=['POST'])
def sync_image():
    try:
        data = request.get_json()
        data = json.loads(data)
        img = data['img']
        filename = data['name']
        # TODO Change to appropriate path
        path = filename
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(img))

        return jsonify({'status': 1})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'status': 0, 'error': f'{e}'})
    
@app.route('/')
def send_home():
    return send_from_directory('dashboard', 'index.html')

@app.route('/addUser', methods=['POST'])
@token_required
def create_users(credentials):
    data = request.get_json()
    '''
    {"username":"u3",
    "password":"admin@123",
    "name":"u2",
    "role_id":7,
    "designation":"",
    "session_time":10
    }
    '''
    username = data['username']
    password = data['password']
    name = data['name']
    role_id = int(data['role_id'])
    designation = data['designation']
    session_time = int(data['session_time'])#In minutes

    user_id = credentials['user_id']
    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    role_organization_id = db.get_organization_id_by_role_id(role_id)

    if user_organization_id!= None and role_organization_id!=user_organization_id:
        return jsonify({'type':0, 'msg':'User doesnot have Permission to this Role'})

    if user_organization_id!=None and not db.check_user_access_level(user_id, user_organization_id, 'User Management'):
        return jsonify({'type':0, 'msg':'User doesnot have Access'})

    output = db.create_users(username, password, name, role_id, designation, session_time)
    return jsonify({'data': output})

@app.route('/loginCheck', methods=['POST'])
def login_check():
    token = None
    '''
    {"password":"admin@123",
    "username":"admin"
    }
    '''
    password = request.get_json().get('password')
    username = request.get_json().get('username')
    data = db.get_user_details(username, password)
    if data['user_id'] != -1:
        token = jwt.encode({'user_id': data['user_id'],
                            'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=data['session_time'])},
                           app.config['SECRET_KEY'])
        response = jsonify({'type': 1, 'token': token.decode('UTF-8')})
        response.headers.add("Access-Control-Allow-Methods", "POST")
        response.headers.add("x-access-token", token.decode('UTF-8'))
        
    else:
        result = {'type': 0, 'msg': 'Login failed'}
        response = jsonify({'result': result})
    return response

@app.route('/getAccessLevels', methods=['GET'])
@token_required
def get_access_levels(credentials):
    store_id = int(request.args.get('store_id')) # store_id is necessary and it should not be 0
    #print('input', credentials['user_id'], store_id)
    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    #print('user_organization_id', user_organization_id, user_store_permission)

    if user_organization_id != None:
        #print('user_store_permission, user_store_permission')
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            #print('?', user_stores, store_id)
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    #elif user_organization_id == None and not user_store_permission:#If the store_id is not created or belongs to other organization
    #    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

    data = db.get_access_levels(credentials['user_id'], user_organization_id, store_id)
    return jsonify({'data':data})

@app.route('/addRole', methods=['POST'])
@token_required
def add_roles(credentials):
    data = request.get_json()

    ''' input data in this format - 
        {
            "role_name": "role1",
            "organization_id": 1,
            "access_data": {
                store_id: {
                    "permission": [
                        0,
                        1,
                        2,
                        3
                    ],
                    "access_levels_ids": [
                        1,
                        3,
                        4
                    ]
                },
                "2": {
                    "permission": [
                        0,
                        1,
                        2,
                        3
                    ],
                    "access_levels_ids": [
                        1,
                        3,
                        5
                    ]
                }
            }
        }
    '''

    user_id = credentials['user_id']

    role_name = data['role_name']
    organization_id = data['organization_id']
    access_data = data['access_data']
    store_ids = list(access_data.keys())
    store_ids = [int(x) for x in store_ids]
    #print('organization_id?', organization_id, store_ids)

    if len(store_ids) != len(set(store_ids)):
        return jsonify({'type':0, 'msg':'Store Data is not Correct'})

    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    #print('!!', user_organization_id, user_store_permission)
    flag, new_store_ids = db.check_stores_and_org(organization_id, store_ids)
    #print('new', flag, new_store_ids)

    if user_organization_id!= None and user_organization_id != organization_id:
        return jsonify({'type':0, 'msg':'User doesnot have Permission to this Organization'})

    if user_organization_id!= None:
        user_stores = list(user_store_permission.keys())
        #To check if the store_id is belongs to the given organization_id
        for store_id in store_ids:
            if not flag and store_id not in new_store_ids and store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(user_id, user_organization_id, 'User Management'):
        if not credentials['access_level_data']['User Management']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if user_organization_id == None and not user_store_permission:#If the store_id is not created or belongs to other organization
        return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

    if not flag:
        return jsonify({'type':0, 'msg':'Store is not belongs to the given Organization'})

    output = db.add_roles(user_id, role_name, organization_id, access_data)
    return jsonify({'data': output})

@app.route('/updateRole', methods=['POST'])
@token_required
def update_roles(credentials):
    data = request.get_json()

    user_id = credentials['user_id']

    role_id = data['role_id']
    role_name = data['role_name']
    organization_id = data['organization_id']
    access_data = data['access_data']
    store_ids = list(access_data.keys())
    store_ids = [int(x) for x in store_ids]

    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    #print(user_organization_id, user_store_permission)
    if user_organization_id!= None and user_organization_id != organization_id:
        return jsonify({'type':0, 'msg':'User doesnot have Permission to this Organization'})

    role_organization_id = db.get_organization_id_by_role_id(role_id)
    if role_organization_id != organization_id:
        return jsonify({'type':0, 'msg':'Role is not associated with the given Organization'})

    flag, new_store_ids = db.check_stores_and_org(organization_id, store_ids)

    if user_organization_id!= None:
        user_stores = list(user_store_permission.keys())
        for store_id in store_ids:
            if store_id not in new_store_ids and store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        #!if not db.check_user_access_level(user_id, user_organization_id, 'User Management'):
        if not credentials['access_level_data']['User Management']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    elif user_organization_id == None and not user_store_permission:#If the store_id is not created or belongs to other organization
        return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

    if not flag:
        return jsonify({'type':0, 'msg':'Store is not belongs to the given Organization'})

    output = db.update_roles(user_id, role_id, role_name, organization_id, access_data)
    return jsonify({'data': output})

@app.route('/deleteRole', methods=['POST'])
@token_required
def delete_roles(credentials):
    data = request.get_json()

    role_id = int(data['role_id'])
    organization_id = data['organization_id']
    access_data = data['access_data']
    store_ids = list(access_data.keys())
    store_ids = [int(x) for x in store_ids]

    user_id = credentials['user_id']

    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id!= None and user_organization_id != organization_id:
        return jsonify({'type':0, 'msg':'User doesnot have Permission to this Organization'})

    role_organization_id = db.get_organization_id_by_role_id(role_id)
    if role_organization_id != organization_id:
        return jsonify({'type':0, 'msg':'Role is not associated with the given Organization'})

    #!if user_organization_id!= None and not db.check_user_access_level(user_id, user_organization_id, 'User Management'):
    if user_organization_id!= None and not credentials['access_level_data']['User Management']:
        return jsonify({'type':0, 'msg':'User doesnot have Access'})

    '''
    if user_organization_id!= None:
        user_stores = list(user_store_permission.keys())
        print('user_stores', user_stores)
        for store_id in store_ids:
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    elif user_organization_id == None and not user_store_permission:#If the store_id is not created or belongs to other organization
        return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
    '''

    
    output = db.delete_roles(role_id)
    return jsonify({'data': output})

@app.route('/getRoleslist', methods=['GET'])
@token_required
def get_roles_list(credentials):
    #to get the list of roles and permission in the user's organization
    user_id = credentials['user_id']
    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    user_stores = list(user_store_permission.keys())
    #print(user_organization_id, user_stores)

    #!if user_organization_id!= None and not db.check_user_access_level(user_id, user_organization_id, 'User Management'):
    if user_organization_id!= None and not credentials['access_level_data']['User Management']:
        return jsonify({'type':0, 'msg':'User doesnot have Access'})

    output = db.get_roles_list(user_id, user_organization_id, user_stores)
    return jsonify({'data': output})

@app.route('/add_camera', methods=['POST'])
@token_required
def add_camera(credentials):
    try:
        data = request.get_json()

        store_id = data['store_id']
        camera_name = data['camera_name']
        camera_ip_address = data['camera_ip_address']
        location = data['location']
        username = data['username']
        password = data['password']
        rtsp_link = data['rtsp_link']

        if not store_id or not camera_name or not camera_ip_address or not username or not password or not rtsp_link:
            return jsonify({'type':0, 'msg':'Need all inputs'})
        
        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        
        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
                elif not user_store_permission[store_id]['write']:
                    return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})
    
            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
            if not credentials['access_level_data']['System Configuration']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        camera_id = db.add_camera(store_id, camera_name, camera_ip_address, username, password, rtsp_link, location)
        if camera_id:
            return jsonify({'type': 1, 'msg':'Camera Added'})
        else:
            return jsonify({'type': 0, 'msg':'Camera not Added'})

    except Exception as e:
        logger.exception('add_camera api error - {e}')
        return jsonify({'type': 0, 'msg':'Camera not Added'})

@app.route('/update_camera', methods=['POST'])
@token_required
def update_camera(credentials):
    try:
        data = request.get_json()
        camera_id = data['camera_id']
        store_id = data['store_id']
        camera_name = data['camera_name']
        camera_ip_address = data['camera_ip_address']
        username = data['username']
        password = data['password']
        rtsp_link = data['rtsp_link']
        location = data['location']
        
        if not store_id or not camera_id or not camera_name or not camera_ip_address or not username or not password or not rtsp_link or not location:
            return jsonify({'type':0, 'msg':'Need all inputs'})
        
        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        
        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
                elif not user_store_permission[store_id]['write']:
                    return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})
    
            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
            if not credentials['access_level_data']['System Configuration']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        if not db.check_camera_with_store(store_id, camera_id):
            return jsonify({'type':0, 'msg':'Camera is not belongs to the given Stroe'})

        flag = db.update_camera(camera_id, camera_name, camera_ip_address, username, password, rtsp_link, location)
        if flag:
            return jsonify({'type': 1, 'msg':'Camera Updated'})
        else:
            return jsonify({'type': 0, 'msg':'Camera not Updated'})

    except Exception as e:
        logger.exception('update_camera api error - {e}')
        return jsonify({'type': 0, 'msg':'Camera not Updated'})

@app.route('/delete_camera', methods=['DELETE'])
@token_required
def delete_camera(credentials):
    try:
        store_id = int(request.args.get('store_id', 0))
        camera_id = int(request.args.get('camera_id', 0))

        if not store_id or not camera_id:
            return jsonify({'type':0, 'msg':'Need all inputs'})
        
        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        
        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
                elif not user_store_permission[store_id]['delete']:
                    return jsonify({'type':0, 'msg':'User doesnot have delete Permission to the Store'})

            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})
    
            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
            if not credentials['access_level_data']['System Configuration']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        if not db.check_camera_with_store(store_id, camera_id):
            return jsonify({'type':0, 'msg':'Camera is not belongs to the given Stroe'})

        flag = db.delete_camera(camera_id)
        if flag:
            return jsonify({'type': 1, 'msg':'Camera Deleted'})
        else:
            return jsonify({'type': 0, 'msg':'Camera not Deleted'})

    except Exception as e:
        logger.exception('delete_camera api error - {e}')
        return jsonify({'type': 0, 'msg':'Camera not Deleted'})

@app.route('/get_cameras', methods=['GET'])
@token_required
def get_cameras(credentials):
    try:
        store_id = int(request.args.get('store_id', 0))
        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        
        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
            if not credentials['access_level_data']['System Configuration']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        data = db.get_cameras(store_id)
        return jsonify({'data':data})
    except Exception as e:
        logger.exception('get_cameras api error - {e}')
        return jsonify({'data': []})

@app.route('/get_live_snapshot', methods=['GET'])
@token_required
def get_live_snapshot(credentials):
    try:
        store_id = int(request.args.get('store_id'))
        camera_id = int(request.args.get('camera_id'))
        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
            if not credentials['access_level_data']['System Configuration']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        if not db.check_camera_with_store(store_id, camera_id):
            return jsonify({'type':0, 'msg':'Camera is not belongs to the given Stroe'})

        camera_data = db.get_camera_by_id(store_id, camera_id)
        logger.info(f'camera_data - {camera_data}')
        
        cap = cv2.VideoCapture(camera_data['rtsp_link'])
        if not cap.isOpened():
            response = jsonify({'type':0, 'image_path':None, 'msg':'Camera is not accessible'})
        flag, frame = cap.read()
        if not flag:
            response = jsonify({'type':0, 'image_path':None, 'msg':'Camera frames are not readable'})
        else:
            write_flag = cv2.imwrite(
                os.path.join('data/live_snapshot/', str(camera_id)+'.jpg'), 
                frame,
                [int(cv2.IMWRITE_JPEG_QUALITY), 20]
            )
            #print(write_flag, 'write_flag')
            if write_flag:
                #response = jsonify({'type':1, 'image_path':os.path.join('data/live_snapshot/', str(camera_id)+'.jpg')})
                #return send_from_directory('data/live_snapshot/', str(camera_id)+'.jpg')
                image_path = image_util.get_live_snapshot(str(camera_id)+'.jpg')
                return jsonify({'type':1, 'image_path':image_path, })
            else:
                return jsonify({'type':0, 'image_path':None, 'msg':'Frames saving error'})

    except Exception as e:
        logger.exception(f'error in get_live_snapshot - {e}')
        return jsonify({'type':0, 'image_path':None, 'msg':'Error'})

@app.route('/get_zone_category', methods=['GET'])
@token_required
def get_zone_category(credentials):
    data = db.get_zone_category()
    return jsonify({'data': data})

@app.route('/get_zone_details', methods=['GET'])
@token_required
def get_zone_details(credentials):
    camera_id = int(request.args.get('camera_id'))
    store_id = int(request.args.get('store_id'))
    data = db.get_zone_details(store_id, camera_id)
    return jsonify({'data': data})

@app.route('/create_zone', methods=['POST'])
@token_required
def create_zone(credentials):
    try:
        data = request.get_json()

        zone_name = data['zone_name']
        zone_category_id = data['zone_category_id']
        x1, y1, x2, y2 = int(data['x1']), int(data['y1']), int(data['x2']), int(data['y2'])
        camera_id = data['camera_id']
        store_id = data['store_id']

        user_id = credentials['user_id']

        #print('user_id, store_id', user_id, store_id)
        #!user_organization_id, user_store_permission = db.check_user_permission(user_id, store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        #print('user_organization_id, user_store_permission', user_organization_id, user_store_permission)

        if not user_store_permission[store_id]['write']:
            return jsonify({'type':0, 'msg':'User doesnot have Write Permission'})

        zone_id = db.create_zone(zone_name, zone_category_id, x1, y1, x2, y2, camera_id, store_id)
        if zone_id:
            return jsonify({'type':1, 'zone_id': zone_id, 'msg': 'Zone Created Successfully'})
        else:
            return jsonify({'type':0, 'zone_id': zone_id, 'msg': 'Zone is not Created'})

    except Exception as e:
        return jsonify({'type':0, 'msg': 'Zone is not Created'})

@app.route('/update_zone_details', methods=['POST'])
@token_required
def update_zone_details(credentials):
    data = request.get_json()

    zone_id = int(data['zone_id'])
    zone_name = data['zone_name']
    store_id = data['store_id']
    x1, y1, x2, y2 = int(data['x1']), int(data['y1']), int(data['x2']), int(data['y2'])

    user_id = credentials['user_id']

    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    if not user_store_permission[store_id]['write']:
        return jsonify({'type':0, 'msg':'User doesnot have Write Permission'})

    flag = db.update_zone_details(zone_id, zone_name, x1, y1, x2, y2)

    if flag:
        return jsonify({'type': 1, 'msg': 'Updated Successfully'})
    else:
        return jsonify({'type': 0, 'msg': 'Not Updated'})

@app.route('/delete_zone', methods=['DELETE'])
@token_required
def delete_zone(credentials):
    zone_id = int(request.args.get('zone_id'))
    store_id = int(request.args.get('store_id'))

    user_id = credentials['user_id']

    #!user_organization_id, user_store_permission = db.check_user_permission(user_id, store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    if not user_store_permission[store_id]['delete']:
        return jsonify({'type':0, 'msg':'User doesnot have Delete Permission'})

    flag, msg = db.delete_zone(store_id, zone_id)
    if flag:
        return jsonify({'type':1, 'msg':msg})
    else:
        return jsonify({'type':0, 'msg':msg})

@app.route('/getOrganization', methods=['GET'])
@token_required
def get_organization_by_id(credentials):
    data = db.get_organization_by_id(credentials['user_id'])
    return jsonify({'data': data})

@app.route('/getUsers', methods=['GET'])
@token_required
def get_users(credentials):
    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
    #print('get_users, user_organization_id', user_organization_id)
    #!if user_organization_id!= None and not db.check_user_access_level(credentials['user_id'], user_organization_id, 'User Management'):
    if user_organization_id!= None and not credentials['access_level_data']['User Management']:
        return jsonify({'type':0, 'msg':'User doesnot have Access'})
    data = db.get_users(credentials['user_id'], user_organization_id)
    return jsonify({'data': data})

@app.route('/get_walkpath', methods=['GET'])
def get_walkpath():
    """
    API endpoint to get points for a given time range.
    """
    # Parse query parameters
    start_time_str = request.args.get('start_time')
    end_time_str = request.args.get('end_time')
    up_result = {'status':1}

    if not start_time_str or not end_time_str:
        return jsonify({"error": "start_time and end_time are required"})
    try:
        flag, result = db.get_walkpath(start_time_str,end_time_str)
        if flag:
            up_result['data'] = result
            up_result['message'] = 'successful'
            return jsonify(up_result)
        
        else:
            up_result['status'] = 0
            up_result['message'] = 'Database operation error'
            return jsonify(up_result)
    
    except Exception as e:
        up_result['status'] = 0
        up_result['message'] = 'unsuccessful'
        logger.exception(f'GET walkpath FAILED, {e}')
        return jsonify(up_result)
    
@app.route('/get_floormap', methods=['GET'])
def get_floormap():
    return jsonify('floormap.png')

@app.route('/get_heatmap', methods= ['GET'])
def get_heatmap():
    start_time_str = request.args.get('start_time')
    end_time_str = request.args.get('end_time')
    up_result = {'status':1}

    if not start_time_str or not end_time_str:
        return jsonify({"error": "start_time and end_time are required"})
    try:
        if False:
            flag, result = db.fetch_and_normalize_grid_points(start_time_str,end_time_str)
            if flag:
                up_result['data'] = result
                up_result['message'] = 'successful'
                return jsonify(up_result)
        
            else:
                up_result['status'] = 0
                up_result['message'] = 'Database operation error'
                return jsonify(up_result)
        return jsonify(heatmap_data)

    except Exception as e:
        up_result['status'] = 0
        up_result['message'] = 'unsuccessful'
        logger.exception(f'GET heatmap FAILED, {e}')
        return jsonify(up_result)

@app.route('/footfall_weekly_analysis', methods=['GET'])
@token_required
def footfall_weekly_analysis(credentials):

    store_id = int(request.args.get('store_id'))
    date = request.args.get('date', None)
    zone_id = int(request.args.get('zone_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None: 
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if date:
        date = datetime.datetime.strptime(date, '%Y-%m-%d')
    else:
        date = datetime.datetime.now().date()

    data = db.footfall_weekly_analysis(store_id, date, zone_id)

    return jsonify(data)

@app.route('/footfall_monthly_analysis', methods=['GET'])
@token_required
def footfall_monthly_analysis(credentials):

    store_id = int(request.args.get('store_id'))
    date = request.args.get('date', None)
    zone_id = int(request.args.get('zone_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if date:
        date = datetime.datetime.strptime(date, '%Y-%m-%d')
    else:
        date = datetime.datetime.now().date()

    data = db.footfall_monthly_analysis(store_id, date, zone_id)
    return jsonify(data)

@app.route('/footfall_zone_wise_analysis', methods=['GET'])
@token_required
def footfall_zone_wise_analysis(credentials):
    #this api gives zone wise count only on entry 
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.footfall_zone_wise_analysis(store_id, from_date, to_date)
    return jsonify({'type':1, 'data':data})

@app.route('/footfall_zone_wise_analysis1', methods=['GET'])
@token_required
def footfall_zone_wise_analysis1(credentials):
    #this api gives zone wise count on entry and exit
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_id = int(request.args.get('zone_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.footfall_zone_wise_analysis1(store_id, from_date, to_date, zone_id)
    return jsonify(data)

@app.route('/dwell_zone_cards', methods=['GET'])
@token_required
def dwell_zone_cards(credentials):
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_id = int(request.args.get('zone_id', 0))
    dwell_zone_category_id = int(request.args.get('dwell_zone_category_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    flag, zone_details = db.dwell_zone_details(store_id, dwell_zone_category_id)
    average_dwell_time_data, total_dwell_time, total_visitors, peak_hour_data, average_dwell_time_data_zone, growth_percentage = db.dwell_zone_cards(store_id, from_date, to_date, zone_details, zone_id)
    return jsonify({'average_dwell_time_data':average_dwell_time_data, 'total_dwell_time':total_dwell_time,
        'total_visitors':total_visitors, 'peak_hour_data':peak_hour_data,
        'average_dwell_time_data_zone':average_dwell_time_data_zone,
        'growth_percentage':growth_percentage,
        'type':1,
        })

@app.route('/dwellzone_table', methods=['GET'])
def get_table_stats():
    try:
        from_date = request.args.get('from_date',"2000-01-01")
        to_date = request.args.get('to_date',"2100-12-31")
        store_id = request.args.get('store_id',1,int)
        up_result = {"status":1, "message":"Successful"}

        flag_0, data_0 = db.get_total_customers_for_time_range(store_id, from_date, to_date)
        flag_1, data_1 = db.get_customer_flow_rate(store_id, from_date, to_date)
        flag_2, data_2 = db.get_total_customers_per_zone(store_id, from_date, to_date)

        if (flag_0 and flag_1 and flag_2):
            up_result["hourly_flow_rate"] = data_1
            up_result["counts_per_zone"] = data_2
            up_result["total_count"] = data_0

        else:
            up_result['status'] = 0
            up_result['message'] = 'error in database operation'

        return jsonify(up_result)

    except Exception as e:
        logger.exception("FAILED TO GET TOTAL COUNT")
        up_result["status"] = 0
        up_result['message'] = "Unsuccessful"
        return jsonify(up_result)

@app.route('/dwell_zone_tables', methods=['GET'])
@token_required
def dwell_zone_tables(credentials):
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_id = int(request.args.get('zone_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    flag, zone_details = db.dwell_zone_details(store_id)
    data = db.dwell_zone_tables(store_id, from_date, to_date, zone_details, zone_id)
    return jsonify({'type':1, 'data':data})

@app.route('/average_dwellzone_chart', methods=['GET'])
@token_required
def average_dwellzone_chart(credentials):
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_id = int(request.args.get('zone_id', 0))
    dwell_zone_category_id = int(request.args.get('dwell_zone_category_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    flag, zone_details = db.dwell_zone_details(store_id, dwell_zone_category_id)
    data = db.average_dwellzone_chart(store_id, from_date, to_date, zone_details, zone_id)
    return jsonify(data)

@app.route('/dwellzone_customer_hr_count_graph', methods=['GET'])
@token_required
def dwellzone_customer_hr_count_graph(credentials):
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_id = int(request.args.get('zone_id', 0))
    dwell_zone_category_id = int(request.args.get('dwell_zone_category_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    flag, zone_details = db.dwell_zone_details(store_id, dwell_zone_category_id)
    data = db.dwellzone_customer_hr_count_graph(store_id, from_date, to_date, zone_details, zone_id)
    return jsonify({'type':1, 'data':data})

@app.route('/getEntryExitCount',methods = ['GET'])
@token_required
def get_entry_exit_count(credentials):
    store_id = int(request.args.get('store_id'))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_id = int(request.args.get('zone_id', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    #from_date and to_date has to be the same date
    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)
    
    data = db.get_entry_occupancy_count(store_id, from_date, to_date, zone_id)
    return jsonify(data)

@app.route('/add_widget', methods=['POST'])
@token_required
def add_widget(credentials):
    try:
        user_id = credentials['user_id']
        data = request.get_json()
        up_result = {"status":1, "message":"successful"}

        if not data:
            up_result['message'] = "select widgets"
            up_result['status'] = 0
        
        flag, id = db.add_user_widget(user_id,data)

        if flag:
            up_result['user_id'] = id

        else:
            up_result['status'] = 0
            up_result['message'] = 'error in database operation'

        return jsonify(up_result)
    
    except Exception as e:
        logger.exception(f'FAILED TO ADD WIDGET, {e}')
        up_result['status'] = 0
        up_result['message'] = 'Unsuccessful'
        return jsonify(up_result)

@app.route('/user_widget',methods = ['GET'])
@token_required
def get_widget(credentials):
    try:
        user_id = credentials['user_id']
        up_result = {"status":1, "message":"successful"}

        flag, data = db.get_user_widget(user_id)

        if flag:
            up_result['data'] = data

        else:
            up_result['status'] = 0
            up_result['message'] = 'error in database operation'

        return jsonify(up_result)
    
    except Exception as e:
        logger.exception(f'FAILED TO GET WIDGET, {e}')
        up_result['status'] = 0
        up_result['message'] = 'Unsuccessful'
        return jsonify(up_result)
    
@app.route('/remove_widget',methods=['POST'])
@token_required
def remove_widget(credentials):
    try:
        user_id=credentials['user_id']
        widget_id = request.get_json().get('id')
        up_result={'status':1,'message':'Successful'}

        flag = db.remove_widget(user_id,widget_id)

        if flag:
            return jsonify(up_result)
        
        else:
            up_result['message'] = 'Database operaion error'
            up_result['status'] = 0

            return jsonify(up_result)
        
    except Exception as e:
        logger.exception(f"FAILED TO REMOVE WIDGET:{e}")
        up_result['message'] = 'Unsuccessful'
        up_result['status'] = 0
        return jsonify(up_result)

@app.route('/add_campaign', methods=['POST'])
@token_required
def add_campaign(credentials):
    data = request.get_json()
    campaign_name = data['campaign_name']
    campaign_type = data['campaign_type']
    campaign_budget = data['campaign_budget']
    start_date = data['start_date']
    end_date = data['end_date']
    campaign_description = data['campaign_description']
    store_ids = data['store_ids'] # list of store ids

    if start_date:
        start_date = datetime.datetime.strptime(start_date+'_00:00:00', '%Y-%m-%d_%H:%M:%S')
    if end_date:
        end_date = datetime.datetime.strptime(end_date+'_23:59:59', '%Y-%m-%d_%H:%M:%S')

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_ids[0])
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            for store_id in store_ids:
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
                elif not user_store_permission[store_id]['write']:
                    return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Campaign Management'):
        if not credentials['access_level_data']['Campaign Management']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    campaign_id = db.add_campaign(credentials['user_id'], store_ids, campaign_name, campaign_type, campaign_budget, start_date, end_date, campaign_description)
    
    if campaign_id:
        return jsonify({"type":1, "msg":"Campaign Successfully Created"})
    else:
        return jsonify({"type":0, "msg":"Campaign not created"})

@app.route('/get_campaign', methods=['GET'])
@token_required
def get_campaign(credentials):
    store_id = int(request.args.get('store_id'))
    status = int(request.args.get('status', 0))#1=ongoing, 2=upcomming, 3=completed, 0=all

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Campaign Management'):
        if not credentials['access_level_data']['Campaign Management']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    data = db.get_campaign(store_id, status)
    return jsonify({'type':1, 'data':data})

@app.route('/edit_campaign', methods=['POST'])
@token_required
def edit_campaign(credentials):
    data = request.get_json()
    campaign_id = data['campaign_id']
    campaign_name = data['campaign_name']
    campaign_type = data['campaign_type']
    campaign_budget = data['campaign_budget']
    start_date = data['start_date']
    end_date = data['end_date']
    campaign_description = data['campaign_description']
    store_ids = data['store_ids'] # list of store ids

    if start_date:
        start_date = datetime.datetime.strptime(start_date, '%Y-%m-%d')
    if end_date:
        end_date = datetime.datetime.strptime(end_date, '%Y-%m-%d')

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_ids[0])
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            for store_id in store_ids:
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
                elif not user_store_permission[store_id]['write']:
                    return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Campaign Management'):
        if not credentials['access_level_data']['Campaign Management']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

        campaign_data = db.get_campaign_by_id(campaign_id)
        if campaign_data and user_store_permission:
            user_stores = list(user_store_permission.keys())
            for store_id in campaign_data['store_ids']:
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to all the Stores'})
                elif not user_store_permission[store_id]['write']:
                    return jsonify({'type':0, 'msg':'User doesnot have write Permission to update campaign from all the Stores'})

    flag = db.edit_campaign(credentials['user_id'], campaign_id, store_ids, campaign_name, campaign_type, campaign_budget, start_date, end_date, campaign_description)
    if flag:
        return jsonify({"type":1, "msg":"Campaign Successfully Updated"})
    else:
        return jsonify({"type":0, "msg":"Campaign not updated"})

@app.route('/delete_campaign', methods=['DELETE'])
@token_required
def delete_campaign(credentials):
    campaign_id = int(request.args.get('campaign_id'))
    input_store_id = int(request.args.get('store_id'))
    delete_all = int(request.args.get('delete_all')) # 0 - to delete campaign for given store only
                                                   # 1 - to delete campaign for all the stores where campaign is created

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], input_store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if input_store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[input_store_id]['delete']:
                return jsonify({'type':0, 'msg':'User doesnot have delete Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Campaign Management'):
        if not credentials['access_level_data']['Campaign Management']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

        campaign_data = db.get_campaign_by_id(campaign_id)

        if delete_all:
            if campaign_data and user_store_permission:
                user_stores = list(user_store_permission.keys())
                for store_id in campaign_data['store_ids']:
                    if store_id not in user_stores:
                        return jsonify({'type':0, 'msg':'User doesnot have Permission to all the Stores'})
                    elif not user_store_permission[store_id]['delete']:
                        return jsonify({'type':0, 'msg':'User doesnot have delete Permission to delete campaign from all the Stores'})

        else:
            if input_store_id not in campaign_data['store_ids']:
                return jsonify({'type':0, 'msg':'The Campaign is not belongs to this store'})

    else:
        campaign_data = db.get_campaign_by_id(campaign_id)
        if input_store_id not in campaign_data['store_ids']:
            return jsonify({'type':0, 'msg':'The Campaign is not belongs to this store'})

    flag = db.delete_campaign(credentials['user_id'], campaign_id, input_store_id, delete_all)
    if flag and delete_all:
        return jsonify({"type":1, "msg":"Campaign Successfully Deleted from all stores"})
    elif flag and not delete_all:
        return jsonify({"type":1, "msg":"Campaign Successfully Deleted for the given store"})
    else:
        return jsonify({"type":0, "msg":"Campaign not deleted"})

@app.route('/get_report', methods=['GET'])
@token_required
def get_report(credentials):
    store_ids = str(request.args.get('store_ids', ''))
    if store_ids:
        store_ids = store_ids.split(',')
        store_ids = [int(i) for i in store_ids]
    else:
        store_ids = []

    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    zone_category_id = request.args.get('zone_category_id', None)

    if not zone_category_id:
        return jsonify({'type':0, 'msg':'Seletet Zone Category'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], 0)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            for store_id in store_ids:
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Report'):
        if not credentials['access_level_data']['Report']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})


    if store_ids:
        file_path = db.get_report(zone_category_id, from_date, to_date, store_ids)
    elif list(user_store_permission.keys()):
        file_path = db.get_report(zone_category_id, from_date, to_date, list(user_store_permission.keys()))

    return jsonify({'type':1, 'file_path':file_path})

@app.route('/download_report', methods=['GET'])
def download_report():
    file_path = str(request.args.get('file_path'))
    return send_from_directory(os.path.join('data', 'reports'), file_path)

@app.route('/raw_logs_footfall_zone', methods=['GET'])
@token_required
def raw_logs_footfall_zone(credentials):
    store_id = int(request.args.get('store_id', 0))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    page_no = int(request.args.get('page_no', 0))
    page_limit = int(request.args.get('page_limit', 10))

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})


    count, data = db.raw_logs_footfall_zone(page_no-1, page_limit, store_id, from_date, to_date)
    return jsonify({'type':1, 'data':data, 'count':count})

@app.route('/raw_logs_dwell_zone', methods=['GET'])
@token_required
def raw_logs_dwell_zone(credentials):
    store_id = int(request.args.get('store_id', 0))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    page_no = int(request.args.get('page_no', 0))
    page_limit = int(request.args.get('page_limit', 10))
    dwell_zone_category_id = int(request.args.get('dwell_zone_category_id', 0))

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})


    count, data = db.raw_logs_dwell_zone(page_no-1, page_limit, store_id, from_date, to_date, dwell_zone_category_id)
    return jsonify({'type':1, 'data':data, 'count':count})

@app.route('/img/<path:path>')
def send_img(path):
    return send_from_directory('./', path)

@app.route('/add_feature', methods=['POST'])
@token_required
def add_feature(credentials):
    data = request.get_json()
    feature_name = data['feautre_name']
    feature_category_id = data['feature_category_id']
    description = data['description']
    use_case_ids = data['use_case_ids']
    store_id = data['store_id']
    
    use_case_ids = ",".join(map(str, use_case_ids))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[store_id]['write']:
                return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    feature_id = db.add_feature(credentials['user_id'], store_id, feature_name, feature_category_id, description, use_case_ids)
    if feature_id:
        return jsonify({'type':1, 'msg':'Feature is Added'})
    else:
        return jsonify({'type':1, 'msg':'Feature is not Added'})

@app.route('/update_feature', methods=['POST'])
@token_required
def update_feature(credentials):
    data = request.get_json()
    feature_id = data['feature_id']
    feature_name = data['feautre_name']
    feature_category_id = data['feature_category_id']
    description = data['description']
    use_case_ids = data['use_case_ids']
    store_id = data['store_id']

    use_case_ids = ",".join(map(str, use_case_ids))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[store_id]['write']:
                return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    flag, msg = db.update_feature(credentials['user_id'], store_id, feature_id, feature_name, feature_category_id, description, use_case_ids)
    if flag:
        return jsonify({'type':1, 'msg':'Feature is Updated'})
    else:
        return jsonify({'type':1, 'msg':msg})

@app.route('/delete_feature', methods=['DELETE'])
@token_required
def delete_feature(credentials):
    store_id = int(request.args.get('store_id'))
    feature_id = int(request.args.get('feature_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[store_id]['delete']:
                return jsonify({'type':0, 'msg':'User doesnot have delete Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    if db.check_feature_mapped_with_zone(feature_id, store_id):
        return jsonify({'type':0, 'msg':'Feature cant be deleted'})

    flag, msg = db.delete_feature(credentials['user_id'], store_id, feature_id)
    if flag:
        return jsonify({'type':1, 'msg':'Feature is Deleted'})
    else:
        return jsonify({'type':1, 'msg':msg})

@app.route('/get_feature', methods=['GET'])
@token_required
def get_feature(credentials):
    store_id = request.args.get('store_id')

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    data = db.get_feature(credentials['user_id'], store_id)
    return jsonify({'type':1, 'data':data})

@app.route('/add_zone', methods=['POST'])
@token_required
def add_zone(credentials):
    data = request.get_json()
    name = data['name']
    zone_category_id = data['zone_category_id']
    features_ids = data['features_ids']
    camera_id = data['camera_id']
    store_id = data['store_id']

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[store_id]['write']:
                return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    zone_id = db.add_zone(credentials['user_id'], name, zone_category_id, features_ids, camera_id, store_id)
    if zone_id:
        return jsonify({'type':1, 'msg':'Zone is Added'})
    else:
        return jsonify({'type':1, 'msg':'Zone not Added'})
    
@app.route('/update_zone', methods=['POST'])
@token_required
def update_zone(credentials):
    data = request.get_json()
    zone_id = data['zone_id']
    name = data['name']
    zone_category_id = data['zone_category_id']
    features_ids = data['features_ids']
    camera_id = data['camera_id']
    store_id = data['store_id']

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[store_id]['write']:
                return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    flag = db.update_zone(credentials['user_id'], zone_id, name, zone_category_id, features_ids, camera_id, store_id)
    if flag:
        return jsonify({'type':1, 'msg':'Zone is Updated'})
    else:
        return jsonify({'type':1, 'msg':'Zone not Updated'})

@app.route('/get_zones', methods=['GET'])
@token_required
def get_zones(credentials):
    camera_id = request.args.get('camera_id')
    store_id = int(request.args.get('store_id'))
    if camera_id:
        camera_id = int(camera_id)
    else:
        camera_id = 0
    data = db.get_zones(store_id, camera_id)
    return jsonify({'data': data})

@app.route('/get_footfall_zones', methods=['GET'])
@token_required
def get_footfall_zones(credentials):
    camera_id = request.args.get('camera_id')
    store_id = int(request.args.get('store_id'))

    if camera_id:
        camera_id = int(camera_id)
    else:
        camera_id = 0

    zone_category = db.get_zone_category()
    zone_category_id = None
    for zone in zone_category:
        if zone['zone_name'] == 'footfall_zone':
            zone_category_id = zone['zone_category_id']
    data = db.get_zones(store_id, camera_id, zone_category_id)
    return jsonify({'data': data})

@app.route('/get_dwell_zones', methods=['GET'])
@token_required
def get_dwell_zones(credentials):
    camera_id = request.args.get('camera_id')
    store_id = int(request.args.get('store_id'))

    if camera_id:
        camera_id = int(camera_id)
    else:
        camera_id = 0

    zone_category = db.get_zone_category()
    zone_category_id = None
    for zone in zone_category:
        if zone['zone_name'] == 'dwell_zone':
            zone_category_id = zone['zone_category_id']

    data = db.get_zones(store_id, camera_id, zone_category_id)
    return jsonify({'data': data})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=10000)

@app.route('/alerts')
def alerts():
    data = db.alerts()
    return jsonify({'data': data, 'type':1})

@app.route('/get_usecase', methods=['GET'])
@token_required
def get_usecase(credentials):
    data = db.get_usecase()
    if data:
        return jsonify({'type':1, 'data': data})
    else:
        return jsonify({'type':0, 'data': data})

@app.route('/get_usecase_1', methods=['GET'])
@token_required
def get_usecase_1(credentials):
    data = db.get_usecase_1()
    if data:
        return jsonify({'type':1, 'data': data})
    else:
        return jsonify({'type':0, 'data': data})

@app.route('/get_feature_category', methods=['GET'])
@token_required
def get_feature_category(credentials):
    data = db.get_feature_category()
    if data:
        return jsonify({'type':1, 'data': data})
    else:
        return jsonify({'type':0, 'data': data})

@sock.route('/alerts_ws')
def alerts_ws(ws):
    print('alert_ws', ws)
    store_id = int(request.args.get('store_id'))
    print('store_id', store_id)
    last_checked_log_id = 0
    while True:
        time.sleep(2)
        try:
            #data1 = ws.receive()
            #print('data1', data1, type(data1))# receiving in str format
            data, last_checked_log_id = db.alerts(last_checked_log_id, store_id)
            print('data', data, last_checked_log_id)
            if data:
                ws.send(data)
            else:
                ws.send(data)
        except Exception as e:
            print('error ws', e)
            ws.close()

@sock.route('/alerts_ws1')
@token_required
def alerts_ws1(credentials, ws):
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Notifications'):
        if not credentials['access_level_data']['Notifications']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    #print('store_id', store_id)
    last_checked_log_id = 0
    while True:
        time.sleep(2)
        try:
            data, last_checked_log_id = db.alerts(last_checked_log_id, store_id)
            #print('data', data, last_checked_log_id)
            ws.send(data)
            
        except Exception as e:
            print('error ws', e)
            ws.close()

"""
@app.route('/get_feedback_qestions', methods=['GET'])
@token_required
def get_feedback_qestions(credentials):
    store_id = int(request.args.get('store_id'))

    user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    data = db.get_feedback_questions(store_id)
    if data:
        return jsonify({'type':1, 'data': data})
    else:
        return jsonify({'type':0, 'msg': 'Fetching Questions is not success'})


@app.route('/get_feedback_questions_app', methods=['GET'])
def get_feedback_questions_app():
    store_id = int(request.args.get('store_id'))
    data = db.get_feedback_questions(store_id)
    if data:
        return jsonify({'type':1, 'data': data})
    else:
        return jsonify({'type':0, 'msg': 'Fetching Questions is not success'})

@app.route('/add_feedback', methods=['POST'])
@token_required
def add_feedback(credentials):
    '''
    {   
        "store_id": 1,
        "username": "",
        "feedback_data":[
                {"id": 1, "rating": 3, "feedback": "the footfall is very usefull"},
                {"id": 2, "rating": , "feedback": ""},
                {"id":  , "rating": , "feedback": ""},
        ]
    }
    '''

    data = request.get_json()
    username = data['username']
    feedback_data = data['feedback_data']
    store_id = data['store_id']

    user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    question_ids = []
    ratings = []
    feedbacks = []
    for feedback_datum in feedback_data:
        if 'id' not in feedback_datum:
            continue
        elif not feedback_datum['id']:
            continue
        else:
            question_ids.append(feedback_datum['id'])
            if 'rating' in feedback_datum:
                ratings.append(feedback_datum['rating'])
            else:
                ratings.append(None)
            if 'feedback' in feedback_datum:
                feedbacks.append(feedback_datum['feedback'])
            else:
                feedbacks.append(None)

    feedback_id = db.add_feedback(store_id, credentials['user_id'], username, question_ids, ratings, feedbacks)
    if feedback_id:
        return jsonify({'type':1, 'msg': 'Feedback is Submitted'})
    else:
        return jsonify({'type':0, 'msg': 'Feedback is not Submitted'})

@app.route('/add_feedback_app', methods=['POST'])
def add_feedback_app():
    '''
    {
        "store_id": 1,
        "username": "",
        "feedback_data":[
                {"id": 1, "rating": 3, "feedback": "the footfall is very usefull"},
                {"id": 2, "rating": , "feedback": ""},
                {"id":  , "rating": , "feedback": ""},
        ]
    }
    '''

    data = request.get_json()
    username = data['username']
    feedback_data = data['feedback_data']
    store_id = data['store_id']

    question_ids = []
    ratings = []
    feedbacks = []
    for feedback_datum in feedback_data:
        if 'id' not in feedback_datum:
            continue
        elif not feedback_datum['id']:
            continue
        else:
            question_ids.append(feedback_datum['id'])
            if 'rating' in feedback_datum:
                ratings.append(feedback_datum['rating'])
            else:
                ratings.append(None)
            if 'feedback' in feedback_datum:
                feedbacks.append(feedback_datum['feedback'])
            else:
                feedbacks.append(None)

    feedback_id = db.add_feedback(store_id, None, username, question_ids, ratings, feedbacks)
    if feedback_id:
        return jsonify({'type':1, 'msg': 'Feedback is Submitted'})
    else:
        return jsonify({'type':0, 'msg': 'Feedback is not Submitted'})

"""

@app.route('/get_feedback_cards', methods=['GET'])
@token_required
def get_feedback_cards(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.get_feedback_cards(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/get_feedback_charts', methods=['GET'])
@token_required
def get_feedback_charts(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.get_feedback_charts(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/get_feedback_graphs', methods=['GET'])
@token_required
def get_feedback_graphs(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date, '%Y-%m-%d')
    else:
        from_date = datetime.datetime.now().date()-datetime.timedelta(days=6)
    if to_date:
        to_date = datetime.datetime.strptime(to_date, '%Y-%m-%d')
    else:
        to_date = datetime.datetime.now().date()

    data = db.get_feedback_graphs(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/get_all_feedbacks', methods=['GET'])
@token_required
def get_all_feedbacks(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))
    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.get_all_feedbacks(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/create_new_zone', methods=['POST'])
@token_required
def create_new_zone(credentials):
    try:
        data = request.get_json()
        """ Input structure -
        {
            "zone_name": "",
            "zone_category_id": 1,
            "store_id": 1,
            "features_ids": "1,3",
            "camera_data": [
                {"camera_id":1, "zone_coordinates": {"x1":1, "y1":1, "x2":1, "y2":1}},
                {"camera_id":2, "zone_coordinates": {"x1":1, "y1":1, "x2":1, "y2":1}},
            ]
        }
        features_ids - are the comma seperated values of feature ids
        """
        zone_name = data['zone_name']
        zone_category_id = data['zone_category_id']
        store_id = data['store_id']
        features_ids = data['features_ids']
        camera_data = data['camera_data']
        
        camera_ids = []
        for camera_datum in camera_data:
            camera_ids.append(camera_datum['camera_id'])

        if not db.check_cameras_with_store(store_id, camera_ids):
            return jsonify({'type':0, 'msg':'Camera is not belongs to the given Stroe'})

        user_id = credentials['user_id']

        #!user_organization_id, user_store_permission = db.check_user_permission(user_id, store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        if not user_store_permission[store_id]['write']:
            return jsonify({'type':0, 'msg':'User doesnot have Write Permission'})

        zone_ids = db.create_new_zone(zone_name, zone_category_id, features_ids, camera_data, store_id, user_id)
        if len(zone_ids) == len(camera_data):
            return jsonify({'type':1, 'zone_ids': zone_ids, 'msg': 'Zone Created Successfully'})
        else:
            return jsonify({'type':0, 'zone_ids': zone_ids, 'msg': 'Zone is not Created'})

    except Exception as e:
        logger.exception(f'error in create_new_zone - {e}')
        return jsonify({'type':0, 'msg': 'Zone is not Created'})

@app.route('/get_zones_1', methods=['GET'])
@token_required
def get_zones_1(credentials):
    store_id = int(request.args.get('store_id'))
    zone_category_id = int(request.args.get('zone_category_id', 0))
    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})


    data = db.get_zones_1(store_id, zone_category_id)
    #print('data', data)

    if len(data):
        return jsonify({'type':1, 'data': data})
    else:
        return jsonify({'type':0, 'data': data, 'msg': 'Zone is not fetched'})

@app.route('/edit_zone', methods=['POST'])
@token_required
def edit_zone(credentials):
    try:
        data = request.get_json()
        """ Input structure -
        {
            "reference_id": "",
            "zone_name": "",
            "zone_category_id": 1,
            "store_id": 1,
            "features_ids": "1,3",
            "camera_data": [
                {"zone_id":1, "camera_id":1, "zone_coordinates": {"x1":1, "y1":1, "x2":1, "y2":1}},
                {"zone_id":2, "camera_id":2, "zone_coordinates": {"x1":1, "y1":1, "x2":1, "y2":1}},
            ]
        }
        features_ids - are the comma seperated values of feature ids
        """
        reference_id = data['reference_id']
        zone_name = data['zone_name']
        zone_category_id = data['zone_category_id']
        store_id = data['store_id']
        features_ids = data['features_ids']
        camera_data = data['camera_data']

        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
                elif not user_store_permission[store_id]['write']:
                    return jsonify({'type':0, 'msg':'User doesnot have write Permission to the Store'})

            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

            #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
            if not credentials['access_level_data']['System Configuration']:
                return jsonify({'type':0, 'msg':'User doesnot have Access'})

        camera_ids = []
        for camera_datum in camera_data:
            camera_ids.append(camera_datum['camera_id'])

        if not db.check_cameras_with_store(store_id, camera_ids):
            return jsonify({'type':0, 'msg':'Camera is not belongs to the given Stroe'})


        zone_ids = db.edit_zone(reference_id, zone_name, zone_category_id, features_ids, camera_data, store_id, credentials['user_id'])
        return jsonify({'type':1, 'zone_ids': zone_ids, 'msg': 'Zone Updated Successfully'})

    except Exception as e:
        logger.exception(f'error in edit_zone - {e}')
        return jsonify({'type':0, 'msg': 'Zone is not Updated'})

@app.route('/delete_zone_1', methods=['DELETE'])
@token_required
def delete_zone_1(credentials):
    store_id = int(request.args.get('store_id'))
    reference_id = request.args.get('reference_id')

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            elif not user_store_permission[store_id]['delete']:
                return jsonify({'type':0, 'msg':'User doesnot have delete Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'System Configuration'):
        if not credentials['access_level_data']['System Configuration']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    flag, zone_ids = db.delete_zone_1(credentials['user_id'], store_id, reference_id)
    if flag:
        return jsonify({'type':1, 'zone_ids': zone_ids, 'msg': 'Zone Deleted Successfully'})
    else:
        return jsonify({'type':0, 'zone_ids': zone_ids, 'msg': 'Zone is not Deleted'})

@app.route('/get_feedback_questions', methods=['GET'])
@token_required
def get_feedback_questions(credentials):
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    questions = db.get_feedback_questions()
    if questions:
        return jsonify({'type':1, 'data': {'questions':questions}})
    else:
        return jsonify({'type':0, 'msg': 'Fetching Questions is not success'})

@app.route('/add_feedbacks', methods=['POST'])
@token_required
def add_feedbacks(credentials):
    data = request.get_json()
    '''
    {
        "store_id": 1,
        "rating_id": 1,
        "question_ids": "1,2,3"
    }
    '''

    store_id = data['store_id']
    rating_id = data['rating_id']
    question_ids = None
    if 'question_ids' in data:
        question_ids = data['question_ids']

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    feedback_id = db.add_feedbacks(store_id, question_ids, rating_id)
    if feedback_id:
        return jsonify({'type':1, 'feedback_id': feedback_id})
    else:
        return jsonify({'type':0, 'msg': 'Feedbacks is not saved'})

@app.route('/get_feedback_cards_1', methods=['GET'])
@token_required
def get_feedback_cards_1(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.get_feedback_cards_1(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/get_feedback_charts_1', methods=['GET'])
@token_required
def get_feedback_charts_1(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date + '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.get_feedback_charts_1(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/get_feedback_graphs_1', methods=['GET'])
@token_required
def get_feedback_graphs_1(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    if from_date:
        from_date = datetime.datetime.strptime(from_date + '_00-00-00', '%Y-%m-%d_%H-%M-%S')
    else:
        from_date = datetime.datetime.now()-datetime.timedelta(days=6)
        from_date = from_date.replace(hour=0, minute=0, second=0, microsecond=0)
    if to_date:
        to_date = datetime.datetime.strptime(to_date+ '_23-59-59', '%Y-%m-%d_%H-%M-%S')
    else:
        to_date = datetime.datetime.now().replace(hour=23, minute=59, second=59)

    data = db.get_feedback_graphs_1(store_id, from_date, to_date)
    return jsonify(data)

@app.route('/check_settings_update', methods=['GET'])
def check_settings_update():
    camera_ids = request.args.get('camera_ids')
    #print('camera_ids1###', type(camera_ids), camera_ids)
    camera_ids = camera_ids.split(',')
    camera_ids = [int(x) for x in camera_ids]
    #print('camera_ids1###', type(camera_ids), camera_ids)
    update_flag = db.check_settings_update(camera_ids)
    return jsonify({'type':1, 'update_flag':update_flag})

@app.route('/get_settings_update', methods=['GET'])
def get_settings_update():
    camera_ids = request.args.get('camera_ids')
    #print('camera_ids222', type(camera_ids), camera_ids)
    camera_ids = camera_ids.split(',')
    camera_ids = [int(x) for x in camera_ids]
    #print('camera_ids222', type(camera_ids), camera_ids)
    flag, data = db.get_settings_update(camera_ids)
    if flag:
        return jsonify({'type':1, 'data':data})
    else:
        return jsonify({'type':0, 'data':data})
    
@app.route('/update_system_settings', methods=['GET'])
def update_system_settings():
    table_name = request.args.get('table_name')
    camera_id = None
    zone_id = None
    if 'camera_id' in request.args:
        camera_id = request.args.get('camera_id')
    if 'zone_id' in request.args:
        zone_id = request.args.get('zone_id')

    #print('update_system_settings', table_name, camera_id, zone_id)
    flag = db.update_system_settings(table_name, camera_id, zone_id)
    if flag:
        return jsonify({'type':1})
    else:
        return jsonify({'type':0})

@app.route('/get_dwell_zone_category', methods=['GET'])
@token_required
def get_dwell_zone_category(credentials):
    store_id = int(request.args.get('store_id'))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        #!if not db.check_user_access_level(credentials['user_id'], user_organization_id, 'Analytics'):
        if not credentials['access_level_data']['Analytics']:
            return jsonify({'type':0, 'msg':'User doesnot have Access'})

    data = db.get_dwell_zone_category(store_id)
    print(data)
    if data:
        return jsonify({'type':1, 'data':data})
    else:
        return jsonify({'type':0, 'data':data})

'''
insert into "user"(username, password, name, session_time) values('admin','$5$rounds=535000$WhDTRnc6Y.yy841Y$3faIVyvdtPBHIe0X3jBneTiiwhKHn8rJ8WFOZj88jX0', 'admin', 10);
insert into role(role_name) values('mialo_admin');
insert into user_role_mapping(user_id,role_id) values(1,1);

insert into access_level(access_level_name) values('Analytics');
insert into access_level(access_level_name) values('Campaign Management');
insert into access_level(access_level_name) values('System Configuration');
insert into access_level(access_level_name) values('Report');
insert into access_level(access_level_name) values('User Management');
insert into access_level(access_level_name) values('Notifications');
insert into access_level(access_level_name) values('Feedback');

insert into access(role_id,access_level,permission) values(1,ARRAY[1,2,3,4,5,6,7,8],ARRAY[0]);


insert into organizations (name) values('mialo');
insert into stores(name, organization_id) values('store_1', 1);
insert into stores(name, organization_id) values('store_2', 1);

insert into devices(name, device_key, store_id) values('d1', 'd1', 1);
insert into camera(camera_name, device_id, rtsp_link) values('mialo', 1, 'rtsp://admin:123456@192.168.20.85:554/');
insert into zone_category(zone_name) values('footfall_zone');
insert into zone(zone_name, zone_category_id, roi, store_id, camera_id) values('zone_1', 1, '[50, 0, 900, 1080]', 1, 1);


insert into dwell_zone_category(name) values('Cash Counter');
insert into dwell_zone_category(name) values('Waiting Area');
insert into dwell_zone_category(name) values('Service Area');
insert into dwell_zone_category(name) values('Shopping Area');
insert into dwell_zone_category(name) values('Tables');
'''

############    Face Recognition API    ############

@app.route('/registerUser', methods=['POST'])
@token_required
def register_user(credentials):
    try:
        data = request.get_json()
        images = data.get('img_paths')
        user_name = data.get('user_name')
        employee_id = data.get('employee_id').upper()
        mobile = data.get('mobile')
        email = data.get('email')
        store_id = data.get('store_id')

        status, message = db.register_user(user_name, employee_id, mobile, email, store_id)
        if not status:
            return jsonify(message)

        img_paths = []
        os.makedirs(f'./data/reg_images/{employee_id}/', exist_ok=True)
        for i, img in enumerate(images):
            img = img.split(',')[-1]
            path = f'{employee_id}_{i}.png'
            with open(f'./data/reg_images/{employee_id}/{path}', "wb") as fh:
                fh.write(base64.b64decode(img))
            img_paths.append(path)

        if img_paths:
            register_id = message['user_id']
            status, image_message = db.add_user_images(register_id, img_paths)
            if not status:
                return jsonify(image_message)

        return jsonify(message)

    except Exception as e:
        logger.exception("Error in register_user")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})


@app.route('/getRegisterUsers', methods=['GET'])
@token_required
def get_register_users(credentials):
    try:
        page_no = request.values.get('page_no', 1, int)
        page_limit = request.values.get('page_limit', 10, int)
        store_id = request.values.get('store_id', 1, int)

        user_data, count = db.get_registered_users(page_no - 1, page_limit, store_id)
        return jsonify({'status': 1, 'message': 'successful', 'data': user_data, 'count': count})
    except Exception as e:
        logger.exception("Error in get_register_users")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})


@app.route('/get_registered_user', methods=['GET'])
@token_required
def get_registered_user(credentials):
    try:
        user_id = request.values.get('user_id', type=int)
        status, data = db.get_registered_user(user_id)

        if status:
            return jsonify({'status': 1, 'message': 'successful', 'data': data})
        else:
            return jsonify({'status': 0, 'message': 'User not found', 'data': {}})
    except Exception as e:
        logger.exception("Error in get_registered_user")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})


@app.route('/editUser', methods=['POST'])
@token_required
def edit_user(credentials):
    try:
        data = request.get_json()
        reg_id = data.get('user_id')
        employee_id = data.get('employee_id').upper()
        user_name = data.get('user_name')
        mobile = data.get('mobile')
        email = data.get('email')

        status, message = db.edit_registered_user(reg_id, employee_id, user_name, mobile, email)
        if not status:
            return jsonify(message)

        images = data.get('img_paths', [])
        if images:
            img_paths = []
            os.makedirs(f'./data/reg_images/{employee_id}/', exist_ok=True)
            for i, img in enumerate(images):
                img = img.split(',')[-1]
                path = f'{employee_id}_edit_{i}.png'
                with open(f'./data/reg_images/{employee_id}/{path}', "wb") as fh:
                    fh.write(base64.b64decode(img))
                img_paths.append(path)

            status, image_message = db.edit_registered_user_images(reg_id, img_paths)
            if not status:
                return jsonify(image_message)

        return jsonify(message)
    except Exception as e:
        logger.exception("Error in edit_user")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})


@app.route('/removeUser', methods=['POST'])
@token_required
def remove_user(credentials):
    try:
        user_ids = request.get_json().get('user_id')
        deleted_ids = []

        for uid in user_ids:
            status = db.delete_registered_user(uid)
            if status:
                deleted_ids.append(uid)
            else:
                return jsonify({'status': 0, 'message': f'Failed to remove user with ID {uid}', 'deleted_ids': deleted_ids})

        return jsonify({'status': 1, 'message': 'User(s) removed successfully', 'deleted_ids': deleted_ids})
    except Exception as e:
        logger.exception("Error in remove_user")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})


@app.route('/userSync', methods=['GET'])
def get_user_changes():
    try:
        data = request.get_json()
        store_id = list(data.keys())[0]
        timestamp = data[store_id]

        timestamp_dt = datetime.datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S.%f')
        flag, new_data, edit_data, deleted_ids = db.get_register_changes(timestamp_dt, store_id)
        print('?user ', flag, len(new_data), len(edit_data), len(deleted_ids)) 
        current_time = str(datetime.datetime.now())
        if flag:
            return jsonify({
                'status': 1,
                'new': new_data,
                'edited': edit_data,
                'deleted': deleted_ids,
                'timestamp': current_time
            })
            
        else:
            return jsonify({
                'status': 0,
                'message': 'Database Operation error',
                'new': {},
                'edited': {},
                'deleted': [],
                'timestamp': current_time
            })
    except Exception as e:
        logger.exception(f"Error in get_user_changes-{e}")
        return jsonify({'status': 0, 'message': 'Internal Server Error', 'new': {}, 'edited': {}, 'deleted': [], 'timestamp': data.get(store_id, "")})



####### for testing purpose ########
"""
@app.route('/loginCheck', methods=['POST'])
def login_check():
    password = request.get_json().get('password')
    username = request.get_json().get('username')
    user_id = db.check_user(username, password)

    if user_id != -1:
        token = jwt.encode({'user_id': user_id,
                            'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=720)}, app.config['SECRET_KEY'], algorithm='HS256')
        response = jsonify({'type': 1, 'token': token})
        response.headers.add("x-access-token", token)
    else:
        result = {'type': 0, 'msg': 'Login failed'}
        response = jsonify({'result': result})
        response.headers.add("Access-Control-Allow-Methods", "POST")

    return response
"""

@app.route('/loginEntry', methods=['POST'])
def login_entry():
    password = request.get_json().get('password')
    username = request.get_json().get('username')

    data = db.add_user(username, password)
    if data:
        result = {'type': 1, 'msg': 'Admin added to database'}
        response = jsonify({'result': result})
    else:
        result = {'type': 0, 'msg': 'Failed to add admin to database'}
        response = jsonify({'result': result})

    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add("Access-Control-Allow-Methods", "POST")
    return response

# CRUD APIs for Organizations
@app.route('/organizations', methods=['POST'])
def create_organization(credentials):
    try:
        data = request.get_json()
        name = data.get('name')
        created_by = data.get('created_by')
        org_id = db.create_organization(name, created_by)
        if org_id:
            return jsonify({'id': org_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_organization')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/organizations/<int:org_id>', methods=['GET'])
def get_organization(org_id):
    try:
        org = db.get_organization(org_id)
        if org:
            return jsonify({'id': org.id, 'name': org.name, 'created_by': org.created_by, 'created_at': org.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_organization')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/organizations/<int:org_id>', methods=['PUT'])
def update_organization(org_id):
    try:
        data = request.get_json()
        name = data.get('name')
        modified_by = data.get('modified_by')
        success = db.update_organization(org_id, name, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_organization')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/organizations/<int:org_id>', methods=['DELETE'])
def delete_organization(org_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_organization(org_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_organization')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for Stores
@app.route('/stores', methods=['POST'])
def create_store():
    try:
        data = request.get_json()
        name = data.get('name')
        organization_id = data.get('organization_id')
        created_by = data.get('created_by')
        store_id = db.create_store(name, organization_id, created_by)
        if store_id:
            return jsonify({'id': store_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_store')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/stores/<int:store_id>', methods=['GET'])
def get_store_by_id(store_id):
    try:
        store = db.get_store(store_id)
        if store:
            return jsonify({'id': store.id, 'name': store.name, 'organization_id': store.organization_id, 'created_by': store.created_by, 'created_at': store.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_store_by_id')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/stores/<int:store_id>', methods=['PUT'])
def update_store(store_id):
    try:
        data = request.get_json()
        name = data.get('name')
        modified_by = data.get('modified_by')
        success = db.update_store(store_id, name, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_store')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/stores/<int:store_id>', methods=['DELETE'])
def delete_store(store_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_store(store_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_store')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for Devices
@app.route('/devices', methods=['POST'])
def create_device():
    try:
        data = request.get_json()
        name = data.get('name')
        ip_address = data.get('ip_address')
        store_id = data.get('store_id')
        status = data.get('status', True)
        created_by = data.get('created_by')
        device_id = db.create_device(name, ip_address, store_id, status, created_by)
        if device_id:
            return jsonify({'id': device_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_device')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/devices/<int:device_id>', methods=['GET'])
def get_device(device_id):
    try:
        device = db.get_device(device_id)
        if device:
            return jsonify({'id': device.id, 'name': device.name, 'ip_address': device.ip_address, 'store_id': device.store_id, 'status': device.status, 'created_by': device.created_by, 'created_at': device.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_device')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/devices/<int:device_id>', methods=['PUT'])
def update_device(device_id):
    try:
        data = request.get_json()
        name = data.get('name')
        ip_address = data.get('ip_address')
        status = data.get('status', True)
        modified_by = data.get('modified_by')
        success = db.update_device(device_id, name, ip_address, status, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_device')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/devices/<int:device_id>', methods=['DELETE'])
def delete_device(device_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_device(device_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_device')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for Camera
@app.route('/cameras', methods=['POST'])
def create_camera():
    try:
        data = request.get_json()
        name = data.get('name')
        ip_address = data.get('ip_address')
        device_id = data.get('device_id')
        rtsp_url = data.get('rtsp_url')
        store_id = data.get('store_id')
        created_by = data.get('created_by')
        camera_id = db.create_camera(name, ip_address, device_id, rtsp_url, store_id, created_by)
        if camera_id:
            return jsonify({'id': camera_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_camera')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/cameras/<int:camera_id>', methods=['GET'])
def get_camera(camera_id):
    try:
        camera = db.get_camera(camera_id)
        if camera:
            return jsonify({'id': camera.id, 'name': camera.name, 'ip_address': camera.ip_address, 'device_id': camera.device_id, 'rtsp_url': camera.rtsp_url, 'store_id': camera.store_id, 'created_by': camera.created_by, 'created_at': camera.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_camera')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/cameras/<int:camera_id>', methods=['PUT'])
def update_camera(camera_id):
    try:
        data = request.get_json()
        name = data.get('name')
        ip_address = data.get('ip_address')
        rtsp_url = data.get('rtsp_url')
        modified_by = data.get('modified_by')
        success = db.update_camera(camera_id, name, ip_address, rtsp_url, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_camera')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/cameras/<int:camera_id>', methods=['DELETE'])
def delete_camera(camera_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_camera(camera_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_camera')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for Zone
@app.route('/zones', methods=['POST'])
def create_zone():
    try:
        data = request.get_json()
        name = data.get('name')
        roi = data.get('roi')
        camera_id = data.get('camera_id')
        created_by = data.get('created_by')
        zone_id = db.create_zone(name, roi, camera_id, created_by)
        if zone_id:
            return jsonify({'id': zone_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_zone')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zones/<int:zone_id>', methods=['GET'])
def get_zone(zone_id):
    try:
        zone = db.get_zone(zone_id)
        if zone:
            return jsonify({'id': zone.id, 'name': zone.name, 'roi': zone.roi, 'camera_id': zone.camera_id, 'created_by': zone.created_by, 'created_at': zone.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_zone')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zones/<int:zone_id>', methods=['PUT'])
def update_zone(zone_id):
    try:
        data = request.get_json()
        name = data.get('name')
        roi = data.get('roi')
        modified_by = data.get('modified_by')
        success = db.update_zone(zone_id, name, roi, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_zone')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zones/<int:zone_id>', methods=['DELETE'])
def delete_zone(zone_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_zone(zone_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_zone')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for ZoneBehaviourAssignment
@app.route('/zone_behaviour_assignments', methods=['POST'])
def create_zone_behaviour_assignment():
    try:
        data = request.get_json()
        zone_id = data.get('zone_id')
        behaviour_id = data.get('behaviour_id')
        config = data.get('config')
        created_by = data.get('created_by')
        zba_id = db.create_zone_behaviour_assignment(zone_id, behaviour_id, config, created_by)
        if zba_id:
            return jsonify({'id': zba_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_zone_behaviour_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zone_behaviour_assignments/<int:zba_id>', methods=['GET'])
def get_zone_behaviour_assignment(zba_id):
    try:
        zba = db.get_zone_behaviour_assignment(zba_id)
        if zba:
            return jsonify({'id': zba.id, 'zone_id': zba.zone_id, 'behaviour_id': zba.behaviour_id, 'config': zba.config, 'created_by': zba.created_by, 'created_at': zba.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_zone_behaviour_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zone_behaviour_assignments/<int:zba_id>', methods=['PUT'])
def update_zone_behaviour_assignment(zba_id):
    try:
        data = request.get_json()
        config = data.get('config')
        modified_by = data.get('modified_by')
        success = db.update_zone_behaviour_assignment(zba_id, config, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_zone_behaviour_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zone_behaviour_assignments/<int:zba_id>', methods=['DELETE'])
def delete_zone_behaviour_assignment(zba_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_zone_behaviour_assignment(zba_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_zone_behaviour_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for ZoneTagAssignment
@app.route('/zone_tag_assignments', methods=['POST'])
def create_zone_tag_assignment():
    try:
        data = request.get_json()
        zone_id = data.get('zone_id')
        tag_id = data.get('tag_id')
        created_by = data.get('created_by')
        zta_id = db.create_zone_tag_assignment(zone_id, tag_id, created_by)
        if zta_id:
            return jsonify({'id': zta_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_zone_tag_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zone_tag_assignments/<int:zta_id>', methods=['GET'])
def get_zone_tag_assignment(zta_id):
    try:
        zta = db.get_zone_tag_assignment(zta_id)
        if zta:
            return jsonify({'id': zta.id, 'zone_id': zta.zone_id, 'tag_id': zta.tag_id, 'created_by': zta.created_by, 'created_at': zta.created_at, 'status': 1})
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_zone_tag_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zone_tag_assignments/<int:zta_id>', methods=['PUT'])
def update_zone_tag_assignment(zta_id):
    try:
        data = request.get_json()
        tag_id = data.get('tag_id')
        modified_by = data.get('modified_by')
        success = db.update_zone_tag_assignment(zta_id, tag_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in update_zone_tag_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/zone_tag_assignments/<int:zta_id>', methods=['DELETE'])
def delete_zone_tag_assignment(zta_id):
    try:
        data = request.get_json()
        modified_by = data.get('modified_by')
        success = db.delete_zone_tag_assignment(zta_id, modified_by)
        return jsonify({'status': 1 if success else 0})
    except Exception as e:
        logger.exception('Error in delete_zone_tag_assignment')
        return jsonify({'status': 0, 'error': str(e)}), 500

# CRUD APIs for Events
@app.route('/events', methods=['POST'])
def create_event():
    try:
        data = request.get_json()
        event_id = db.create_event(
            zone_id=data.get('zone_id'),
            behaviour_id=data.get('behaviour_id'),
            track_id=data.get('track_id'),
            event_type=data.get('event_type'),
            event_date=data.get('event_date'),
            event_time=data.get('event_time'),
            image_path=data.get('image_path'),
            metadata=data.get('metadata'),
            name=data.get('name'),
            code=data.get('code'),
            description=data.get('description'),
            created_by=data.get('created_by')
        )
        if event_id:
            return jsonify({'id': event_id, 'status': 1})
        return jsonify({'status': 0}), 400
    except Exception as e:
        logger.exception('Error in create_event')
        return jsonify({'status': 0, 'error': str(e)}), 500

@app.route('/events/<int:event_id>', methods=['GET'])
def get_event(event_id):
    try:
        event = db.get_event(event_id)
        if event:
            return jsonify({
                'id': event.id,
                'zone_id': event.zone_id,
                'behaviour_id': event.behaviour_id,
                'track_id': event.track_id,
                'event_type': event.event_type,
                'event_date': event.event_date,
                'event_time': event.event_time,
                'image_path': event.image_path,
                'metadata': event.metadata,
                'name': event.name,
                'code': event.code,
                'description': event.description,
                'created_by': event.created_by,
                'created_at': event.created_at,
                'modified_by': event.modified_by,
                'modified_at': event.modified_at,
                'status': 1
            })
        return jsonify({'status': 0}), 404
    except Exception as e:
        logger.exception('Error in get_event')
        return jsonify({'status': 0, 'error': str(e)}), 500

# GET APIs for ZoneBehaviours
@app.route('/zone_behaviours', methods=['GET'])
def get_zone_behaviours():
    try:
        behaviours = db.get_zone_behaviours()
        result = [
            {'id': b.id, 'name': b.name, 'code': b.code}
            for b in behaviours
        ]
        return jsonify({'data': result, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_zone_behaviours')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# GET APIs for ZoneTags
@app.route('/zone_tags', methods=['GET'])
def get_zone_tags():
    try:
        tags = db.get_zone_tags()
        result = [
            {'id': t.id, 'name': t.name}
            for t in tags
        ]
        return jsonify({'data': result, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_zone_tags')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all Organizations
@app.route('/organizations/all', methods=['GET'])
def get_all_organizations():
    try:
        orgs = db.get_all_organizations()
        data = [
            {'id': o.id, 'name': o.name, 'created_by': o.created_by, 'created_at': o.created_at, 'modified_by': o.modified_by, 'modified_at': o.modified_at}
            for o in orgs
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_organizations')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all Stores
@app.route('/stores/all', methods=['GET'])
def get_all_stores():
    try:
        stores = db.get_all_stores()
        data = [
            {'id': s.id, 'name': s.name, 'organization_id': s.organization_id, 'created_by': s.created_by, 'created_at': s.created_at, 'modified_by': s.modified_by, 'modified_at': s.modified_at}
            for s in stores
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_stores')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all Devices
@app.route('/devices/all', methods=['GET'])
def get_all_devices():
    try:
        devices = db.get_all_devices()
        data = [
            {'id': d.id, 'name': d.name, 'ip_address': d.ip_address, 'store_id': d.store_id, 'status': d.status, 'created_by': d.created_by, 'created_at': d.created_at, 'modified_by': d.modified_by, 'modified_at': d.modified_at}
            for d in devices
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_devices')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all Cameras
@app.route('/cameras/all', methods=['GET'])
def get_all_cameras():
    try:
        cameras = db.get_all_cameras()
        data = [
            {'id': c.id, 'name': c.name, 'ip_address': c.ip_address, 'device_id': c.device_id, 'rtsp_url': c.rtsp_url, 'store_id': c.store_id, 'created_by': c.created_by, 'created_at': c.created_at, 'modified_by': c.modified_by, 'modified_at': c.modified_at}
            for c in cameras
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_cameras')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all Zones
@app.route('/zones/all', methods=['GET'])
def get_all_zones():
    try:
        zones = db.get_all_zones()
        data = [
            {'id': z.id, 'name': z.name, 'roi': z.roi, 'camera_id': z.camera_id, 'created_by': z.created_by, 'created_at': z.created_at, 'modified_by': z.modified_by, 'modified_at': z.modified_at}
            for z in zones
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_zones')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all ZoneBehaviourAssignments
@app.route('/zone_behaviour_assignments/all', methods=['GET'])
def get_all_zone_behaviour_assignments():
    try:
        zbas = db.get_all_zone_behaviour_assignments()
        data = [
            {'id': z.id, 'zone_id': z.zone_id, 'behaviour_id': z.behaviour_id, 'config': z.config, 'created_by': z.created_by, 'created_at': z.created_at, 'modified_by': z.modified_by, 'modified_at': z.modified_at}
            for z in zbas
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_zone_behaviour_assignments')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all ZoneTagAssignments
@app.route('/zone_tag_assignments/all', methods=['GET'])
def get_all_zone_tag_assignments():
    try:
        ztas = db.get_all_zone_tag_assignments()
        data = [
            {'id': z.id, 'zone_id': z.zone_id, 'tag_id': z.tag_id, 'created_by': z.created_by, 'created_at': z.created_at, 'modified_by': z.modified_by, 'modified_at': z.modified_at}
            for z in ztas
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_zone_tag_assignments')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})

# Get all Events
@app.route('/events/all', methods=['GET'])
def get_all_events():
    try:
        events = db.get_all_events()
        data = [
            {'id': e.id, 'zone_id': e.zone_id, 'behaviour_id': e.behaviour_id, 'track_id': e.track_id, 'event_type': e.event_type, 'event_date': e.event_date, 'event_time': e.event_time, 'image_path': e.image_path, 'metadata': e.metadata, 'name': e.name, 'code': e.code, 'description': e.description, 'created_by': e.created_by, 'created_at': e.created_at, 'modified_by': e.modified_by, 'modified_at': e.modified_at}
            for e in events
        ]
        return jsonify({'data': data, 'status': 1})
    except Exception as e:
        logger.exception('Error in get_all_events')
        return jsonify({'data': [], 'status': 0, 'error': str(e)})
