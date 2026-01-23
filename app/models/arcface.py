import time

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

class FaceRecogniser:
    def __init__(self, model_path, img_size=112):
        if model_path.split('.')[-1] == 'engine':
            self.face_recogniser = TrtFaceRecogniser(model_path, img_size)
        elif model_path.split('.')[-1] == 'onnx':
            self.face_recogniser = OnnxFaceRecogniser(model_path, img_size)
        
    def get_embeddings(self, images):
        return self.face_recogniser.get_embeddings(images)
    
    def compute_sim(self, feat1, feat2):
        return self.face_recogniser.compute_sim(feat1, feat2)
    
    def l2_normalize(self, x, axis=-1, epsilon=1e-10):
        output = x / np.sqrt(np.maximum(np.sum(np.square(x), axis=axis, keepdims=True), epsilon))
        return output


class HostDeviceMem(object):
    def __init__(self, host_mem, device_mem):
        self.host = host_mem
        self.device = device_mem

    def __str__(self):
        return "Host:\n" + str(self.host) + "\nDevice:\n" + str(self.device)

    def __repr__(self):
        return self.__str__()
    

class OnnxFaceRecogniser:
    def __init__(self, model_path, img_size=112):
        self.img_size = img_size
        print("In process!...........")
        self.sess = rt.InferenceSession(model_path, providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
        self.input_name = self.sess.get_inputs()[0].name

    def preprocess_images(self, images):
        images = np.array([cv2.resize(x, (self.img_size, self.img_size)) for x in images])
        images = (images - 127.5) / 127.5
        images = images.transpose(0, 3, 1, 2).astype(np.float32)

        return images

    def get_embeddings(self, images):
        since = time.time()
        
        images = self.preprocess_images(images)
        embeddings = self.sess.run(None, {self.input_name: images})[0]
        return embeddings, time.time()-since
    
    def batch_embeddings(self, images):
        since = time.time()
        images = self.preprocess_images(images)
        # faces = np.array([cv2.resize(img, shape) for img in images])
        # faces = np.array(images)  
        # faces = faces.astype(np.float32)
        # faces = (faces - 127.5) / 128.0
        embedding = self.sess.run(None, {self.input_name: images})

        return embedding, time.time()-since

    def l2_normalize(self, x, axis=-1, epsilon=1e-10):
        output = x / np.sqrt(np.maximum(np.sum(np.square(x), axis=axis, keepdims=True), epsilon))
        return output


    
    def compute_sim(self, feat1, feat2):
        from numpy.linalg import norm
        feat1 = feat1.ravel()
        feat2 = feat2.ravel()
        sim = np.dot(feat1, feat2) / (norm(feat1) * norm(feat2))
        return sim
    
    
class TrtFaceRecogniser:
    def _load_engine(self, model_path):
        with open(model_path, 'rb') as f, trt.Runtime(self.trt_logger) as runtime:
            return runtime.deserialize_cuda_engine(f.read())

    def _create_context(self):
        return self.engine.create_execution_context()
    
    def __init__(self, model_path, img_size=112):
        self.img_size = img_size

        self.trt_logger = trt.Logger(trt.Logger.INFO)
        self.engine = self._load_engine(model_path)
        self.context = self._create_context()
        self.inputs, self.outputs, self.bindings, self.stream = self.allocate_buffers(self.engine)

    def preprocess_images(self, images):
        images = np.array([cv2.resize(x, (self.img_size, self.img_size)) for x in images])
        images = (images - 127.5) / 127.5
        images = images.transpose(0, 3, 1, 2).astype(np.float32)

        return np.ascontiguousarray(images)

    def get_embeddings(self, images):
        since = time.time()
        
        images = self.preprocess_images(images)
        
        self.inputs[0].host = images
        embeddings = self.do_inference(
            context=self.context,
            bindings=self.bindings,
            inputs=self.inputs,
            outputs=self.outputs,
            stream=self.stream)[0]
        
        return embeddings, time.time()-since
    
    @staticmethod
    def do_inference(context, bindings, inputs, outputs, stream, batch_size=1):
        # Transfer input data to the GPU.
        [cuda.memcpy_htod_async(inp.device, inp.host, stream) for inp in inputs]
        # Run inference.
        context.execute_async_v2(
                              bindings=bindings,
                              stream_handle=stream.handle)
        # Transfer predictions back from the GPU.
        [cuda.memcpy_dtoh_async(out.host, out.device, stream) for out in outputs]
        # Synchronize the stream
        stream.synchronize()
        # Return only the host outputs.
        return [out.host for out in outputs]

    @staticmethod
    def allocate_buffers(engine):
        """Allocates all host/device in/out buffers required for an engine."""
        inputs = []
        outputs = []
        bindings = []
        stream = cuda.Stream()
        for binding in engine:
            # size = trt.volume(engine.get_binding_shape(binding)) * engine.max_batch_size
            size = tuple(engine.get_binding_shape(binding)) * engine.max_batch_size
            dtype = trt.nptype(engine.get_binding_dtype(binding))
            # Allocate host and device buffers
            host_mem = cuda.pagelocked_empty(size, dtype)
            device_mem = cuda.mem_alloc(host_mem.nbytes)
            # Append the device buffer to device bindings.
            bindings.append(int(device_mem))
            # Append to the appropriate list.
            if engine.binding_is_input(binding):
                inputs.append(HostDeviceMem(host_mem, device_mem))
            else:
                outputs.append(HostDeviceMem(host_mem, device_mem))
        return inputs, outputs, bindings, stream

if __name__ == "__main__":
    from yolov5_face import FaceDetector
    from face_aligner import norm_crop
    
    import pycuda.autoinit
    
    face_detector = FaceDetector('./models/face_detection/yolov5s-face-dyn-320.onnx', img_size=320)
    face_recogniser = FaceRecogniser('./models/face_recogniser/ms1mv3_r50.engine')
    
    orig_images = []
    images = []
    
    # Load images
    img = cv2.imread('./test.jpg')
    img_copy = img[:, :, ::-1]
    orig_images.append(img)
    images.append(img_copy)
    
    # img = cv2.imread('./test_2.jpg')
    # img_copy = img[:, :, ::-1]
    # orig_images.append(img)
    # images.append(img_copy)
    
    # Process the images
    for _ in range(10):
        extracted_images, boxes, confs, landmarks, face_time = face_detector.batch_detect(images)
        print(face_time, boxes)
    
    # Draw result
    for i in range(len(images)):
        img = orig_images[i]
        
        for box, landmark in zip(boxes[i], landmarks[i]):
            x1, y1, x2, y2 = box
            
            # Draw  detection box
            c1 = (x1, y1)
            c2 = (x2, y2)
            cv2.rectangle(img, c1, c2, (0, 200, 0), thickness=2)
            
            # Draw face landmarks
            landmark = landmark.astype(int)
            landmark = landmark.reshape(-1, 2)
            for j in range(5):
                cv2.circle(img, list(landmark[j]), 2, (200, 0, 0), -1)
        
            # Align face        
            face_img = norm_crop(img, landmark)
            
            # Get embedding of face
            for _ in range(10):
                face_embeddings, process_time = face_recogniser.get_embeddings([face_img])
                print(face_embeddings.shape, process_time)
            
            cv2.imshow('face', face_img)
            cv2.waitKey(0)
            
        cv2.imshow('result', img)
        cv2.waitKey(0)
