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
import time
from typing import List
from storage import Storage


storage = Storage()
image_util = storage.storage_class()
ssl._create_default_https_context = ssl._create_unverified_context

logger = logging.getLogger(__name__)
app = Flask(__name__)
CORS(app)

db = Database()

app.config['SECRET_KEY'] = 'samplesecretkey'

@app.route('/dashboard/')
def send_dash_home():
    return send_from_directory('dashboard', 'index.html')

@app.route('/dashboard/<path:path>')
def send_dash_all(path):
    return send_from_directory('dashboard', path)

@app.route('/assets/<path:path>')
def send_assets_all(path):
    return send_from_directory('dashboard/assets', path)

@app.route('/')
def send_home():
    return send_from_directory('dashboard', 'index.html')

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

@app.route('/download_report', methods=['GET'])
def download_report():
    file_path = str(request.args.get('file_path'))
    return send_from_directory(os.path.join('data', 'reports'), file_path)

@app.route('/img/<path:path>')
def send_img(path):
    return send_from_directory('./', path)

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
def create_organization():
    try:
        data = request.get_json()
        name = data.get('name')
        created_by = data.get('created_by')
        org_id, org_key = db.create_organization(name, created_by)
        if org_id:
            return jsonify({'id': org_id, 'key': org_key, 'status': 1})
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
        store_id, store_key = db.create_store(name, organization_id, created_by)
        if store_id:
            return jsonify({'id': store_id, 'key': store_key, 'status': 1})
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
        device_id, device_key = db.create_device(name, ip_address, store_id, status, created_by)
        if device_id:
            return jsonify({'id': device_id,'key': device_key, 'status': 1})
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
def _update_camera(camera_id):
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
def _delete_camera(camera_id):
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
def _create_zone():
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
def _update_zone(zone_id):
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
def _delete_zone(zone_id):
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
    
@app.route('/camera/config', methods=['POST'])
def get_camera_config():
    try:
        data = request.get_json()
        organization_key = data.get('organization_key')
        store_key = data.get('store_key')
        device_key = data.get('device_key')

        if not organization_key or not store_key or not device_key:
            return jsonify({'status': 0, 'error': 'organization_key, store_key and device_key are required'}), 400

        response_data = db.get_camera_config(organization_key, store_key, device_key)
        if response_data:
            return jsonify({'status': 1, 'data': response_data}), 200
        return jsonify({'status': 0, 'error': 'No data found'}), 404

    except Exception as e:
        logger.exception('Error in get_camera_config')
        return jsonify({'status': 0, 'error': str(e)}), 500
    

@app.route("/event_log_sync", methods=["POST"])
def event_log_sync():
    try:
        data = request.get_json(force=True)
        # handle double-encoded JSON string
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except Exception:
                return jsonify({'type': 0}), 400

        device_key = next(iter(data.keys()), None)
        if not device_key:
            return jsonify({'type': 0}), 400

        device_info = db.authorize_device(device_key)
        if not device_info:
            logger.warning(f"Unauthorized device: {device_key}")
            return jsonify({'type': 0}), 403

        store_id = device_info.get("store_id")
        payload_map = data[device_key] or {}
        added_keys = []

        for record in payload_map:
            ev_payload = {
                "zone_id": record.get("zone_id"),
                "camera_id": record.get("camera_id"),
                "behaviour_id": record.get("behaviour_id"),
                "track_id": record.get("track_id"),
                "event_type": record.get("behaviour_code"),
                "event_timestamp": record.get("event_timestamp"),
                "image": record.get("image_path"),
                "metadata_json": record.get("metadata_json") or {}
            }

            flag = db.add_event(store_id, ev_payload)
            if flag:
                added_keys.append(record.get("id"))

        if added_keys:
            return jsonify({'type': 1, 'keys': added_keys})
        return jsonify({'type': 0})
    except Exception:
        logger.exception("event_log_sync FAILED")
        return jsonify({'type': 0}), 500

@app.route("/sync_images", methods=["POST"])
def sync_images():
    try:
        data = request.get_json(force=True)
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except Exception:
                return jsonify({'status': 0}), 400

        if not isinstance(data, list):
            return jsonify({'status': 0}), 400

        saved_images = []
        for item in data:
            img_b64 = item.get("image_b64")
            name = item.get("path")
            record_id = item.get("id")
            
            if img_b64:

                flag = db._save_image_from_payload(img_b64, name)
                if flag:
                    saved_images.append(record_id)
        if saved_images:
            return jsonify({'status': 1, 'saved': saved_images})
        return jsonify({'status': 0})
    except Exception:
        logger.exception("sync_images FAILED")
        return jsonify({'status': 0}), 500


