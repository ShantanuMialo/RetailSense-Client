import numpy as np
import cv2, time, os, math

# from models.yolo import ObjectDetector
from models.yolov8 import YoloV8 as yolov8_ObjectDetector
from models.gender_classifier import GenderClassifier
from models.torchreid import PersonReID
from models.yolo import ObjectDetector as yolov5_ObjectDetector
from models.face_aligner import norm_crop as face_norm_crop
from models.yolov5_face import FaceDetector
from models.arcface import FaceRecogniser as ArcFace
from models.fer.facial_analysis import EmotiEffLibRecognizerOnnx

import logging
logger = logging.getLogger(__name__)


# Remove for deployment
# abspath = os.path.abspath(__file__)
# dname = os.path.dirname(abspath)
# os.chdir(dname)

class Model:
    def __init__(self, object_detector=None, gender_classifier=None, gender_face_classifier_flag=False, person_reid=None, person_reid_img_size=(128, 256),\
                 image_size=640, face_reg_model_path=None, face_det_model_path=None, face_det_model_threshold=0.7, \
                    fer_model_path=None, fer_model_threshold=0.5, fer_side_face_threshold=0.2, \
                        fer_engagement_model_path=None,
                        fr_flag=False, person_reid_flag=False, fer_flag=False, age_n_gender_flag=False,
                        ) -> None:

        self.gender_face_classifier_flag = gender_face_classifier_flag

        self.load_models(object_detector, gender_classifier, person_reid, person_reid_img_size, image_size, \
                         face_reg_model_path, face_det_model_path, face_det_model_threshold, \
                            fer_model_path, fer_model_threshold, fer_side_face_threshold, \
                                fer_engagement_model_path, fr_flag, person_reid_flag, fer_flag, age_n_gender_flag)
    
    def load_models(self, object_detector, gender_classifier, person_reid=None, person_reid_img_size=(128, 256),\
                    image_size=640, face_reg_model_path=None, face_det_model_path=None, face_det_model_threshold=0.7, \
                        fer_model_path=None, fer_model_threshold=0.5, fer_side_face_threshold=0.2, \
                            fer_engagement_model_path=None, fr_flag=False, person_reid_flag=False, fer_flag=False, age_n_gender_flag=False):
        if object_detector is not None:
            logger.info(f"loading object detector model")
            if 'yolov5' in object_detector:
                self.object_detector = yolov5_ObjectDetector(object_detector, img_size=image_size)
            else:
                self.object_detector = yolov8_ObjectDetector(object_detector, img_size=image_size)
            
        if gender_classifier is not None and age_n_gender_flag:
            logger.info(f"loading age_n_gender model")
            self.gender_classifier = GenderClassifier(gender_classifier, (100, 200))

        if person_reid is not None and person_reid_flag:
            logger.info(f"loading person_reid model")
            self.person_reid = PersonReID(person_reid, img_size=person_reid_img_size)

        if face_det_model_path and (fr_flag or fer_flag or (age_n_gender_flag and self.gender_face_classifier_flag)):
            logger.info(f"loading face det model")
            self.face_detector = FaceDetector(face_det_model_path, img_size=320, conf_thresh=face_det_model_threshold)

        if face_reg_model_path and fr_flag:
            logger.info(f"loading face reg model")
            self.arcface = ArcFace(face_reg_model_path)

        if fer_model_path and fer_engagement_model_path and fer_flag:
            logger.info(f"loading fer model")
            dir_path, file_with_ext = os.path.split(fer_model_path)
            model_name, file_ext = os.path.splitext(file_with_ext)
            #enet_b2_8_best for best accuracy

            self.fer_model = EmotiEffLibRecognizerOnnx(fer_model_path, model_name, fer_engagement_model_path)
        
        self.fer_model_threshold = fer_model_threshold
        self.fer_side_face_threshold = fer_side_face_threshold
        self.fer_classes = {'Anger': 0, 'Contempt': 1, 'Disgust': 2, 'Fear': 3, \
                            'Happiness': 4, 'Neutral': 5, 'Sadness': 6, 'Surprise': 7}

    def detect_person_batch(self, images):
        # Detect persons in image
        person_images, person_boxes, person_confs, _, _ = self.object_detector.batch_detect(images, classes=[0])
        
        return person_images, person_boxes, person_confs

    def detect_person(self, images):
        # Each image in images is the frame from all cameras
        # Detect persons in image
        person_images = []
        person_boxes = []
        person_confs = []

        for image in images:
            one_person_images, one_person_boxes, one_person_confs, _, timetaken = self.object_detector.detect(image, classes=[0])
            #logger.info(f'time taken - {timetaken}')
            person_images.append(one_person_images)
            person_boxes.append(one_person_boxes)
            person_confs.append(one_person_confs)

        return person_images, person_boxes, person_confs

    def detect_person_one_frame(self, image):
        person_images = []
        person_boxes = []
        person_confs = []

        one_person_images, one_person_boxes, one_person_confs, _, timetaken = self.object_detector.detect(image, classes=[0])
        for index in range(len(one_person_images)):
            person_images.append(one_person_images[index])
            person_boxes.append(one_person_boxes[index].tolist())
            person_confs.append(one_person_confs[index])

        return person_images, person_boxes, person_confs

    def classify_gender(self, person_image):
        # {0:"Male", 1:"Female"}
        if not self.gender_face_classifier_flag:
            genders, agelist, _ = self.gender_classifier.classify_without_face_img([person_image]) # age_n_gender model takes bgr image
            return genders, agelist
        else:
            face_images, face_boxes, face_confs, face_landmarks, face_time = self.face_detector.detect(person_image[:, :, ::-1])
            if face_images:
                logger.info(f"face is detected for the age_n_gender model")
                max_face_conf_index = np.argmax(face_confs)

                face_image, face_box, face_conf, face_landmark = \
                    face_images[max_face_conf_index], face_boxes[max_face_conf_index], face_confs[max_face_conf_index], face_landmarks[max_face_conf_index]
                
                face_image = cv2.cvtColor(face_image, cv2.COLOR_RGB2BGR)
                genders, agelist, _ = self.gender_classifier.classify_with_face_img([face_image], [person_image]) # age_n_gender model takes bgr image
                return genders, agelist
            else:
                logger.info(f"face is not detected for the age_n_gender model")
                genders, agelist, _ = self.gender_classifier.classify_without_face_img([person_image]) # age_n_gender model takes bgr image
                #return None, []
                return genders, agelist
    
    def get_person_embeddings(self, images):    
        embeddings, timetaken = self.person_reid.get_embeddings(images)
        logger.info(f"get_person_embeddings - time taken for getting person reid embeddings - {timetaken}")
        return embeddings
    
    def get_embedding_similarity(self, embedding_1, embedding_2):
        data = []
        for i in range(len(embedding_1)):
            #distances = self.person_reid.get_distance(np.array([embedding_1[i]]), np.array(embedding_2), 'cosine')[0]
            distances = self.person_reid.get_distance(embedding_1, embedding_2, 'cosine')[0]
            index = np.argmin(distances)
            d = distances[index]
            data.append([index, d])
            
        return data

    def detect_face_n_embeddings(self, person_img):
        face_poses = []
        face_embeddings = []
        face_images, face_boxes, face_confs, face_landmarks, face_time = self.face_detector.detect(person_img)
        if face_images:
            max_face_conf_index = np.argmax(face_confs)

            face_image, face_box, face_conf, face_landmark = \
                face_images[max_face_conf_index], face_boxes[max_face_conf_index], face_confs[max_face_conf_index], face_landmarks[max_face_conf_index]

            landmark = face_landmark.astype(int)
            landmark = landmark.reshape(-1, 2)
            face_pos = self.face_getPos(landmark)

            face_img = face_norm_crop(person_img, landmark)

            face_embeddings_temp, process_time = self.arcface.get_embeddings([face_img])
            face_embeddings_temp = self.arcface.l2_normalize(face_embeddings_temp[0])

            face_poses.append(face_pos)
            face_embeddings.append(face_embeddings_temp)

        return face_images, face_embeddings, face_poses


    def face_getPos(self, landmarks):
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

    def get_emotion(self, person_image):
        try:
            person_emotion = None
            person_emotion_score = None
            person_face_position = None

            face_images, face_boxes, face_confs, face_landmarks, face_time = self.face_detector.detect(person_image)

            if (isinstance(face_images, np.ndarray) and face_images.size > 0) \
                or (isinstance(face_images, list) and len(face_images) > 0):

                max_face_conf_index = np.argmax(face_confs)

                face_image, face_box, face_conf, face_landmark = \
                    face_images[max_face_conf_index], face_boxes[max_face_conf_index], face_confs[max_face_conf_index], face_landmarks[max_face_conf_index]

                face_landmark = face_landmark.astype(int)
                face_landmark = face_landmark.reshape(-1, 2)

                left_eye = face_landmark[0]
                right_eye = face_landmark[1]

                distance = math.sqrt((right_eye[0] - left_eye[0])**2 + (right_eye[1] - left_eye[1])**2)
                distance_percentage = distance/face_image.shape[1]

                if distance_percentage <= self.fer_side_face_threshold:
                    person_face_position = f'side_{round(distance_percentage, 2)}'
                else:
                    person_face_position = f'straight_{round(distance_percentage, 2)}'
                    logger.info(f"Emotion - face_image - {face_image.shape} ")
                    emotion, score = self.fer_model.predict_emotions(face_image, logits=False)#If logits is False, then only the the confidence score will be in probability which use softmax

                    emotion, score = emotion[0], score[0]
                    emotion_index = self.fer_classes[emotion]
                    
                    logger.info(f"emotion result - {emotion, score}")
                    if score[emotion_index] >= self.fer_model_threshold:
                        person_emotion = emotion
                        person_emotion_score = score[emotion_index]

                    logger.info(f"emotion result1 - {person_emotion, person_emotion_score}")

        except Exception as e:
            logger.exception(f"error in get_emotion - {e}")

        finally:
            return person_emotion, person_emotion_score, person_face_position
        
