import time
import os
from scipy.spatial.distance import cdist

import onnxruntime as rt
import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)

try:
    import pycuda.driver as cuda
    import tensorrt as trt
except Exception as e:
    logger.exception(f'PyCuda drivers not found: {e}')

from ultralytics import YOLO

class PersonReID:
    def __init__(self, model_path, img_size=(256, 128)):
        if model_path.split('.')[-1] == 'engine':
            pass
            # self.age_gender_classifier = TrtAgeGenderClassifier(model_path, img_size)
        elif model_path.split('.')[-1] == 'onnx':
            self.person_reid = OnnxPersonReID(model_path, img_size)
        
    def get_embeddings(self, images):
        return self.person_reid.get_embeddings(images)
    
    def distance_euclidean(self, feat1, feat2):
        # feat1 = feat1.ravel()
        # feat2 = feat2.ravel()
        # _ = feat1 - feat2
        # sim = np.linalg.norm(feat1 - feat2, axis=1, keepdims=False)
        return cdist(feat1, feat2)
    
    def distance_cosine(self, feat1, feat2):
        return cdist(feat1, feat2, metric='cosine')
    
    def get_distance(self, feat1, feat2, metric='euclidean'):
        return cdist(feat1, feat2, metric=metric)
    
    def compute_sim(self, feat1, feat2):
        feat1 = feat1.ravel()
        feat2 = feat2.ravel()
        sim = np.dot(feat1, feat2) / (np.linalg.norm(feat1) * np.linalg.norm(feat2))
        return sim
    
    def l2_normalize(self, x, axis=-1, epsilon=1e-10):
        output = x / np.sqrt(np.maximum(np.sum(np.square(x), axis=axis, keepdims=True), epsilon))
        return output


class OnnxPersonReID:
    def __init__(self, model_path, img_size=(256, 128)):
        self.img_size = img_size

        self.person_reid = rt.InferenceSession(model_path, providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
        self.input_name = self.person_reid.get_inputs()[0].name
    
    def preprocess_images(self, images):
        images = np.array([cv2.resize(x, self.img_size)/255 for x in images])
        images = (images - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
        images = images.transpose(0, 3, 1, 2).astype(np.float32)

        return images
    
    def get_embeddings(self, images):
        since = time.time()
        
        images = self.preprocess_images(images)
        embeddings = self.person_reid.run(None, {self.input_name: images})[0]
        return embeddings, time.time()-since
                    
class Person:

    def __init__(self, detection_model, PERSON_REID, PERSON_REID_IMG_SIZE):
        logger.info(f'Loading Person ReID model... - {detection_model, PERSON_REID, PERSON_REID_IMG_SIZE}')
        self.model = YOLO(detection_model)
        self.person_reid = PersonReID(PERSON_REID, PERSON_REID_IMG_SIZE)
        # logger.info(f'Person ReID model loaded successfully - {self.model, self.person_reid}')

    def crop_persons_from_image(self, img: np.ndarray, conf_thresh: float = 0.5):
        """
        Detect persons and return list of cropped person images.
        Args:
            img (np.ndarray): BGR image from cv2.
            conf_thresh (float): Confidence threshold to filter detections.
        Returns:
            List[np.ndarray]: List of cropped person images.
        """
        logger.info(f'Running person detection... - {img.shape, conf_thresh}')
        crops = []

        # Run prediction (no verbose printing)
        results = self.model.predict(img, verbose=False)[0]

        # Loop through detected boxes
        for box, cls, conf in zip(results.boxes.xyxy, results.boxes.cls, results.boxes.conf):
            cls = int(cls.item())
            conf_val = float(conf.item())

            # Only person class (COCO class index 0) and above threshold
            if cls == 0 and conf_val >= conf_thresh:
                x1, y1, x2, y2 = box.cpu().numpy().astype(int)
                
                # Clip coords to image size
                h, w = img.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)

                # Crop the region
                crop = img[y1:y2, x1:x2]
                crops.append(crop)

        return crops

    def get_embeddings(self, person_img):
        person_imgs = [person_img[:, :, ::-1]]
        embeddings, _ = self.person_reid.get_embeddings(person_imgs)
        return embeddings

if __name__ == '__main__':
    PERSON_REID = './frozen_models/osnet_ain_x1_0_imagenet.onnx'
    detection_model = "yolo11n.pt"

    obj = Person(detection_model, PERSON_REID)

    image_path = './tom'
    for filename in os.listdir(image_path):
        img = cv2.imread(os.path.join(image_path, filename))
        persons = obj.crop_persons_from_image(img)
        if len(persons) > 1 or len(persons) == 0:
            print('only one person should be in the image')
        else:
            cv2.imwrite('cropped_person.jpg', persons[0])
            embeddings = obj.get_embeddings(persons[0]) #BGR
            print('?', type(embeddings))
            print('?', embeddings.shape)
            print('?', embeddings)
