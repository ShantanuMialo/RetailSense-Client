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


ssl._create_default_https_context = ssl._create_unverified_context


logger = logging.getLogger(__name__)
app = Flask(__name__)
CORS(app)

db = Database()

app.config['SECRET_KEY'] = 'samplesecretkey'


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
    
    
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=10000)
