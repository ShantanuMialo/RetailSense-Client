# Models Parameters

MODEL_LOAD_FLAG = True

# Age and Gender PARAMETERS
AGE_N_GENDER_FLAG = True # to run and load the age n gender model
GENDER_CLASSIFIER = './frozen_models/model_imdb_cross_person_4.22_99.46.pth.tar'
GENDER_CLASSIFIER_FACE_IMG = False

# Person ReID PARAMETERS
PERSON_TYPE_DATA_FLAG = True # to run and load the person type model
PERSON_REID = './frozen_models/osnet_ain_x1_0_imagenet.onnx'
PERSON_REID_similarity_threshold = 0.4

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
