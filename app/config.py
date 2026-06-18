# Unique Visitors Parameters
UNIQUE_VISITORS_FLAG = True
PROCESSING_BEHAVIOURS = [0] # list of necessary behaviours to process and find unique visitors
                            #0 for all, 1 for footfall, 2 for dwell, .. as per the ZoneBehaviours table in the database
PROCESSING_ZONES = {
                13:{
                    "separate_processing": [28], # process the zones separately - list of zone_id
                    "combined_processing": [], # process the zones combanined - list of zone_id
                    },
                14:{
                    "separate_processing": [29], # process the zones separately - list of zone_id
                    "combined_processing": [], # process the zones combanined - list of zone_id
                    },
                15:{
                    "separate_processing": [30, 31], # process the zones separately - list of zone_id
                    "combined_processing": [], # process the zones combanined - list of zone_id
                    },
                16:{
                    "separate_processing": [32], # process the zones separately - list of zone_id
                    "combined_processing": [], # process the zones combanined - list of zone_id
                    },
                17:{
                    "separate_processing": [33], # process the zones separately - list of zone_id
                    "combined_processing": [], # process the zones combanined - list of zone_id
                    },
                18:{
                    "separate_processing": [35], # process the zones separately - list of zone_id
                    "combined_processing": [36,37,38,39,40,41,42], # process the zones combanined - list of zone_id
                    }
}
# For unique visitor calculations - use PROCESSING_ZONES variable only,
#                                - PROCESSING_BEHAVIOURS is not needed
 
# PROCESSING_ZONES - dict type
#                       key = store_id, value = dict
 
# Process Data
# process data is used to run separate programs like cron jobs
process_data_interval_in_hr = 1 # in hour
 
## staff customer interaction parameters
staff_customer_interaction_flag = True
staff_customer_interaction_store_ids = [18] # for these store_ids only the staff customer interaction behaviour will be applied
# in process data - currently implemented only mapping staff interaction between employee logs and visitor logs - with dwell and person classification behaviours
 
## Employee Finding Parameters using repeated logs
employee_finding_flag = True
employee_finding_store_ids = [13, 14, 15, 16, 17] # for these store_ids only the employee finding using threshold logic will be applied
employee_finding_unique_ref_id_threshold = 5 # minimum number of unique reference ids for an person to be considered as a staff on a particular day
 
# Models Parameters
 
MODEL_LOAD_FLAG = True
 
# Age and Gender PARAMETERS
AGE_N_GENDER_FLAG = True # to run and load the age n gender model
GENDER_CLASSIFIER = './frozen_models/model_imdb_cross_person_4.22_99.46.pth.tar'
GENDER_CLASSIFIER_FACE_IMG = True
 
# Person ReID PARAMETERS
PERSON_TYPE_DATA_FLAG = True # to run and load the person type model
PERSON_REID_MODEL_NAME = 'fastreid' # either 'fastreid' or 'torchreid'
PERSON_REID = './frozen_models/market_sbs_R101-ibn.onnx'
# torch reid models - osnet_x1_0_market1501.onnx' # osnet_ain_x1_0_imagenet.onnx
# fast reid models - market_sbs_R101-ibn.onnx
PERSON_REID_similarity_threshold = 0.03
# person reid similarity threshold for torch reid model = 0.3 | if fast reid model use 0.025
PERSON_REID_IMG_SIZE = (128, 256)
# image size of torch reid models - (256, 128) for imagenet # (128, 256) for market1501
 
IMAGE_SIZE = 320
 
#FR PARAMETERS
FR_FLAG = True # to run and load the fr model
SYNC_FACE_TIME = 10 # in seconds
 
FACE_DETECTION_MODEL = 'frozen_models/yolov5n-face-320.onnx'
FACE_DETECTION_THRESH = 0.7
FACE_RECOGNIZER_MODEL = 'frozen_models/ms1mv3_r34.onnx'
FACE_RECOGNIZER_THRESH = 0.8
 
FACE_DATA_UPDATE_FLAG = True
FACE_DATA_UPDATE_TIME = 60*1 # in seconds
 
#Emotion Parameters
FER_FLAG = True # to run and load the fer model
FER_MODEL = 'emotion_models/enet_b2_8.onnx'
FER_MODEL_THRESHOLD = 0.2
FER_SIDE_FACE_THRESHOLD = 0.2
FER_ENGAGEMENT_MODEL = 'emotion_models/engagement_single_attention.h5'
 
#Email Parameters
email_notification = False
 
smtp_address = "smtp.gmail.com"
smtp_port = 587
user_name = "wagon.data@gmail.com" #for gmail user_name and email_sender are the same
email_sender = "wagon.data@gmail.com"
email_password = "qpvs kcaf ubrg zxbd"
email_receivers = "wagon.data@gmail.com", "wagon.data@gmail.com"
 
"""
#for sendgrid
    smtp_address = 'smtp.sendgrid.net'
    smtp_port = 587
    user_name = 'apikey' #email_sender
    password = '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'
    sender = 'gatebotalerts@mialotech.com' #email_sender
"""