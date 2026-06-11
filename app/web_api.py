import os
os.makedirs('data', exist_ok=True)
os.makedirs('data/logs/', exist_ok=True)
os.makedirs('data/img/', exist_ok=True)
os.makedirs('data/feedbacks_audio/', exist_ok=True)
os.makedirs('./data/tmp/audio_processing_stage', exist_ok=True)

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
import torchreid as torchreid_person_types
import requests
import shutil
import re
from dateutil.parser import parse as dateutil_parse
import config as main_config
from notify import Notify

from crud_apis_v1 import crud_bp

notify = Notify()
storage = Storage()
image_util = storage.storage_class()
ssl._create_default_https_context = ssl._create_unverified_context

from logging.handlers import RotatingFileHandler
logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/dbfunc.log', maxBytes=50 * 1024 * 1024, backupCount=4)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)
app = Flask(__name__)
CORS(app)

app.register_blueprint(crud_bp)
logger.info("CRUD blueprint registered | prefix=/crudtest/v1")

db = Database()

torchreid_obj = torchreid_person_types.Person( "./frozen_models/yolo11n.pt", main_config.PERSON_REID, main_config.PERSON_REID_IMG_SIZE)
LLM_API_URL = os.getenv('LLM_API_URL')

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
            logger.info(f"User {credentials['user_id']} belongs to organization {user_organization_id} with store permissions: {user_store_permission}")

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
        
        if isinstance(token, bytes):
            token = token.decode('utf-8')

        response = jsonify({'type': 1, 'token': token})
        response.headers.add("Access-Control-Allow-Methods", "POST")
        response.headers.add("x-access-token", token)
        
    else:
        result = {'type': 0, 'msg': 'Login failed'}
        response = jsonify({'result': result})
    return response

@app.route('/getAccessLevels', methods=['GET'])
@token_required
def get_access_levels(credentials):
    try:
        store_id = int(request.args.get('store_id')) # store_id is necessary and it should not be 0
        #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
        logger.info(f"Fetching access levels for user_id={credentials['user_id']} on store_id={store_id}")
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        logger.info(f"User organization ID: {user_organization_id}, User store permissions: {user_store_permission}")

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
        logger.info(f"access level data fetched successfully: {data}")
        return jsonify({'data':data})
    
    except Exception as e:
        logger.exception(f"Error in get_access_levels: {e}")
        return jsonify({'type':0, 'msg':'An error occurred while fetching access levels'})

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

@app.route('/img/<path:path>')
def send_img(path):
    return send_from_directory('./', path)

# --- Helper Function (Updated to return Full Paths) ---
def get_embeddings_person_types(image_folder):
    data = {}
    try:
        # Check if folder exists
        if not os.path.exists(image_folder):
            logger.error(f"Directory not found: {image_folder}")
            return {}

        for filename in os.listdir(image_folder):
            logger.info(f"processing - {os.path.join(image_folder, filename)}")
            
            # Construct the full path
            full_path = os.path.join(image_folder, filename)
            
            # --- CRITICAL FIX: Normalize path to match API ---
            clean_path = full_path.replace('\\', '/')
            # -------------------------------------------------

            img = cv2.imread(clean_path)
            if img is None:
                continue

            # Detect and crop
            persons = torchreid_obj.crop_persons_from_image(img)
            
            if len(persons) > 1 or len(persons) == 0:
                logger.info(f"More than one person or no person detected in the image - {len(persons)}")
            else:
                # Generate embedding for the detected person
                embeddings = torchreid_obj.get_embeddings(persons[0])
                
                if embeddings is not None:
                    # Handle Tuple return (embedding, time) if your library does that
                    if isinstance(embeddings, tuple):
                        embeddings = embeddings[0]

                    # Convert to list
                    embedding_list = embeddings[0].tolist() if hasattr(embeddings[0], 'tolist') else embeddings[0]

                    # Use the CLEAN PATH as the key
                    data[clean_path] = embedding_list
                else:
                    logger.info(f"No embeddings found - {clean_path}")

        return data

    except Exception as e:
        logger.exception(f"get_embeddings error in {image_folder}: {e}")
        return data

# --- Helper Function to Split Base64 Images ---
def split_base64_images(images_str):
    """
    Correctly split a string containing one or more base64-encoded images.
    Handles Data URI format: 'data:image/png;base64,DATA' or raw base64 strings.
    Multiple images can be separated by commas if they are Data URIs.
    
    Returns a list of base64 strings (without the data URI prefix).
    """
    if not images_str:
        return []
    
    # Check if the string contains Data URI scheme
    if images_str.startswith('data:'):
        # Split by 'data:' to find multiple Data URIs
        parts = images_str.split('data:')
        image_list = []
        
        for part in parts:
            if not part.strip():
                continue
            
            # Each part should be like "image/png;base64,ACTUALDATA" or "image/png;base64,ACTUALDATA,data:..."
            # Find the base64 data after the comma
            if ',' in part:
                # Split only on the first comma (separates metadata from data)
                prefix, data = part.split(',', 1)
                
                # The data might have trailing ",data:" if there's another image
                # We need to handle this by finding where the next image starts
                if ',data:' in data:
                    # Extract only the base64 part before the next data URI
                    data = data.split(',data:')[0]
                
                image_list.append(data.strip())
        
        return image_list
    else:
        # If no Data URI scheme, assume it's raw base64 (possibly comma-separated)
        # This is the old format - just split by comma
        return [img.strip() for img in images_str.split(',') if img.strip()]

# --- API Route ---
#'PUT'
@app.route('/personType', methods=['POST'])
# @token_required
def add_person_type():
    try:
        data = request.get_json()
        person_type_name = data.get('usertype')
        images = data.get('images')

        if not person_type_name or not images:
            return jsonify({'status': 0, 'message': 'Missing usertype or images'})
           

        # 1. Process and Save Images
        saved_file_paths = [] # Keep track of every file we save
        save_directory = f'./data/person_types/{person_type_name}/'
        os.makedirs(save_directory, exist_ok=True)
        
        # Use the helper function to correctly split images
        image_list = split_base64_images(images)
        

        for i, img_b64 in enumerate(image_list):
            filename = f'{person_type_name}_{i}.png'
            file_path = os.path.join(save_directory, filename)

            try:
                with open(file_path, "wb") as fh:
                    fh.write(base64.b64decode(img_b64))
                
                # Standardize path (replace backslashes) to match what embedding function does
                clean_path = file_path.replace('\\', '/')
                saved_file_paths.append(clean_path)
                
            except Exception as file_error:
                logger.error(f"Failed to save file {filename}: {file_error}")

        # 2. Generate Embeddings (Attempt)
        # This returns a dict: {'path/to/img': [embedding...]}
        # It ONLY contains images where a person was detected.
        ai_results = get_embeddings_person_types(save_directory)

        # 3. PREPARE DATA FOR DB (The Fix)
        # We create a new dictionary that includes ALL saved files.
        # If AI result is missing, we use an empty list [].
        final_db_data = {}
        
        for path in saved_file_paths:
            # Get embedding if it exists, otherwise use empty list []
            embedding_vector = ai_results.get(path, [])
            final_db_data[path] = embedding_vector

        # 4. Save to Database
        # Now we pass 'final_db_data' which is GUARANTEED to have keys for every image.
        status, message, saved_data = db.add_person_type(name=person_type_name, embedding_data=final_db_data)
        
        if not status:
            return jsonify({'status': 0, 'message': message})
        
        return jsonify({
            'status': 1, 
            'message': message, # Will say "Success"
            'data': saved_data
        })

    except Exception as e:
        logger.exception("Error in add_person_type")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})


# ... existing imports ...

# NEW ROUTE: This serves the actual image files
@app.route('/images/<path:filename>')
def serve_image(filename):
    # This tells Flask to look inside the "./data" folder
    return send_from_directory('./data', filename)

@app.route('/personType', methods=['GET'])
# @token_required
def get_person_types():
    try:
        # 1. Fetch raw data (now includes embeddings)
        status, message, data = db.get_all_person_types()
        
        if not status:
            return jsonify({'status': 0, 'message': message})
        
        base_url = request.host_url
        
        # Group images by usertype
        grouped_data = {}
        
        for row in data:
            # Clean the image path
            raw_path = row['image_path']
            if raw_path.startswith('./data/'):
                clean_path = raw_path.replace('./data/', '', 1)
            elif raw_path.startswith('data/'):
                clean_path = raw_path.replace('data/', '', 1)
            else:
                clean_path = raw_path

            full_url = f"{base_url}images/{clean_path}"
            
            usertype = row['usertype']
            
            # Create the image object
            image_obj = {
                'id': row['id'],
                # 'usertype': usertype,
                'image_url': full_url,
                # 'embedding': row['embedding']
            }
            
            # Add to grouped data
            if usertype not in grouped_data:
                grouped_data[usertype] = []
            
            grouped_data[usertype].append(image_obj)

        return jsonify({'status': 1, 'data': grouped_data})

    except Exception as e:
        logger.exception("Error in get_person_types")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})

@app.route('/personType', methods=['DELETE'])
# @token_required
def delete_person_type():
    """
    Delete a person type and all associated images.
    Request JSON format: {"person_type_name": "employee"}
    """
    try:
        data = request.get_json()
        person_type_name = data.get('person_type_name') or data.get('usertype')
        
        if not person_type_name:
            return jsonify({'status': 0, 'message': 'Missing person_type_name or usertype parameter'})
        
        # 1. Delete from database
        status, message, deleted_name, image_paths = db.delete_person_type(person_type_name)
        
        if not status:
            return jsonify({'status': 0, 'message': message})
        
        # 2. Delete filesystem directory
        
        directory_path = f'./data/person_types/{person_type_name}/'
        
        try:
            if os.path.exists(directory_path):
                shutil.rmtree(directory_path)
                logger.info(f"Deleted directory: {directory_path}")
            else:
                logger.warning(f"Directory not found: {directory_path}")
        except Exception as fs_error:
            logger.error(f"Failed to delete directory {directory_path}: {fs_error}")
            # Don't fail the request if filesystem deletion fails
            # Database deletion already succeeded
        
        return jsonify({
            'status': 1,
            'message': message,
            'deleted_person_type': deleted_name,
            'deleted_images_count': len(image_paths)
        })
    
    except Exception as e:
        logger.exception("Error in delete_person_type")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})

@app.route('/personType', methods=['PUT'])
# @token_required
def update_person_type():
    """
    Update a person type with support for:
    - Renaming: {"old_name": "employee", "new_name": "staff"}
    - Adding images: {"old_name": "employee", "add_images": "data:image/png;base64,..."}
    - Removing images: {"old_name": "employee", "remove_image_ids": [5, 7]}
    
    Can combine all operations in one request.
    """
    try:
        data = request.get_json()
        old_name = data.get('old_name')
        new_name = data.get('new_name')
        add_images_str = data.get('add_images')
        remove_image_ids = data.get('remove_image_ids')
        
        if not old_name:
            return jsonify({'status': 0, 'message': 'Missing old_name parameter'})
        
        # Validate at least one operation is requested
        if not new_name and not add_images_str and not remove_image_ids:
            return jsonify({'status': 0, 'message': 'No update operation specified'})
        
        # 1. HANDLE ADDING NEW IMAGES (if requested)
        embedding_data = {}
        if add_images_str:
            # Determine the target directory name
            # If renaming, save to new directory; otherwise use old name
            target_name = new_name if new_name else old_name
            save_directory = f'./data/person_types/{target_name}/'
            os.makedirs(save_directory, exist_ok=True)
            
            # Split and save images
            image_list = split_base64_images(add_images_str)
            saved_file_paths = []
            
            # Get existing image count to continue numbering
            existing_count = len(os.listdir(save_directory)) if os.path.exists(save_directory) else 0
            
            for i, img_b64 in enumerate(image_list):
                filename = f'{target_name}_{existing_count + i}.png'
                file_path = os.path.join(save_directory, filename)
                
                try:
                    with open(file_path, "wb") as fh:
                        fh.write(base64.b64decode(img_b64))
                    
                    clean_path = file_path.replace('\\', '/')
                    saved_file_paths.append(clean_path)
                except Exception as file_error:
                    logger.error(f"Failed to save file {filename}: {file_error}")
            
            # Generate embeddings for new images
            ai_results = get_embeddings_person_types(save_directory)
            
            # Prepare embedding data for database
            for path in saved_file_paths:
                embedding_vector = ai_results.get(path, [])
                embedding_data[path] = embedding_vector
        
        # 2. CALL DATABASE UPDATE METHOD
        status, message, result = db.update_person_type(
            old_name=old_name,
            new_name=new_name,
            embedding_data=embedding_data if embedding_data else None,
            remove_image_ids=remove_image_ids
        )
        
        if not status:
            return jsonify({'status': 0, 'message': message})
        
        # 3. HANDLE FILESYSTEM OPERATIONS
        import shutil
        
        # 3a. Rename directory and files if needed
        if result.get('renamed') and result.get('file_rename_map'):
            old_dir = result['old_directory']
            new_dir = result['new_directory']
            file_rename_map = result['file_rename_map']
            
            try:
                # Create new directory
                os.makedirs(new_dir, exist_ok=True)
                logger.info(f"Created new directory: {new_dir}")
                
                # Copy and rename each file
                for old_path, new_path in file_rename_map.items():
                    if os.path.exists(old_path):
                        # Copy file to new location with new name
                        shutil.copy2(old_path, new_path)
                        logger.info(f"Renamed file: {old_path} -> {new_path}")
                    else:
                        logger.warning(f"File not found during rename: {old_path}")
                
                # Remove old directory after successful copy
                if os.path.exists(old_dir):
                    shutil.rmtree(old_dir)
                    logger.info(f"Removed old directory: {old_dir}")
                    
            except Exception as rename_error:
                logger.error(f"Failed to rename directory/files: {rename_error}")
                # Attempt cleanup of partially created new directory
                try:
                    if os.path.exists(new_dir) and not os.listdir(new_dir):
                        os.rmdir(new_dir)
                except:
                    pass
        
        # 3b. Delete specific image files if needed
        if result.get('removed_paths'):
            for img_path in result['removed_paths']:
                try:
                    if os.path.exists(img_path):
                        os.remove(img_path)
                        logger.info(f"Deleted file: {img_path}")
                except Exception as del_error:
                    logger.error(f"Failed to delete file {img_path}: {del_error}")
        
        return jsonify({
            'status': 1,
            'message': message,
            'result': {
                'renamed': result.get('renamed', False),
                'old_name': result.get('old_name'),
                'new_name': result.get('new_name'),
                'added_count': result.get('added_count', 0),
                'removed_count': result.get('removed_count', 0)
            }
        })
    
    except Exception as e:
        logger.exception("Error in update_person_type")
        return jsonify({'status': 0, 'message': 'Internal Server Error'})

    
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
        device_key = list(data.keys())[0]
        #logger.info(f"userSync - {device_key} is called")

        device_info = db.authorize_device(device_key)
        
        if not device_info:
            logger.warning(f"Unauthorized device: {device_key}")
            return jsonify({'type': 0}), 403

        timestamp = data[device_key]
        store_id = device_info['store_id']

        timestamp_dt = datetime.datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S.%f')
        flag, new_data, edit_data, deleted_ids = db.get_register_changes(timestamp_dt, store_id)
        #logger.info(f"userSync response: {flag, len(new_data), len(edit_data), len(deleted_ids)}") 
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

# Get footfall zones for a store (zones with behaviour_id = 1)
@app.route('/get_footfall_zones', methods=['GET'])
@token_required
def get_footfall_zones(credentials):
    """
    Get all footfall zones for a given store.
    Query parameters:
        - store_id (required): integer
        - camera_id (optional): integer
    
    Returns zones with behaviour_id = 1 (footfall zones)
    """
    try:
        store_id = request.args.get('store_id')
        camera_id = request.args.get('camera_id')
        
        # Validate store_id
        if not store_id:
            logger.warning('get_footfall_zones: store_id is required')
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        
        try:
            store_id = int(store_id)
        except (ValueError, TypeError):
            logger.warning(f'get_footfall_zones: Invalid store_id: {store_id}')
            return jsonify({'type': 0, 'msg': 'store_id must be an integer'}), 400
        
        # Convert camera_id to int if provided
        if camera_id:
            try:
                camera_id = int(camera_id)
            except (ValueError, TypeError):
                logger.warning(f'get_footfall_zones: Invalid camera_id: {camera_id}')
                return jsonify({'type': 0, 'msg': 'camera_id must be an integer'}), 400
        
        # Get footfall zones from database
        data = db.get_footfall_zones(store_id, camera_id)
        
        logger.info(f'Successfully retrieved {len(data)} footfall zones for store_id={store_id}')
        return jsonify({'data': data, 'type': 1}), 200
        
    except Exception as e:
        logger.exception(f'Error in get_footfall_zones: {str(e)}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

# Get dwell zones for a store (zones with behaviour_id = 2)
@app.route('/get_dwell_zone_category', methods=['GET'])
@token_required
def get_dwell_zone_category(credentials):
    """
    Get all dwell zones for a given store.
    Query parameters:
        - store_id (required): integer
        - camera_id (optional): integer
    
    Returns zones with behaviour_id = 2 (dwell zones)
    """
    try:
        store_id = request.args.get('store_id')
        camera_id = request.args.get('camera_id')
        
        # Validate store_id
        if not store_id:
            logger.warning('get_dwell_zone_category: store_id is required')
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        
        try:
            store_id = int(store_id)
        except (ValueError, TypeError):
            logger.warning(f'get_dwell_zone_category: Invalid store_id: {store_id}')
            return jsonify({'type': 0, 'msg': 'store_id must be an integer'}), 400
        
        # Convert camera_id to int if provided
        if camera_id:
            try:
                camera_id = int(camera_id)
            except (ValueError, TypeError):
                logger.warning(f'get_dwell_zone_category: Invalid camera_id: {camera_id}')
                return jsonify({'type': 0, 'msg': 'camera_id must be an integer'}), 400
        
        # Get dwell zones from database
        data = db.get_dwell_zones(store_id, camera_id)
        
        logger.info(f'Successfully retrieved {len(data)} dwell zones for store_id={store_id}')
        return jsonify({'data': data, 'type': 1}), 200
        
    except Exception as e:
        logger.exception(f'Error in get_dwell_zone_category: {str(e)}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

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
        # api_timestamp = time.time()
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
            metadata_json = record.get("metadata_json") or {}
            if isinstance(metadata_json, str):
                try:
                    metadata_json = json.loads(metadata_json)
                except Exception:
                    metadata_json = {}

            if main_config.employee_finding_flag and int(record.get("behaviour_id", 0)) in [6] and store_id in main_config.employee_finding_store_ids:
                metadata_json["processing_flag"] = 2

            ev_payload = {
                "zone_id": record.get("zone_id"),
                "camera_id": record.get("camera_id"),
                "behaviour_id": record.get("behaviour_id"),
                "track_id": record.get("track_id"),
                "event_type": record.get("behaviour_code"),
                "event_timestamp": record.get("event_timestamp"),
                "images": record.get("image_paths"),
                "metadata_json": metadata_json,
                "reference_no": record.get("reference_id"),
            }

            flag = db.add_event(store_id, ev_payload)
            if flag:
                added_keys.append(record.get("id"))
            
            if int(record.get("behaviour_id", 0)) == 1:
                age_gender_metadata = {
                    "age": None, 
                    "age_average": None, 
                    "gender": None, 
                    "processing_flag": 1, 
                    "bboxes": metadata_json.get("bboxes", [])
                }
                age_gender_payload = {
                    "zone_id": record.get("zone_id"),
                    "camera_id": record.get("camera_id"),
                    "behaviour_id": 5,
                    "track_id": record.get("track_id"),
                    "event_type": 'age_n_gender',
                    "event_timestamp": record.get("event_timestamp"),
                    "images": record.get("image_paths"),
                    "metadata_json": age_gender_metadata,
                    "reference_no": record.get("reference_id"),
                }
                db.add_event(store_id, age_gender_payload)

                person_classification_metadata = {
                    "person_type": None, 
                    "current_person_type": None, 
                    "current_person_distance": None, 
                    "staff_interaction_flag": False, 
                    "first_staff_interaction_timestamp": None, 
                    "staff_interaction_duration": 0, 
                    "processing_flag": 2, 
                    "bboxes": metadata_json.get("bboxes", [])
                }
                person_classification_payload = {
                    "zone_id": record.get("zone_id"),
                    "camera_id": record.get("camera_id"),
                    "behaviour_id": 6,
                    "track_id": record.get("track_id"),
                    "event_type": "person_classification",
                    "event_timestamp": record.get("event_timestamp"),
                    "images": record.get("image_paths"),
                    "metadata_json": person_classification_metadata,
                    "reference_no": record.get("reference_id"),
                }
                db.add_event(store_id, person_classification_payload)

        # logger.info(f"event_log_sync timetaken {time.time()-api_timestamp:.2f}s")

        if added_keys:
            return jsonify({'type': 1, 'keys': added_keys})
        return jsonify({'type': 0})
    except Exception as e:
        logger.exception(f"event_log_sync FAILED - {e}")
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
    except Exception as e:
        logger.exception(f"sync_images FAILED - {e}")
        return jsonify({'status': 0}), 500

@app.route('/footfall_zone_wise_analysis1', methods=['GET'])
@token_required
def footfall_zone_wise_analysis1(credentials):
    try:
        api_timestamp = time.time()
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except Exception:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # expected YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # expected YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except Exception:
            zone_id = 0
        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1

        # permission checks (keeps your original logic)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse from_date / to_date as DATE objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()
        # call DB helper and return response as-is
        result = db.footfall_zone_wise_analysis1(store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
                                                 unique_visitor_flag=unique_visitor_flag)

        logger.info(f"footfall_zone_wise_analysis1 timetaken {time.time()-api_timestamp:.2f}s")

        return jsonify(result)

    except Exception as e:
        logger.exception('Error in footfall_zone_wise_analysis1')
        return jsonify({'type': 0, 'msg': str(e)}), 500
    
@app.route('/getEntryExitCount', methods=['GET'])
@token_required
def getEntryExitCount(credentials):

    try:
        api_timestamp = time.time()
        
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1

        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        unique_visitor_flag = 0
        # call DB helper
        result = db.footfall_zone_summary(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
            unique_visitor_flag=unique_visitor_flag
        )
        
        logger.info(f"getEntryExitCount timetaken {time.time()-api_timestamp:.2f}s")
        
        return jsonify(result)

    except Exception as e:
        logger.exception('Error in footfall_zone_summary')
        return jsonify({'type': 0, 'msg': str(e)}), 500
    
    
@app.route('/getHourlyFootfall', methods=['GET'])
@token_required
def get_hourly_footfall(credentials):
    """
    Returns hourly gender-wise footfall for a given date, store and optional zone.
    - date (optional, YYYY-MM-DD). Defaults to today.
    - store_id (required)
    - zone_id (optional, default 0 = all zones)

    Uses:
      - behaviour_id == 1 (entry_exit) to identify reference_no of visitors (footfall)
      - behaviour_id == 5 (age/gender) to get gender info from event_metadata['gender']
        (assumes gender: 0 => Female, 1 => Male)
    Response format (example):
    {
      "Data": { "0": {"Female":0,"Male":0,"Total":0}, ..., "23": {...} },
      "first_entry_time": "09:13:34",
      "last_exit_time": "20:25:09",
      "type": 1
    }
    """
    api_timestamp = time.time()
    up_result = {"type": 1}
    try:
        date_str = request.args.get('date', None)
        store_id_raw = request.args.get('store_id')
        zone_id_raw = request.args.get('zone_id', '0')
        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1

        if not store_id_raw:
            up_result["type"] = 0
            up_result["msg"] = "store_id is required"
            return jsonify(up_result), 400

        try:
            store_id = int(store_id_raw)
        except Exception:
            up_result["type"] = 0
            up_result["msg"] = "invalid store_id"
            return jsonify(up_result), 400

        try:
            zone_id = int(zone_id_raw)
        except Exception:
            zone_id = 0

        # permission checks (same logic as your original code)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'})

            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'})

        # default date to today if not provided
        if not date_str:
            date_str = datetime.datetime.now().date().strftime('%Y-%m-%d')

        if date_str == '':
            up_result["type"] = 0
            return jsonify(up_result)

        data, first_entry_time, last_exit_time = db.footfall_hourly_count(date_str, store_id, zone_id, person_types=["other"],
                                                                          unique_visitor_flag=unique_visitor_flag)

        up_result["Data"] = data
        up_result["first_entry_time"] = first_entry_time
        up_result["last_exit_time"] = last_exit_time
        
        logger.info(f"getHourlyFootfall timetaken {time.time()-api_timestamp:.2f}s")
        
        return jsonify(up_result)

    except Exception as e:
        logger.exception("getHourlyfootfall FAILED")
        up_result["type"] = 0
        up_result["msg"] = str(e)
        return jsonify(up_result)


@app.route('/footfall_monthly_analysis', methods=['GET'])
@token_required
def footfall_monthly_analysis(credentials):
    """
    Returns daily visit counts for the month of the provided date.
    Query params:
      - store_id (required)
      - date (optional, YYYY-MM-DD) -> month to analyze, defaults to today
      - zone_id (optional, default 0 = all zones)

    Response:
      {
        "data": {
          "2025-10-16": 4,
          ...
        },
        "msg": "",
        "type": 1
      }
    """
    try:
        api_timestamp = time.time()
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        date_str = request.args.get('date', None)
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except Exception:
            zone_id = 0

        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1

        # permission checks (same as your existing pattern)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse date (YYYY-MM-DD) -> use its month
        if date_str:
            try:
                input_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid date format, expected YYYY-MM-DD'}), 400
        else:
            input_date = datetime.date.today()

        # call DB helper
        result = db.footfall_monthly_analysis(store_id=store_id, date=input_date, zone_id=zone_id, person_types=["other"],
                                              unique_visitor_flag=unique_visitor_flag)

        logger.info(f"footfall_monthly_analysis timetaken {time.time()-api_timestamp:.2f}s")

        return jsonify(result)

    except Exception as e:
        logger.exception('Error in footfall_monthly_analysis')
        return jsonify({'data': {}, 'msg': str(e), 'type': 0}), 500


@app.route('/footfall_weekly_analysis', methods=['GET'])
@token_required
def footfall_weekly_analysis(credentials):
    """
    Weekly footfall analysis for the week containing `date`.
    Query params:
      - store_id (required, int)
      - date (optional, YYYY-MM-DD) -> any date within the desired week; defaults to today
      - zone_id (optional, int, default 0 = all zones)

    Response:
    {
      "data": { "count": [...7 values...], "day": ["Sun",...,"Fri","Sat"] },
      "max_count_date": "<day_abbrev>",
      "msg": "",
      "type": 1
    }
    """
    try:
        api_timestamp = time.time()
        
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        date_str = request.args.get('date', None)
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except Exception:
            zone_id = 0

        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1

        # permission checks (same pattern as your other endpoints)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse input date (YYYY-MM-DD) or default to today
        if date_str:
            try:
                input_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid date format, expected YYYY-MM-DD'}), 400
        else:
            input_date = datetime.date.today()

        result = db.footfall_weekly_analysis(store_id=store_id, date=input_date, zone_id=zone_id, person_types=["other"],
                                             unique_visitor_flag=unique_visitor_flag)
        
        logger.info(f"footfall_weekly_analysis timetaken {time.time()-api_timestamp:.2f}s")
        
        return jsonify(result)

    except Exception as e:
        logger.exception('Error in footfall_weekly_analysis')
        return jsonify({'data': {'count': [], 'day': [], 'dates': []}, 'max_count_date': '', 'msg': str(e), 'type': 0}), 500


@app.route('/getDemographics', methods=['GET'])
@token_required
def age_gender_distribution(credentials):
    """
    Returns age-group and gender distribution for visitors.
    Query params:
      - store_id (required, int)
      - from_date (optional, YYYY-MM-DD) - compares DATE portion of Events.event_date
      - to_date   (optional, YYYY-MM-DD)
      - zone_id   (optional, int, default 0 = all zones)

    Notes:
      - We consider behaviour_id == 5 (age/gender) events for counting.
      - Only counts reference_no values that also have a behaviour_id == 1 record in the same date range
        (i.e., ensure the person is a valid footfall reference).
      - Age is read from event_metadata['age'] (fallback to 'age_average').
      - Gender is read from event_metadata['gender'] where 0 => Female, 1 => Male.
      - Age buckets:
          Child: 0-12
          Teen: 13-19
          Young Adult: 20-24
          Adult: 25-44
          Middle Aged: 45-64
          Senior: 65+
    Response format:
      {
        "Data": {
          "age": { "<Bucket>": {"Female":int,"Male":int,"Total":int}, ... },
          "gender": { "Female": int, "Male": int }
        },
        "type": 1
      }
    """
    try:
        api_timestamp = time.time()
        
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')
        to_date_arg = request.args.get('to_date')
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except Exception:
            zone_id = 0

        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1

        # permission checks (same pattern as your other endpoints)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')
        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse from_date / to_date as date objects (compare by DATE portion)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        result = db.age_gender_distribution(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
            unique_visitor_flag=unique_visitor_flag
        )
        
        logger.info(f"getDemographics timetaken {time.time()-api_timestamp:.2f}s")
        
        return jsonify(result)

    except Exception as e:
        logger.exception('Error in age_gender_distribution')
        return jsonify({'Data': {'age': {}, 'gender': {'Female': 0, 'Male': 0}}, 'type': 0, 'msg': str(e)}), 500

@app.route('/raw_logs_footfall_zone', methods=['GET'])
@token_required
def footfall_logs(credentials):
    try:
        api_timestamp = time.time()
        store_id_raw = request.args.get('store_id', '0')
        try:
            store_id = int(store_id_raw)
        except Exception:
            return jsonify({'type': 0, 'msg': 'Invalid store_id'}), 400
        if store_id == 0:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400

        from_date_arg = request.args.get('from_date', None)
        to_date_arg = request.args.get('to_date', None)
        page_no = int(request.args.get('page_no', 1))
        page_limit = int(request.args.get('page_limit', 10))
        unique_visitor_flag = int(request.args.get("unique_visitor_flag", 0)) # either 0 or 1
        direction = request.args.get("direction", None)   # Entry / Exit
        zone_id = request.args.get("zone_id", None)
        show_employee = request.args.get("show_employee", "yes")
        if zone_id:
            try:
                zone_id = int(zone_id)
            except:
                return jsonify({'type': 0, 'msg': 'Invalid zone_id'}), 400
            

        # permission checks
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')
        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse date filters
        from_date = None
        to_date = None
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.datetime.now().date()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                    return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.datetime.now().date()

        result = db.footfall_logs(store_id, from_date, to_date, page_no, page_limit, unique_visitor_flag=unique_visitor_flag, direction=direction, zone_id=zone_id, show_employee=show_employee) #person_types=["other"]

        logger.info(f"raw_logs_footfall_zone timetaken {time.time()-api_timestamp:.2f}s")

        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in footfall_logs-{e}')
        return jsonify({'count': 0, 'data': [], 'type': 0, 'msg': str(e)}), 500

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

    # flag, zone_details = db.dwell_zone_details(store_id, dwell_zone_category_id)
    zone_details = []
    data = db.average_dwellzone_chart(store_id, from_date, to_date, zone_details, zone_id)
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

    # flag, zone_details = db.dwell_zone_details(store_id, dwell_zone_category_id)
    zone_details = []
    average_dwell_time_data, total_dwell_time, total_visitors, peak_hour_data, average_dwell_time_data_zone, growth_percentage = db.dwell_zone_cards(store_id, from_date, to_date, zone_details, zone_id)
    return jsonify({'average_dwell_time_data':average_dwell_time_data, 'total_dwell_time':total_dwell_time,
        'total_visitors':total_visitors, 'peak_hour_data':peak_hour_data,
        'average_dwell_time_data_zone':average_dwell_time_data_zone,
        'growth_percentage':growth_percentage,
        'type':1,
        })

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

    # flag, zone_details = db.dwell_zone_details(store_id, dwell_zone_category_id)
    zone_details = []
    data = db.dwellzone_customer_hr_count_graph(store_id, from_date, to_date, zone_details, zone_id)
    return jsonify({'type':1, 'data':data})

@app.route('/raw_logs_dwell_zone', methods=['GET'])
@token_required
def raw_logs_dwell_zone(credentials):
    store_id = int(request.args.get('store_id', 0))
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    page_no = int(request.args.get('page_no', 1))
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


    count, data = db.raw_logs_dwell_zone_with_emotion_data(page_no, page_limit, store_id, from_date, to_date, dwell_zone_category_id)
    return jsonify({'type':1, 'data':data, 'count':count})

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

    store_id = int(data['store_id'])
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
    with_open_feedbacks = int(request.args.get('with_open_feedbacks', 0))
    if with_open_feedbacks:
        with_open_feedbacks = True
    else:
        with_open_feedbacks = False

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

    data = db.get_feedback_cards_1(store_id, from_date, to_date, with_open_feedbacks)
    return jsonify(data)

@app.route('/get_feedback_graphs_1', methods=['GET'])
@token_required
def get_feedback_graphs_1(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))
    with_open_feedbacks = int(request.args.get('with_open_feedbacks', 0))
    if with_open_feedbacks:
        with_open_feedbacks = True
    else:
        with_open_feedbacks = False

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

    data = db.get_feedback_graphs_1(store_id, from_date, to_date, with_open_feedbacks)
    return jsonify(data)

@app.route('/get_feedback_charts_1', methods=['GET'])
@token_required
def get_feedback_charts_1(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))
    with_open_feedbacks = int(request.args.get('with_open_feedbacks', 0))
    if with_open_feedbacks:
        with_open_feedbacks = True
    else:
        with_open_feedbacks = False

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

    data = db.get_feedback_charts_1(store_id, from_date, to_date, with_open_feedbacks)
    return jsonify(data)

@app.route('/get_all_feedbacks', methods=['GET'])
@token_required
def get_all_feedbacks(credentials):
    from_date = request.args.get('from_date', None)
    to_date = request.args.get('to_date', None)
    store_id = int(request.args.get('store_id'))
    with_open_feedbacks = int(request.args.get('with_open_feedbacks', 0))
    if with_open_feedbacks:
        with_open_feedbacks = True
    else:
        with_open_feedbacks = False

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

    data = db.get_all_feedbacks(store_id, from_date, to_date, with_open_feedbacks)
    # print('data', data)

    return jsonify(data)

def get_embeddings_person_types(image_folder):
    data = {}
    try:
        for filename in os.listdir(image_folder):
            logger.info(f"processing - {os.path.join(image_folder, filename)}")
            img = cv2.imread(os.path.join(image_folder, filename))
            persons = torchreid_obj.crop_persons_from_image(img)
            if len(persons) > 1 or len(persons) == 0:
                logger.info(f"More than one person or no person detected in the image - {len(persons)}")
            else:
                # cv2.imwrite('cropped_person.jpg', persons[0])
                embeddings = torchreid_obj.get_embeddings(persons[0])
                if embeddings is not None:
                    data[os.path.join(image_folder, filename)] = embeddings[0].tolist()
                else:
                    logger.info(f"No embeddings found - {os.path.join(image_folder, filename)}")

        return data
    except Exception as e:
        # print('err', e)
        logger.exception(f"get_embeddings error: {os.path.join(image_folder, filename)} - {e}")
        return data

def extract_first_curly_text(text):
    try:
        match = re.search(r"\{[^}]*\}", text)
        return match.group(0) if match else None
    except Exception as e:
        logger.info(f"llm re output 1 - {e}")
        return text

@app.route('/add_open_feedbacks', methods=['POST'])
@token_required
def add_open_feedbacks(credentials):
    try:
        logger.info(f"add_open_feedbacks - start")
        data = request.get_json()
        '''
        {
            "store_id": 1,
            "feedback": "...",
        }
        '''
        store_id = int(data['store_id'])
        feedback_data = data['feedback']
        logger.info(f"LLM feedback_data: {feedback_data} - {type(store_id), store_id}")

        if not feedback_data or feedback_data.strip() == '':
            return jsonify({'type':0, 'msg':'Feedback text is empty'})

        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        # print('?', user_organization_id, '-', user_store_permission)
        logger.info(f"add_open_feedbacks - t0")

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        logger.info(f"add_open_feedbacks - t1")

        pre_defined_feedbacks = db.get_feedback_questions()
        logger.info(f"add_open_feedbacks - t2")

        if pre_defined_feedbacks:
            logger.info(f"using pre_defined_feedbacks")
            payload = {
            "model": "llama3.1:8b",
            "messages": [
                {
                "role": "system",
                "content": """You are the text sentiment prediction and summary expert for the customer feedbacks. Your task is to provide the summary for the given text, 
                    and also provide the sentiment analysis as star rating out of 5 stars[from 1 to 5],
                    Where 1 is very dissatisfied, 2 is dissatisfied, 3 is neutral, 4 is satisfied, and 5 is very satisfied. STRICTLY the rating should be 1 to 5, no other numbers like 0.

                    and also, there are pre-defined feedbacks which are in the structure of key-value pairs,
                        where each feedbacks are defined as star-ratings and in each star-ratings, number of feedbacks are defined with feedback_id.
                    the structure of pre-defined-feedbacks are {rating_id :{feedback_id:feedback_text, feedback_id:feedback_text , ..}, rating_id :{feedback_id:feedback_text, feedback_id:feedback_text , ..}, ...}.
                    So, the given pre-defined-feedbacks are : ** """ + str(pre_defined_feedbacks) + """ ** 

                    Match the given text with these <pre_defined_feedback> by the *meaning* of the text and *meaning* of the feedbacks mentioned in <pre_defined_feedback>.
                    Or mathc the given text with the words defined in <pre_defined_feedback>.

                    If the given text is matched with multiple <pre_defined_feedback> then retrun all the <pre_defined_feedback_ids>.

                    If the given text is matched with any of these pre-defined feedbacks, then
                        return the output ONLY in this format of key-value pair: ***{'summary': <summary_text>, 'sentiment': <number_of_stars>, 'pre_defined_feedback_ids': <feedback_id>}***.
                    
                    If the given text is not matched with any of these pre-defined feedbacks, then
                        return the output ONLY in this format- of key-value pair: ***{'summary': <summary_text>, 'sentiment': <number_of_stars>, 'pre_defined_feedback_ids': None}***.

                    for matching the given text with the pre-defined feedbacks, use the method which provides good accuracy.
                    If the given text is matched with more than one pre-defined feedbacks, then provide the pre_defined_feedback_ids as comma separated value.

                    IF there are multiple pre_defined_feedback_ids are predicted, get its star rating and give the average only the star-rating for the corresponding pre_defined_feedback_ids and proved in integer.

                    ***dont include any *special characters outside the output format* of key-value pair and in the response dont include any other text informations, 
                    provide the output only in the key-value pair which is defined in the above line. And dont give any Notes or whatsoever none other than the
                    output format. Eventhogh if the given feedback is not mathced with pre_defined_feedback, then also give it in the defined output format***

                    ***STRICTLY GIVE THE RESPONSE IN THE DEFINED FORMAT ONLY WHAT EVER THE OUTPUT RESPONSE IS - NO OTHER DETAILS ARE NEEDED***
                    """
                },
                {
                "role": "user",
                "content": "*** "+ feedback_data + " ***"
                }
            ],
            "stream": False
            }


        else:
            logger.info(f"not using pre_defined_feedbacks")
            payload = {
            "model": "llama3.1:8b",
            "messages": [
                {
                "role": "system",
                "content": """You are the text sentiment prediction and summary expert. Your task is to provide the summary for the given text, 
                    and also provide the sentiment analysis as star rating out of 5 stars[from 1 to 5],
                    Where 1 is very dissatisfied, 2 is dissatisfied, 3 is neutral, 4 is satisfied, and 5 is very satisfied.
                    Format the output as: {'summary': <summary_text>, 'sentiment': <number_of_stars>}.
                    """
                },
                {
                "role": "user",
                "content": "*** "+ feedback_data + " ***"
                }
            ],
            "stream": False
            }

        feedback_summary, feedback_sentiment = None, None
        pre_defined_feedback_ids = ''

        try:
            start_t = time.time()
            r = requests.post(LLM_API_URL, json=payload, verify=False, timeout=360)
            logger.info(f"add_open_feedbacks - {time.time()-start_t} sec")
            r.raise_for_status()
            if r.status_code == requests.codes.ok:
                r_data = r.json()
                
                output = r_data['choices'][0]['message']['content']
                logger.info(f"LLM output: {output}")
                output = extract_first_curly_text(output)
                logger.info(f"LLM output with re: {output}")

                output = eval(output)
                if 'summary' in output:
                    feedback_summary = output['summary']

                if 'sentiment' in output:
                    feedback_sentiment = output['sentiment']

                if pre_defined_feedbacks:
                    pre_defined_feedback_ids = output['pre_defined_feedback_ids']

        except Exception as e:
            logger.exception(f"add_open_feedbacks llm error: {e}")

        feedback_id = None

        if feedback_sentiment and feedback_summary:
            feedback_id = db.add_open_feedbacks(store_id, feedback_data, feedback_summary, feedback_sentiment, pre_defined_feedback_ids)
        else:
            logger.info(f"add_open_feedbacks - {type(feedback_sentiment), type(feedback_summary)}, {feedback_sentiment, feedback_summary}")
        if feedback_id:
            logger.info(f"add_open_feedbacks - feedback saved in db - {feedback_id}")

            return jsonify({'type':1, 'feedback_id': feedback_id})
        else:
            return jsonify({'type':0, 'msg': 'Feedbacks is not saved'})

    except Exception as e1:
        logger.info(f"add_open_feedbacks - e1")
        logger.info(f"add_open_feedbacks - {e1}")
        return jsonify({'type':0, 'msg': 'Feedbacks is not Saved'})

@app.route('/add_open_feedbacks_with_audio', methods=['POST'])
@token_required
def add_open_feedbacks_with_audio(credentials):
    try:
        logger.info(f"add_open_feedbacks_with_audio - start")
        # Change to handle form data for file upload
        store_id = int(request.form.get('store_id'))
        feedback_data = request.form.get('feedback')
        audio_file = request.files.get('audio')
        logger.info(f"LLM feedback_data: {feedback_data} - {type(store_id), store_id}")

        # if not feedback_data or feedback_data.strip() == '':
        #     return jsonify({'type':0, 'msg':'Feedback text is empty'})

        # Handle audio file
        audio_path = None
        if audio_file:
            os.makedirs('./data/feedbacks_audio', exist_ok=True)
            filename = f"{store_id}_{int(time.time())}_{audio_file.filename}"
            audio_path = os.path.join('./data/feedbacks_audio', filename)
            audio_file.save(audio_path)
            logger.info(f"Audio file saved: {audio_path}")

        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']
        # print('?', user_organization_id, '-', user_store_permission)
        logger.info(f"add_open_feedbacks_with_audio - t0")

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})
            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        feedback_id = db.add_open_feedbacks_with_audio(store_id, feedback_data, filename)
        if feedback_id:
            return jsonify({'type':1, 'feedback_id': feedback_id})
        else:
            return jsonify({'type':0, 'msg': 'Feedbacks is not saved'})

    except Exception as e1:
        logger.info(f"add_open_feedbacks_with_audio error - {e1}")
        return jsonify({'type':0, 'msg': 'Feedbacks is not Saved'})

@app.route('/get_open_feedbacks', methods=['GET'])
@token_required
def get_open_feedbacks(credentials):
    store_id = int(request.args.get('store_id'))
    page_no = int(request.values.get('page_no', 0))
    page_limit = int(request.values.get('page_limit', 10))
    rating = int(request.values.get('rating', 0))

    #!user_organization_id, user_store_permission = db.check_user_permission(credentials['user_id'], store_id)
    user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

    if user_organization_id != None:
        if user_store_permission:
            user_stores = list(user_store_permission.keys())
            if store_id not in user_stores:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

        else:
            return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

    data = db.get_open_feedbacks(store_id, page_no, page_limit, rating)
    return jsonify(data)

def generate_camera_alert_html(camera_name, store_name, camera_status, offline_timestamp_str, online_timestamp_str=None, duration=None):
    if camera_status:  # True = Online
        status_color = "#27ae60"
        status_text = "🟢 Camera Back Online"
        status_row = f"""
            <tr style="background:#f9f9f9;">
                <td style="padding:8px;"><b>Offline At</b></td>
                <td style="padding:8px;">{offline_timestamp_str}</td>
            </tr>
            <tr>
                <td style="padding:8px;"><b>Online At</b></td>
                <td style="padding:8px;">{online_timestamp_str}</td>
            </tr>
            <tr style="background:#f9f9f9;">
                <td style="padding:8px;"><b>Total Downtime</b></td>
                <td style="padding:8px;">{duration}</td>
            </tr>
        """
    else:  # False = Offline
        status_color = "#e74c3c"
        status_text = "🔴 Camera Offline"
        status_row = f"""
            <tr style="background:#f9f9f9;">
                <td style="padding:8px;"><b>Offline At</b></td>
                <td style="padding:8px;">{offline_timestamp_str}</td>
            </tr>
        """

    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; background-color:#f4f4f4; padding:20px;">
        <div style="max-width:600px;margin:auto;background:white;border-radius:8px;padding:20px;box-shadow:0 0 10px rgba(0,0,0,0.1);">
            <div style="text-align:center;border-bottom:2px solid #eee;padding-bottom:10px;margin-bottom:20px;">
                <h2 style="color:#2c3e50;">Mialo AI</h2>
                <p style="color:#888;">Camera Monitoring Alert</p>
            </div>
            <h3 style="color:{status_color};">{status_text}</h3>
            <table style="width:100%;border-collapse:collapse;">
                <tr>
                    <td style="padding:8px;"><b>Camera Name</b></td>
                    <td style="padding:8px;">{camera_name}</td>
                </tr>
                <tr style="background:#f9f9f9;">
                    <td style="padding:8px;"><b>Store Name</b></td>
                    <td style="padding:8px;">{store_name}</td>
                </tr>
                {status_row}
            </table>
            <div style="margin-top:30px;font-size:12px;color:#777;text-align:center;border-top:1px solid #eee;padding-top:10px;">
                This alert was generated automatically by <b>Mialo AI Monitoring System</b>.
            </div>
        </div>
    </body>
    </html>
    """
    return html_body

def format_duration(seconds: float) -> str:
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60

    if h > 0:
        return f"{h}h {m:02}m {s:02}s"
    elif m > 0:
        return f"{m}m {s:02}s"
    else:
        return f"{s}s"
    
@app.route("/sync_camera_status", methods=["POST"])
def sync_camera_status():
    try:
        flag = 0
        data = request.get_json(force=True)
        # sample request json - 
        # {'device_key':config.DEVICE_KEY, 'store_key':config.STORE_KEY, 
        #              'camera_id':camera_id, 'camera_status':camera_status, 'offline_timestamp':offline_timestamp_str,      
        #             'online_timestamp':online_timestamp_str, 'duration':duration,
        # }

        # handle double-encoded JSON string
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except Exception:
                return jsonify({'type': 0}), 400

        logger.info(f"data - {data}")
        device_key = data["device_key"]
        if not device_key:
            return jsonify({'type': 0}), 400
        
        store_key = data["store_key"]
        if not store_key:
            return jsonify({'type': 0}), 400

        device_info = db.authorize_device(device_key)
        if not device_info:
            logger.warning(f"Unauthorized device: {device_key}")
            return jsonify({'type': 0}), 403

        store_id = device_info['store_id']
        camera_id = data["camera_id"]
        offline_timestamp = dateutil_parse(data["offline_timestamp"]) if data["offline_timestamp"] else None
        online_timestamp = dateutil_parse(data["online_timestamp"]) if data["online_timestamp"] else None
        duration = data["duration"]
        camera_status = data["camera_status"]

        camera_log_id = db.add_camera_log(camera_id, store_id, offline_timestamp, online_timestamp, duration, camera_status)
        
        camera_data = db.get_camera(camera_id)
        if camera_data:
            camera_name = camera_data.name
        else:
            camera_name = camera_id

        store_data = db.get_store(store_id)
        if store_data:
            store_name = store_data.name
        else:
            store_name = store_id

        offline_timestamp_str = offline_timestamp.strftime("%Y-%m-%d %H:%M:%S") if offline_timestamp else None
        online_timestamp_str = online_timestamp.strftime("%Y-%m-%d %H:%M:%S") if online_timestamp else None

        if main_config.email_notification:
            duration_str = None
            if duration:
                duration_str = format_duration(duration)
            
            html_body = generate_camera_alert_html(camera_name, store_name, camera_status, offline_timestamp_str, online_timestamp_str, duration_str)
            subject = "Camera Status"
            email_flag = notify.send_email(subject, main_config.email_receivers, html_body)
            logger.info(f"Camera Eamil alert - send - {email_flag}")
            
        flag = 1

    except Exception as e:
        logger.info(f"sync_camera_status error - {e}")

    finally:
        return jsonify({'type': flag}), 200


@app.route('/download_report', methods=['GET'])
def download_report():
    try:
        filename = request.args.get('filename')
 
        if not filename:
            return jsonify({'type': 0, 'msg': 'filename is required'}), 400
 
        reports_dir = os.path.join('data', 'report')
 
        file_path = os.path.join(reports_dir, filename)
 
        if not os.path.exists(file_path):
            return jsonify({'type': 0, 'msg': 'File not found'}), 404
 
        return send_from_directory(
            directory=reports_dir,
            path=filename,
            as_attachment=True
        )
 
    except Exception as e:
        return jsonify({'type': 0, 'msg': str(e)}), 500


@app.route("/get_camera_current_status", methods=["GET"])
@token_required
def get_camera_current_status(credentials):
    try:
        store_id = request.args.get("store_id")

        if not store_id:
            return jsonify({"type": 0, "msg": "store_id is required"}), 400

        store_id = int(store_id)
        
        user_organization_id, user_store_permission = credentials['user_organization_id'], credentials['user_store_permission']

        if user_organization_id != None:
            if user_store_permission:
                user_stores = list(user_store_permission.keys())
                if store_id not in user_stores:
                    return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store'})

            else:
                return jsonify({'type':0, 'msg':'User doesnot have Permission to the Store1'})

        output = db.get_camera_current_status_by_store_id(store_id)

        if output:
            return jsonify({"type": 1, "data": output})

        return jsonify({"type": 0, "msg": "No cameras found"})

    except Exception as e:
        logger.exception(f"get_camera_current_status error - {e}")
        return jsonify({"type": 0, "msg": "Internal server error"}), 500



@app.route('/footfall_report', methods=['GET'])
@token_required
def footfall_report(credentials):
    try:
        # Get store_id
        store_id_raw = request.args.get('store_id', '0')
        try:
            store_id = int(store_id_raw)
        except Exception:
            return jsonify({'type': 0, 'msg': 'Invalid store_id'}), 400

        if store_id == 0:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400

        # Date filters
        from_date_arg = request.args.get('from_date')
        to_date_arg = request.args.get('to_date')

        from_date = None
        to_date = None
        if not from_date_arg or not to_date_arg:
            return jsonify({
                'type': 0,
                'msg': 'from_date and to_date are required'
                }), 400

        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format (YYYY-MM-DD)'}), 400

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format (YYYY-MM-DD)'}), 400

        if from_date > to_date:
            return jsonify({
                'type': 0,
                'msg': 'from_date cannot be greater than to_date'
            }), 400
        
        zone_id_raw = request.args.get('zone_id')  

        zone_id = None

        if zone_id_raw is not None:
            try:
                zone_id = int(zone_id_raw)
            except:
                return jsonify({'type': 0, 'msg': 'Invalid zone_id'}), 400
        # Permission checks
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User does not have permission to the store'}), 403

            allowed_store_ids = list(user_store_permission.keys())

            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User does not have permission to this store'}), 403

            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User does not have Analytics access'}), 403


        # Generate report
        result = db.generate_footfall_report(store_id, from_date, to_date,zone_id)

        if not result:
            return jsonify({
                'type': 0,
                'msg': 'No data or internal error occurred'
            }), 500

        # Handle failure case
        if not result.get("status"):
            return jsonify({
                'type': 0,
                'msg': result.get("message", "Failed to generate report"),
                'data': result.get("data", []),
                'total_records': result.get("total_records", 0)
            }), 200 
        file_path = result.get("file_path")

        if not file_path:
            return jsonify({'type': 0, 'msg': 'File not generated'}), 500

        filename = os.path.basename(file_path)

        return jsonify({
            'type': 1,
            'msg': 'Report generated successfully',
            'file_path': filename
        })

    except Exception as e:
        logger.exception(f'Error in footfall_report API: {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500



@app.route('/dwell_zone_report', methods=['GET'])
@token_required
def dwell_zone_report(credentials):
    try:
        # Get store_id
        store_id_raw = request.args.get('store_id', '0')
        dwell_zone_category_id = request.args.get('dwell_zone_category_id', '0')
        try:
            store_id = int(store_id_raw)

        except Exception:
            return jsonify({'type': 0, 'msg': 'Invalid store_id'}), 400

        if store_id == 0:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400


        try:
            dwell_zone_category_id=int(dwell_zone_category_id)
        except Exception:
            return jsonify({'type': 0, 'msg': 'Invalid dwell_zone_categoryid'}),400
        
        if dwell_zone_category_id == 0:
            return jsonify({'type': 0, 'msg': 'Invalid dwell_zone_categoryid'}),400
        
        # Date filters
        from_date_arg = request.args.get('from_date')
        to_date_arg = request.args.get('to_date')
        if not from_date_arg or not to_date_arg:
            return jsonify({
                    'type': 0,
                    'msg': 'from_date and to_date are required'
                    }), 400

        from_date = None
        to_date = None

        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format (YYYY-MM-DD)'}), 400

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format (YYYY-MM-DD)'}), 400

        if from_date > to_date:
            return jsonify({
                'type': 0,
                'msg': 'from_date cannot be greater than to_date'
            }), 400
        
        # Permission checks
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User does not have permission to the store'}), 403

            allowed_store_ids = list(user_store_permission.keys())

            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User does not have permission to this store'}), 403

            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User does not have Analytics access'}), 403


        # Generate report
        result = db.generate_dwell_zone_report(store_id, from_date, to_date,dwell_zone_category_id)

        if not result:
            return jsonify({
                'type': 0,
                'msg': 'No data or internal error occurred'
            }), 500

        # Handle failure case
        if not result.get("status"):
            return jsonify({
                'type': 0,
                'msg': result.get("message", "Failed to generate report"),
                'data': result.get("data", []),
                'total_records': result.get("total_records", 0)
            }), 200 
        file_path = result.get("file_path")

        if not file_path:
            return jsonify({'type': 0, 'msg': 'File not generated'}), 500

        filename = os.path.basename(file_path)

        return jsonify({
            'type': 1,
            'msg': 'Dwell_zone report generated successfully',
            'file': filename
        })

    except Exception as e:
        logger.exception('Error in dwell_zone_report API')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_current_timestamp", methods=['GET'])
def get_current_timestamp():
	# print('get_current_timestamp')
	return jsonify({'timestamp':datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})

@app.route("/getOrganization", methods=['GET'])
def get_organizations():
    # get_organization_id_by_role_id
    data = db.get_organizations()
    return jsonify({'data': data})

@app.route("/get_staff_interaction_counts", methods=['GET'])
@token_required
def get_staff_interaction_counts(credentials):
    try:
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

        flag, with_interaction_count, without_interaction_count = db.get_staff_interaction_counts(store_id, from_date, to_date, zone_id, person_types=["other"])
        if flag:
            return jsonify({'type':1, 'with_interaction_count':with_interaction_count,
                            'without_interaction_count':without_interaction_count})
        else:
            return jsonify({'type':0, 'with_interaction_count':with_interaction_count,
                            'without_interaction_count':without_interaction_count})

    except Exception as e:
        logger.exception(f"error in get_staff_interaction_counts - {e}")
        return jsonify({'type':0, 'with_interaction_count':0,
                        'without_interaction_count':0, 'msg':'not successfull'})

@app.route("/get_shoppers_journey", methods=['GET'])
@token_required
def get_shoppers_journey(credentials):
    try:
        store_id = int(request.args.get('store_id'))
        date_str = request.args.get('date', None)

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

        if date_str:
            target_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
        else:
            target_date = datetime.datetime.now().date().strftime('%Y-%m-%d')

        data = db.get_shoppers_journey(store_id, target_date, person_types=["other"], check_zone_id=9)
        return jsonify(data)

    except Exception as e:
        logger.exception(f"error in get_staff_interaction_counts - {e}")

@app.route("/get_shoe_trials_cards", methods=['GET'])
@token_required
def get_shoe_trials_cards(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, result = db.get_shoe_trials_cards(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )
        if flag:
            result['type'] = 1
        else:
            result['type'] = 0
        
        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_shoe_trials_cards - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_shoe_trial_charts", methods=['GET'])
@token_required
def get_shoe_trial_charts(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, result = db.get_shoe_trial_charts(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )

        if flag:
            result['type'] = 1
        else:
            result['type'] = 0

        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_shoe_trial_charts - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_shoe_trial_graphs", methods=['GET'])
@token_required
def get_shoe_trial_graphs(credentials):
    try:
        flag = False
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, result = db.get_shoe_trial_graphs(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )
        
        if flag:
            result['type'] = 1
        else:
            result['type'] = 0
        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_shoe_trial_graphs - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_shoe_trial_raw_logs", methods=['GET'])
@token_required
def get_shoe_trial_raw_logs(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        page_no = int(request.args.get('page_no', 1))
        page_limit = int(request.args.get('page_limit', 10))

        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, data, total_counts = db.get_shoe_trial_raw_logs(page_no, page_limit,
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )

        if flag:
            result = {'type': 1, "data": data, "count": total_counts}
        else:
            result = {'type': 0, "data": data, "count": total_counts}

        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_shoe_trial_raw_logsmial - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_billing_counter_cards", methods=['GET'])
@token_required
def get_billing_counter_cards(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, result = db.get_billing_counter_cards(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )

        if flag:
           result['type'] = 1
        else:
            result['type'] = 0
             
        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_shoe_trial_graphs - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_billing_counter_graph_n_chart", methods=['GET'])
@token_required
def get_billing_counter_graph_n_chart(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
        
        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, result = db.get_billing_counter_graph_n_chart(
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )
        
        if flag:
           result['type'] = 1
        else:
            result['type'] = 0
             
        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_billing_counter_graph_n_chart - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_shoe_trial_zones", methods=['GET'])
@token_required
def get_shoe_trial_zones(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        result = db.get_zones_by_store_id_n_behaviour_id(
            store_id=store_id, behaviour_id=8,
        )

        return jsonify({'type': 1, 'data': result})

    except Exception as e:
        logger.exception(f'Error in get_shoe_trial_zones - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

@app.route("/get_billing_counter_raw_logs", methods=['GET'])
@token_required
def get_billing_counter_raw_logs(credentials):
    try:
        store_id_raw = request.args.get('store_id')
        if not store_id_raw:
            return jsonify({'type': 0, 'msg': 'store_id is required'}), 400
        try:
            store_id = int(store_id_raw)
        except ValueError:
            return jsonify({'type': 0, 'msg': 'invalid store_id'}), 400

        from_date_arg = request.args.get('from_date')  # YYYY-MM-DD or None
        to_date_arg = request.args.get('to_date')      # YYYY-MM-DD or None
        zone_id_raw = request.args.get('zone_id', '0')
        try:
            zone_id = int(zone_id_raw)
        except ValueError:
            zone_id = 0
            
        page_no = int(request.args.get('page_no', 1))
        page_limit = int(request.args.get('page_limit', 10))

        # permissions (keeps original behaviour)
        user_organization_id = credentials.get('user_organization_id')
        user_store_permission = credentials.get('user_store_permission')

        if user_organization_id is not None:
            if not user_store_permission:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store1'}), 403
            allowed_store_ids = list(user_store_permission.keys())
            if store_id not in allowed_store_ids:
                return jsonify({'type': 0, 'msg': 'User doesnot have Permission to the Store'}), 403
            if not credentials.get('access_level_data', {}).get('Analytics'):
                return jsonify({'type': 0, 'msg': 'User doesnot have Access'}), 403

        # parse dates as date objects (no time appended)
        if from_date_arg:
            try:
                from_date = datetime.datetime.strptime(from_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid from_date format, expected YYYY-MM-DD'}), 400
        else:
            from_date = datetime.date.today()

        if to_date_arg:
            try:
                to_date = datetime.datetime.strptime(to_date_arg, '%Y-%m-%d').date()
            except Exception:
                return jsonify({'type': 0, 'msg': 'Invalid to_date format, expected YYYY-MM-DD'}), 400
        else:
            to_date = datetime.date.today()

        flag, data, total_logs = db.get_billing_counter_raw_logs(page_no, page_limit,
            store_id=store_id, from_date=from_date, to_date=to_date, zone_id=zone_id, person_types=["other"],
        )
        
        result = {"data": data, "total_logs": total_logs}
        
        if flag:
           result['type'] = 1
        else:
            result['type'] = 0
             
        return jsonify(result)

    except Exception as e:
        logger.exception(f'Error in get_billing_counter_graph_n_chart - {e}')
        return jsonify({'type': 0, 'msg': str(e)}), 500

 
#addressed the review comments

if __name__ == '__main__':
    data = get_embeddings_person_types('tom')
    print(data)