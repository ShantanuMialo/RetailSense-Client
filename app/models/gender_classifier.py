import numpy as np
import time
import cv2
import onnxruntime as rt
import torch 
from timm.data import IMAGENET_DEFAULT_MEAN, IMAGENET_DEFAULT_STD


from models.mi_volo import MiVOLO

class GenderClassifier():

    def __init__(self, model_path, input_size):
        self.device = 'cuda:0' if torch.cuda.is_available() else 'cpu',
        self.sess2 = MiVOLO(model_path,
            self.device[0],
            half=True,
            use_persons=True,
            disable_faces=False,
            verbose=True,
        )
        # self.sess = rt.InferenceSession(model_path, providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
        self.model_input_size = input_size
        self.min_age = 1
        self.max_age = 95
        self.avg_age = 48
        self.mean = IMAGENET_DEFAULT_MEAN
        self.std = IMAGENET_DEFAULT_STD
        self.model_path = model_path

    def preprocess_images(self, images):
        # images = [cv2.resize(x, self.model_input_size) for x in images]

        # images = np.array(images).astype(np.float32)
        Img = []
        for img in images:
            img = self.class_letterbox(img, new_shape=(224,224))
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            img = img / 255.0
            img = (img - self.mean) / self.std
            img = img.astype(dtype=np.float32)
            img = img.transpose((2, 0, 1))
            img = np.ascontiguousarray(img)
            img = torch.from_numpy(img)
            img = img.unsqueeze(0)
            Img.append(img)
        return Img
    
    def class_letterbox(self, im, new_shape=(640, 640), color=(0, 0, 0), scaleup=True):
        # Resize and pad image while meeting stride-multiple constraints
        shape = im.shape[:2]  # current shape [height, width]
        if isinstance(new_shape, int):
            new_shape = (new_shape, new_shape)

        if im.shape[0] == new_shape[0] and im.shape[1] == new_shape[1]:
            return im

        # Scale ratio (new / old)
        r = min(new_shape[0] / shape[0], new_shape[1] / shape[1])
        if not scaleup:  # only scale down, do not scale up (for better val mAP)
            r = min(r, 1.0)

        # Compute padding
        # ratio = r, r  # width, height ratios
        new_unpad = int(round(shape[1] * r)), int(round(shape[0] * r))
        dw, dh = new_shape[1] - new_unpad[0], new_shape[0] - new_unpad[1]  # wh padding

        dw /= 2  # divide padding into 2 sides
        dh /= 2

        if shape[::-1] != new_unpad:  # resize
            im = cv2.resize(im, new_unpad, interpolation=cv2.INTER_LINEAR)
        top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
        left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
        im = cv2.copyMakeBorder(im, top, bottom, left, right, cv2.BORDER_CONSTANT, value=color)  # add border
        return im

    def classify_without_face_img(self, images):
        since = time.time()
        outputs = []
        preprocessed_images = self.preprocess_images(images)
        person_input = torch.cat(preprocessed_images)
        face_input = person_input
        if self.device[0] == 'cuda:0':
            face_input = face_input.to(self.device[0])
            person_input = person_input.to(self.device[0])

        model_input = torch.cat((face_input, person_input), dim=1)
        
        preds = self.sess2.inference(model_input=model_input)
        age_output = preds[:, 2]
        gender_output = preds[:, :2].softmax(-1)
        gender_probs, gender_indx = gender_output.topk(1)
        AgeList = []
        for index in range(preds.shape[0]):
            age = age_output[index].item()
            age = age * (self.max_age - self.min_age) + self.avg_age
            age = round(age, 2)
            AgeList.append(age)

        GenderList = []
        for value in gender_indx:
            GenderList.append(value[0].item())

        return GenderList, AgeList, time.time() - since

    def classify_with_face_img(self, face_input:list, person_input:list):
        since = time.time()
        preprocessed_images = self.preprocess_images(person_input)
        preprocessed_images_face = self.preprocess_images(face_input)
        person_input = torch.cat(preprocessed_images)
        face_input = torch.cat(preprocessed_images_face)

        if self.device[0] == 'cuda:0':
            face_input = face_input.to(self.device[0])
            person_input = person_input.to(self.device[0])
        if 'imbd' in str(self.model_path.split('/')[-1]):
            print("imbd")
            model_input = torch.cat((face_input, person_input), dim=1)
        if 'utk' in str(self.model_path.split('/')[-1]):
            print("utk")
            model_input = person_input
        if 'imdb' in str(self.model_path.split('/')[-1]):
            # print("imdb")
            model_input = torch.cat((face_input, person_input), dim=1)

        preds = self.sess2.inference(model_input=model_input)
        age_output = preds[:, 2]
        gender_output = preds[:, :2].softmax(-1)
        gender_probs, gender_indx = gender_output.topk(1)
        AgeList = []
        for index in range(preds.shape[0]):
            age = age_output[index].item()
            age = age * (self.max_age - self.min_age) + self.avg_age
            age = round(age, 2)
            AgeList.append(age)

        GenderList = []
        for value in gender_indx:
            GenderList.append(value[0].item())

        return GenderList, AgeList, time.time() - since


if __name__ == "__main__":
    # img_path = "/home/pavan/Mialo/random_dev/Gender_dataset/TWC dataset/Croped images/0/1672120006.631651.jpg"
    img_path = "/home/pavan/Mialo/random_dev/Gender_dataset/TWC dataset/Croped images/0/"

    class_dict = {0:"Male", 1:"Female"}
    onnx_model = 'gender_human_classification_v2.onnx'
    image_shape = (200,100)

    onnx_util_obj = OnnxUtil(onnx_model, image_shape, class_dict)

    model_output = onnx_util_obj.detect(img_path)
    print(model_output)
