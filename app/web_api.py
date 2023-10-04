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
            data = jwt.decode(token, app.config['SECRET_KEY'])
            # current_user = User.query.filter_by(public_id=data['public_id']).first()
            credentials = {'user_id': data['user_id']}
        except:
            traceback.print_exc()
            return jsonify({'message': 'Token is invalid!'}), 401

        return f(credentials, *args, **kwargs)

    return decorated


@app.route('/dwell_zone_log_sync', methods=['POST'])
def dwell_zone_log_sync():
    try:
        data = request.get_json()
        data = json.loads(data)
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
                                          value['timestamp'],)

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
def get_store():
    try:
        organization_id = request.args.get('organization_id')
        up_result = {"status":1}
        if organization_id==0:
            organization_id = 1
        data = db.get_store_details(organization_id)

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
    
@app.route('/getEntryExitCount',methods = ['GET'])
def get_entry_exit_count():
    try:
        store_id = request.args.get('store_id')
        up_result = {"status":1}

        entry_count,occupied_count = db.get_entry_occupancy_count(store_id)

        up_result['Entry_count'] = entry_count
        up_result['Total_occupied'] = occupied_count
        return jsonify(up_result)

    except Exception as e:
        logger.exception(f"getEntryExitCount FAILED {e}")
        up_result["status"] = 0
        return jsonify(up_result)

@app.route('/getHourlyFootfall',methods = ['GET'])
def get_hourly_footfall():
    try:
        date = request.args.get('date')
        store_id = request.args.get('store_id')
        up_result = {"status":1}
        
        if date == '':
            up_result["status"] = 0
            return jsonify(up_result)
        
        data,first_entry_time,last_exit_time = db.footfall_hourly_count(date,store_id)

        up_result["Data"] = data
        up_result["first_entry_time"] = first_entry_time
        up_result["last_exit_time"] = last_exit_time
        return jsonify(up_result)

    except Exception as e:
        logger.exception("getHourlyfootfall FAILED")
        up_result["status"] = 0
        return jsonify(up_result)
    
@app.route('/getDemographics',methods = ['GET'])
def get_demographics():
    try:
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        store_id = request.args.get('store_id')
        up_result = {"status":1}
        
        if from_date == '' or to_date == '':
            up_result['status'] = 0
            return jsonify(up_result)
        
        data_gender = db.get_demographics_gender_data(from_date,to_date,store_id)
        data_age = db.get_demographics_age_data(from_date,to_date,store_id)
        
        up_result["Data"] = {"gender":data_gender,"age":data_age}
        return jsonify(up_result)
    
    except Exception as e:
        logger.exception("getDemographics FAILED {e}")
        up_result["status"] = 0
        return jsonify(up_result)

@app.route('/footfall_zone_log_sync', methods=['POST'])
def footfall_zone_log_sync():
    try:
        data = request.get_json()
        data = json.loads(data)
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
                                          value['image'])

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


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=10000)
