import os
import numpy as np
import urllib
import cv2

from arcface import FaceRecogniser
from yolov5_face import FaceDetector
from face_aligner import norm_crop


if 'FACE_RECOGNISER_PATH' in os.environ:
    FACE_RECOGNISER = os.getenv('FACE_RECOGNISER_PATH')
else:
    FACE_RECOGNISER = 'ms1mv3_r34.onnx'
face_recognizer = FaceRecogniser(f'./models/{FACE_RECOGNISER}')
face_detector = FaceDetector('./models/yolov5n-face-320.onnx', img_size=320)


def url_to_image(url):
    resp = urllib.urlopen(url)
    image = np.asarray(bytearray(resp.read()), dtype="uint8")
    image = cv2.imdecode(image, cv2.IMREAD_COLOR)
    return image


def process(img):
    embedding = None
    pos = -1
    # Face detection
    # face_images, face_boxes, face_confs, face_result, _ = face_detector.detect(img)
    face_images, face_boxes, face_confs, face_landmarks, _ = face_detector.detect(img)

    if face_images:
        # face_image = face_images[0]
        landmark = face_landmarks[0]
        landmark = landmark.astype(int)
        landmark = landmark.reshape(-1, 2)
        face_image = norm_crop(img, landmark, 112)
        embedding, _ = face_recognizer.get_embeddings([face_image])
        embedding = face_recognizer.l2_normalize(embedding[0])
        
        pos = getPos(landmark)

    return face_boxes, embedding, pos


def getPos(landmarks):
    '''
    Done using triangular method
    0, 1, 2 = x of left eye, right eye, nose respectively
    '''
    points = []
    points.append(landmarks[0][0])
    points.append(landmarks[1][0])
    points.append(landmarks[2][0])

    try:
        if abs(points[0] - points[2]) / abs(points[1] - points[2]) > 2:
            return 2
        elif abs(points[1] - points[2]) / abs(points[0] - points[2]) > 2:
            return 0
        else:
            return 1
    except ZeroDivisionError as e:
        return 1


def register_faces(folder_path, img_paths):
    face_features = {0: [], 1: [], 2: []}

    for path in img_paths:
        filename = os.path.join(folder_path, path)
        img = cv2.imread(filename)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        face_boxes, embedding, pos = process(img)

        if embedding is not None:
            face_features[pos].append(embedding)

    for feature in face_features:
        array_mean = np.mean(face_features[feature], axis=0).tolist()
        if not isinstance(array_mean, list):
            array_mean = np.zeros(512)
        face_features[feature] = array_mean

    return face_features
