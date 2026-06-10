import time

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

class PersonReID:
    def __init__(self, model_path, img_size=(128, 256)):#(256, 128) for imagenet # (128, 256) for market1501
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
    def __init__(self, model_path, img_size=(128, 256)):
        self.img_size = img_size

        self.person_reid = rt.InferenceSession(model_path, providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
        self.input_name = self.person_reid.get_inputs()[0].name
    
    def preprocess_images(self, images):
        # logger.info(f"preprocess_images - self.img_size - {self.img_size}")
        images = np.array([cv2.resize(x, self.img_size)/255 for x in images])
        images = (images - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
        # logger.info(f"preprocess_images - images preprocessed - {images.shape}")
        images = images.transpose(0, 3, 1, 2).astype(np.float32)

        return images
    
    def get_embeddings(self, images):
        since = time.time()
        
        images = self.preprocess_images(images)
        # logger.info(f"get_embeddings - {images.shape} - {time.time()-since}")
        embeddings = self.person_reid.run(None, {self.input_name: images})[0]
        return embeddings, time.time()-since
        
    
if __name__ == "__main__":
    from yolo import ObjectDetector
    
    person_detector = ObjectDetector('./models/yolov5s.onnx', img_size=320, classes=[0])
    person_reid = PersonReID('./models/osnet_x1_0.onnx')
    
    all_embeddings = []
    orig_images = []
    images = []
    
    # Load images
    img = cv2.imread('./test1.jpg')
    img_copy = img[:, :, ::-1]
    orig_images.append(img)
    images.append(img_copy)
    
    img = cv2.imread('./test4.jpg')
    img_copy = img[:, :, ::-1]
    orig_images.append(img)
    images.append(img_copy)
    
    # Process the images
    extracted_images, boxes, confs, _, _ = person_detector.batch_detect(images)
    
    # Draw result
    for i in range(len(images)):
        img = orig_images[i]
        
        for box, person_image in zip(boxes[i], extracted_images[i]):
            x1, y1, x2, y2 = box
            
            # Draw  detection box
            c1 = (x1, y1)
            c2 = (x2, y2)
            cv2.rectangle(img, c1, c2, (0, 200, 0), thickness=2)
            
            embeddings, process_time = person_reid.get_embeddings([person_image])
            embeddings = person_reid.l2_normalize(embeddings, axis=1)
            all_embeddings.append(embeddings[0])
                
            break
                
        # cv2.imshow('result', img)
        # cv2.waitKey(0)
        
    print(person_reid.distance_euclidean(*all_embeddings))
            
