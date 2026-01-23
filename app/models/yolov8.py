import cv2
import time
import json

import torch
import torchvision

import numpy as np
import onnxruntime as rt

try:
    from ultralytics import YOLO
except:
    print('ultralytics is not imported')

from collections import OrderedDict, namedtuple

def preprocess_image(images, img_size=640):
    img = np.array([(letterbox(x, new_shape=img_size, auto=False)[0])/255 for x in images])
    img = img.transpose(0, 3, 1, 2).astype(np.float32)

    return np.ascontiguousarray(img)

def letterbox(img, new_shape=(640, 640), color=(114, 114, 114), auto=True, scaleFill=False, scaleup=True):
    # Resize image to a 32-pixel-multiple rectangle https://github.com/ultralytics/yolov3/issues/232
    shape = img.shape[:2]  # current shape [height, width]
    if isinstance(new_shape, int):
        new_shape = (new_shape, new_shape)

    # Scale ratio (new / old)
    r = min(new_shape[0] / shape[0], new_shape[1] / shape[1])
    if not scaleup:  # only scale down, do not scale up (for better test mAP)
        r = min(r, 1.0)

    # Compute padding
    ratio = r, r  # width, height ratios
    new_unpad = int(round(shape[1] * r)), int(round(shape[0] * r))
    dw, dh = new_shape[1] - new_unpad[0], new_shape[0] - new_unpad[1]  # wh padding
    if auto:  # minimum rectangle
        dw, dh = np.mod(dw, 64), np.mod(dh, 64)  # wh padding
    elif scaleFill:  # stretch
        dw, dh = 0.0, 0.0
        new_unpad = new_shape
        ratio = new_shape[0] / shape[1], new_shape[1] / shape[0]  # width, height ratios

    dw /= 2  # divide padding into 2 sides
    dh /= 2

    if shape[::-1] != new_unpad:  # resize
        img = cv2.resize(img, new_unpad, interpolation=cv2.INTER_LINEAR)
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    img = cv2.copyMakeBorder(
        img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=color)  # add border
    return img, ratio, (dw, dh)


def non_max_suppression(
        prediction,
        conf_thres=0.25,
        iou_thres=0.45,
        classes=None,
        agnostic=False,
        multi_label=False,
        labels=(),
        max_det=300,
        nm=0,  # number of masks
):
    """
    Perform non-maximum suppression (NMS) on a set of boxes, with support for masks and multiple labels per box.

    Arguments:
        prediction (torch.Tensor): A tensor of shape (batch_size, num_boxes, num_classes + 4 + num_masks)
            containing the predicted boxes, classes, and masks. The tensor should be in the format
            output by a model, such as YOLO.
        conf_thres (float): The confidence threshold below which boxes will be filtered out.
            Valid values are between 0.0 and 1.0.
        iou_thres (float): The IoU threshold below which boxes will be filtered out during NMS.
            Valid values are between 0.0 and 1.0.
        classes (List[int]): A list of class indices to consider. If None, all classes will be considered.
        agnostic (bool): If True, the model is agnostic to the number of classes, and all
            classes will be considered as one.
        multi_label (bool): If True, each box may have multiple labels.
        labels (List[List[Union[int, float, torch.Tensor]]]): A list of lists, where each inner
            list contains the apriori labels for a given image. The list should be in the format
            output by a dataloader, with each label being a tuple of (class_index, x1, y1, x2, y2).
        max_det (int): The maximum number of boxes to keep after NMS.
        nm (int): The number of masks output by the model.

    Returns:
        (List[torch.Tensor]): A list of length batch_size, where each element is a tensor of
            shape (num_boxes, 6 + num_masks) containing the kept boxes, with columns
            (x1, y1, x2, y2, confidence, class, mask1, mask2, ...).
    """

    # Checks
    assert 0 <= conf_thres <= 1, f'Invalid Confidence threshold {conf_thres}, valid values are between 0.0 and 1.0'
    assert 0 <= iou_thres <= 1, f'Invalid IoU {iou_thres}, valid values are between 0.0 and 1.0'
    if isinstance(prediction, (list, tuple)):  # YOLOv8 model in validation model, output = (inference_out, loss_out)
        prediction = prediction[0]  # select only inference output

    device = prediction.device
    mps = 'mps' in device.type  # Apple MPS
    if mps:  # MPS not fully supported yet, convert tensors to CPU before NMS
        prediction = prediction.cpu()
    bs = prediction.shape[0]  # batch size
    nc = prediction.shape[1] - nm - 4  # number of classes
    mi = 4 + nc  # mask start index
    xc = prediction[:, 4:mi].amax(1) > conf_thres  # candidates

    # Settings
    # min_wh = 2  # (pixels) minimum box width and height
    max_wh = 7680  # (pixels) maximum box width and height
    max_nms = 30000  # maximum number of boxes into torchvision.ops.nms()
    time_limit = 0.5 + 0.05 * bs  # seconds to quit after
    redundant = True  # require redundant detections
    multi_label &= nc > 1  # multiple labels per box (adds 0.5ms/img)
    merge = False  # use merge-NMS

    t = time.time()
    output = [torch.zeros((0, 6 + nm), device=prediction.device)] * bs
    for xi, x in enumerate(prediction):  # image index, image inference
        # Apply constraints
        # x[((x[:, 2:4] < min_wh) | (x[:, 2:4] > max_wh)).any(1), 4] = 0  # width-height
        x = x.transpose(0, -1)[xc[xi]]  # confidence

        # Cat apriori labels if autolabelling
        if labels and len(labels[xi]):
            lb = labels[xi]
            v = torch.zeros((len(lb), nc + nm + 5), device=x.device)
            v[:, :4] = lb[:, 1:5]  # box
            v[range(len(lb)), lb[:, 0].long() + 4] = 1.0  # cls
            x = torch.cat((x, v), 0)

        # If none remain process next image
        if not x.shape[0]:
            continue

        # Detections matrix nx6 (xyxy, conf, cls)
        box, cls, mask = x.split((4, nc, nm), 1)
        box = xywh2xyxy(box)  # center_x, center_y, width, height) to (x1, y1, x2, y2)
        if multi_label:
            i, j = (cls > conf_thres).nonzero(as_tuple=False).T
            x = torch.cat((box[i], x[i, 4 + j, None], j[:, None].float(), mask[i]), 1)
        else:  # best class only
            conf, j = cls.max(1, keepdim=True)
            x = torch.cat((box, conf, j.float(), mask), 1)[conf.view(-1) > conf_thres]

        # Filter by class
        if classes is not None:
            x = x[(x[:, 5:6] == torch.tensor(classes, device=x.device)).any(1)]

        # Apply finite constraint
        # if not torch.isfinite(x).all():
        #     x = x[torch.isfinite(x).all(1)]

        # Check shape
        n = x.shape[0]  # number of boxes
        if not n:  # no boxes
            continue
        x = x[x[:, 4].argsort(descending=True)[:max_nms]]  # sort by confidence and remove excess boxes

        # Batched NMS
        c = x[:, 5:6] * (0 if agnostic else max_wh)  # classes
        boxes, scores = x[:, :4] + c, x[:, 4]  # boxes (offset by class), scores
        i = torchvision.ops.nms(boxes, scores, iou_thres)  # NMS
        i = i[:max_det]  # limit detections
        if merge and (1 < n < 3E3):  # Merge NMS (boxes merged using weighted mean)
            # update boxes as boxes(i,4) = weights(i,n) * boxes(n,4)
            iou = box_iou(boxes[i], boxes) > iou_thres  # iou matrix
            weights = iou * scores[None]  # box weights
            x[i, :4] = torch.mm(weights, x[:, :4]).float() / weights.sum(1, keepdim=True)  # merged boxes
            if redundant:
                i = i[iou.sum(1) > 1]  # require redundancy

        output[xi] = x[i]
        if mps:
            output[xi] = output[xi].to(device)
        if (time.time() - t) > time_limit:
            break  # time limit exceeded

    return output


def box_iou(box1, box2, eps=1e-7):
    # https://github.com/pytorch/vision/blob/master/torchvision/ops/boxes.py
    """
    Return intersection-over-union (Jaccard index) of boxes.
    Both sets of boxes are expected to be in (x1, y1, x2, y2) format.
    Arguments:
        box1 (Tensor[N, 4])
        box2 (Tensor[M, 4])
    Returns:
        iou (Tensor[N, M]): the NxM matrix containing the pairwise
            IoU values for every element in boxes1 and boxes2
    """

    # inter(N,M) = (rb(N,M,2) - lt(N,M,2)).clamp(0).prod(2)
    (a1, a2), (b1, b2) = box1.unsqueeze(1).chunk(2, 2), box2.unsqueeze(0).chunk(2, 2)
    inter = (torch.min(a2, b2) - torch.max(a1, b1)).clamp(0).prod(2)

    # IoU = inter / (area1 + area2 - inter)
    return inter / ((a2 - a1).prod(2) + (b2 - b1).prod(2) - inter + eps)


def xywh2xyxy(x):
    # Convert nx4 boxes from [x, y, w, h] to [x1, y1, x2, y2] where xy1=top-left, xy2=bottom-right
    y = torch.zeros_like(x) if isinstance(
        x, torch.Tensor) else np.zeros_like(x)
    y[:, 0] = x[:, 0] - x[:, 2] / 2  # top left x
    y[:, 1] = x[:, 1] - x[:, 3] / 2  # top left y
    y[:, 2] = x[:, 0] + x[:, 2] / 2  # bottom right x
    y[:, 3] = x[:, 1] + x[:, 3] / 2  # bottom right y
    return y


def postprocess(orig_img_shape, processed_img_shape, preds):
    preds[:, :4] = scale_coords(
        processed_img_shape, preds[:, :4], orig_img_shape).round()
    return preds


def scale_coords(img1_shape, coords, img0_shape, ratio_pad=None):
    # Rescale coords (xyxy) from img1_shape to img0_shape
    if ratio_pad is None:  # calculate from img0_shape
        gain = max(img1_shape) / max(img0_shape)  # gain  = old / new
        pad = (img1_shape[1] - img0_shape[1] * gain) / \
            2, (img1_shape[0] - img0_shape[0] * gain) / 2  # wh padding
    else:
        gain = ratio_pad[0][0]
        pad = ratio_pad[1]

    coords[:, [0, 2]] -= pad[0]  # x padding
    coords[:, [1, 3]] -= pad[1]  # y padding
    coords[:, :4] /= gain
    clip_coords(coords, img0_shape)
    return coords


def clip_coords(boxes, img_shape):
    # Clip bounding xyxy bounding boxes to image shape (height, width)
    boxes[:, 0].clamp_(0, img_shape[1])  # x1
    boxes[:, 1].clamp_(0, img_shape[0])  # y1
    boxes[:, 2].clamp_(0, img_shape[1])  # x2
    boxes[:, 3].clamp_(0, img_shape[0])  # y2


def add_padding(left, top, width, height, image, padding=0.15):
    left = left - int(width * padding / 2)
    left = 0 if left < 0 else left

    top = top - int(height * padding)
    top = 0 if top < 0 else top

    width = width + (int(width * padding / 2) * 2)
    width = image.shape[1] if width > image.shape[1] else width

    height = height + (int(height * padding) * 2)
    height = image.shape[0] if height > image.shape[0] else height
    return left, top, width, height


def get_extracted_image(image, bounding_boxes, padding=False):
    extracted_images = []
    boxes = []

    for bb in bounding_boxes:
        left = int(bb[0])
        top = int(bb[1])
        width = int(bb[2] - left)
        height = int(bb[3] - top)
        if padding:
            left, top, width, height = add_padding(left, top, width, height, image)
        extracted_images.append(image[top: top + height, left: left + width])
        boxes.append([left, top, left + width, top + height])

    return extracted_images, boxes


class HostDeviceMem(object):
    def __init__(self, host_mem, device_mem):
        self.host = host_mem
        self.device = device_mem

    def __str__(self):
        return "Host:\n" + str(self.host) + "\nDevice:\n" + str(self.device)

    def __repr__(self):
        return self.__str__()


class YoloV8:
    def __init__(self, model_path, img_size=640, conf_thresh=0.4, iou_thresh=0.5, classes=None, padding=False):
        if model_path.split('.')[-1] == 'engine':
            self.object_detector = YoloV8Ultralytics(model_path, img_size, conf_thresh, iou_thresh, classes, padding)
        elif model_path.split('.')[-1] == 'onnx':
            self.object_detector = YoloV8Onnx(model_path, img_size, conf_thresh, iou_thresh, classes, padding)
        else:
            print('Wrong model')
            self.object_detector = None

    def detect(self, img, classes=None):
        return self.object_detector.detect(img, classes)
        
    def batch_detect(self, images, classes=None, conf_thresh=None):
        return self.object_detector.batch_detect(images, classes, conf_thresh)
    
    
class YoloV8Onnx:
    def __init__(self, model_path, img_size, conf_thresh=0.4, iou_thresh=0.5, classes=None, padding=False) -> None:
        self.padding = padding
        self.img_size = img_size
        self.conf_thresh = conf_thresh
        self.iou_thresh = iou_thresh
        self.classes = classes
        
        self._load_model(model_path)
        
        self.device = torch.device('cuda:0' if torch.cuda.is_available else 'cpu')
        self.fp16 = False
    
    def _load_model(self, path):
        self.sess = rt.InferenceSession(path, providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
        self.input_name = self.sess.get_inputs()[0].name
    
    def detect(self, img, classes=None):
        since = time.time()
        
        if classes is None:
            classes = self.classes
        
        processed_img = preprocess_image([img], self.img_size)

        preds = self.sess.run(None, {self.input_name: processed_img})[0]
        preds = torch.from_numpy(np.array(preds))
        preds = non_max_suppression(preds, self.conf_thresh, self.iou_thresh, classes=classes)

        if preds[0] is not None:
            preds = postprocess(img.shape, (self.img_size, self.img_size), preds[0])
            preds = preds.numpy()
            boxes = preds[:, :4].astype(np.int32)
            confs = preds[:, 4]
            classes = preds[:, 5].astype(np.int32)

            # Extract predicted images
            extracted_images, out_boxes = get_extracted_image(img, boxes, self.padding)

            return extracted_images, boxes, confs, classes, time.time() - since

        return np.array([]), np.array([]), np.array([]), np.array([]), time.time() - since
    
    def batch_detect(self, images, classes=None, conf_thresh=0.4):
        since = time.time()

        if classes is None:
            classes = self.classes
            
        if conf_thresh is None:
            conf_thresh = self.conf_thresh

        processed_images = preprocess_image(images, self.img_size)
        
        processed_images = torch.from_numpy(processed_images).to(self.device)
        if self.fp16 and processed_images.dtype != torch.float16:
            processed_images = processed_images.half()
        
        preds = self.sess.run(None, {self.input_name: processed_images.cpu().numpy()})[0]
        preds = torch.from_numpy(np.array(preds))
        preds = non_max_suppression(preds, conf_thresh, self.iou_thresh, classes=classes)

        boxes = [None] * len(images)
        confs = [None] * len(images)
        classes = [None] * len(images)
        extracted_images = [None] * len(images)
        for i, pred in enumerate(preds):
            if i < len(images):
                if pred is not None:
                    pred = postprocess(images[i].shape, (self.img_size, self.img_size), pred)
                    pred = pred.numpy()
                    boxes[i] = pred[:, :4].astype(np.int32)
                    confs[i] = pred[:, 4]
                    classes[i] = pred[:, 5].astype(np.int32)
                    
                    # Extract predicted images
                    extracted_image, out_boxes = get_extracted_image(images[i], boxes[i], self.padding)
                    extracted_images[i] = extracted_image

        return extracted_images, np.array(boxes), np.array(confs), np.array(classes), time.time() - since


try:
    # import pycuda.driver as cuda
    import tensorrt as trt
except:
    pass
    # logger.exception('Failed to import libraries')
class YoloV8Trt:
    
    def _load_engine(self, model_path):
        with open(model_path, 'rb') as f, trt.Runtime(self.trt_logger) as runtime:
            try:
                meta_len = int.from_bytes(f.read(4), byteorder='little')  # read metadata length
                metadata = json.loads(f.read(meta_len).decode('utf-8'))  # read metadata
            except UnicodeDecodeError:
                f.seek(0)
            return runtime.deserialize_cuda_engine(f.read())

    def _create_context(self):
        return self.engine.create_execution_context()

    def __init__(self, model_path, img_size=640, conf_thresh=0.4, iou_thresh=0.5, classes=None, padding=False):
        
        self.padding = padding
        self.img_size = img_size
        self.conf_thresh = conf_thresh
        self.iou_thresh = iou_thresh
        self.classes = classes

        self.trt_logger = trt.Logger(trt.Logger.INFO)
        self.engine = self._load_engine(model_path)
        self.context = self._create_context()
        self.allocate_buffers()
        
    def allocate_buffers(self):
        self.device = torch.device('cuda:0')
        Binding = namedtuple('Binding', ('name', 'dtype', 'shape', 'data', 'ptr'))
        
        self.bindings = OrderedDict()
        self.output_names = []
        self.fp16 = False  # default updated below
        self.dynamic = False
        for i in range(self.engine.num_bindings):
            name = self.engine.get_binding_name(i)
            dtype = trt.nptype(self.engine.get_binding_dtype(i))
            if self.engine.binding_is_input(i):
                if -1 in tuple(self.engine.get_binding_shape(i)):  # dynamic
                    self.dynamic = True
                    self.context.set_binding_shape(i, tuple(self.engine.get_profile_shape(0, i)[2]))
                if dtype == np.float16:
                    self.fp16 = True
            else:  # output
                self.output_names.append(name)
            shape = tuple(self.context.get_binding_shape(i))
            
            im = torch.from_numpy(np.empty(shape, dtype=dtype)).to(self.device)
            self.bindings[name] = Binding(name, dtype, shape, im, int(im.data_ptr()))
        self.binding_addrs = OrderedDict((n, d.ptr) for n, d in self.bindings.items())
        self.batch_size = self.bindings['images'].shape[0]  # if dynamic, this is instead max batch size
        

    def detect(self, img):
        since = time.time()
        processed_img = preprocess_image([img], self.img_size)

        self.inputs[0].host = processed_img
        preds = self.do_inference(
            context=self.context,
            bindings=self.bindings,
            inputs=self.inputs,
            outputs=self.outputs,
            stream=self.stream)[3]

        preds = torch.from_numpy(np.array(preds))
        preds = non_max_suppression(preds, self.conf_thresh, self.iou_thresh, classes=self.classes)

        if preds[0] is not None:
            preds = postprocess(img.shape, (self.img_size, self.img_size), preds[0])
            preds = preds.numpy()
            boxes = preds[:, :4].astype(np.int32)
            confs = preds[:, 4]
            classes = preds[:, 5].astype(np.int32)

            # Extract predicted images
            extracted_images, out_boxes = get_extracted_image(img, boxes, self.padding)

            return extracted_images, boxes, confs, classes, time.time() - since

        return np.array([]), np.array([]), np.array([]), np.array([]), time.time() - since
    
    def batch_detect(self, images, classes=None, conf_thresh=0.4):
        since = time.time()
        
        if classes is None:
            classes = self.classes
            
        if conf_thresh is None:
            conf_thresh = self.conf_thresh
        
        processed_images = preprocess_image(images, self.img_size)
        
        processed_images = torch.from_numpy(processed_images).to(self.device)
        if self.fp16 and processed_images.dtype != torch.float16:
            processed_images = processed_images.half()

        preds = []
        for i in range(0, len(processed_images), self.batch_size):
            batch = processed_images[i: i+self.batch_size]
            batch_pred = self.do_inference(batch)
            preds.append([bp.cpu().numpy() for bp in batch_pred][0])

        preds = torch.from_numpy(np.array(preds).reshape((len(processed_images), 84, 8400)))
        preds = non_max_suppression(preds, conf_thresh, self.iou_thresh, classes=classes)

        boxes = [None] * len(images)
        confs = [None] * len(images)
        classes = [None] * len(images)
        extracted_images = [None] * len(images)
        for i, pred in enumerate(preds):
            if i < len(images):
                if pred is not None:
                    pred = postprocess(images[i].shape, (self.img_size, self.img_size), pred)
                    pred = pred.cpu().numpy()
                    boxes[i] = pred[:, :4].astype(np.int32)
                    confs[i] = pred[:, 4]
                    classes[i] = pred[:, 5].astype(np.int32)
                    
                    # Extract predicted images
                    extracted_image, out_boxes = get_extracted_image(images[i], boxes[i], self.padding)
                    extracted_images[i] = extracted_image

        return extracted_images, boxes, confs, classes, time.time() - since
    
    def do_inference(self, inputs):
        if self.dynamic and inputs.shape != self.bindings['images'].shape:
            i = self.engine.get_binding_index('images')
            self.context.set_binding_shape(i, inputs.shape)
            self.bindings['images'] = self.bindings['images']._replace(shape=inputs.shape)
            for name in self.output_names:
                i = self.engine.get_binding_index(name)
                self.bindings[name].data.resize_(tuple(self.context.get_binding_shape(i)))
                
        s = self.bindings['images'].shape
        assert inputs.shape == s, f"input size {inputs.shape} {'>' if self.dynamic else 'not equal to'} max model size {s}"
        self.binding_addrs['images'] = int(inputs.data_ptr())
        self.context.execute_v2(list(self.binding_addrs.values()))
        return [self.bindings[x].data for x in sorted(self.output_names)]

class YoloV8Ultralytics:
    def __init__(self, model_path, img_size=640,
                 conf_thresh=0.4, iou_thresh=0.5,
                 classes=None, padding=False):
        """
        Initialize YOLO model for inference.
        
        Args:
            model_path: Path to model (.pt, .onnx, .engine)
            img_size: Inference resolution (imgsz)
            conf_thresh: Confidence threshold
            iou_thresh: IoU threshold for NMS
            classes: List of class indices to detect (None = all classes)
            padding: Whether to add padding to extracted images
        """
        # Initialize CUDA if available
        if torch.cuda.is_available():
            torch.cuda.init()
            torch.cuda.set_device(0)
        
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.model = YOLO(model_path)
        self.img_size = img_size
        self.conf_thresh = conf_thresh
        self.iou_thresh = iou_thresh
        self.classes = classes
        self.padding = padding
        
        # Create reusable dummy image for batch padding (much faster than copying)
        self._dummy_img = np.zeros((img_size, img_size, 3), dtype=np.uint8)       
            
    def detect(self, img, classes=None, conf_thresh=None):
        """
        img: single image as np.ndarray (H, W, 3) RGB or BGR.
             Ultralytics accepts both; if you want consistency, pass RGB.
        returns: extracted_images, boxes, confs, classes, det_time
        """
        since = time.time()

        if classes is None:
            classes = self.classes
        if conf_thresh is None:
            conf_thresh = self.conf_thresh

        # Ultralytics API
        results = self.model.predict(
            img,
            imgsz=self.img_size,
            conf=conf_thresh,
            iou=self.iou_thresh,
            classes=classes,       # None or list of class indices
            device=self.device,
            verbose=False
        )

        if not results:
            return (np.array([]), np.array([]),
                    np.array([]), np.array([]),
                    time.time() - since)

        r = results[0]

        if r.boxes is None or r.boxes.xyxy.numel() == 0:
            return (np.array([]), np.array([]),
                    np.array([]), np.array([]),
                    time.time() - since)

        # boxes/conf/classes are already in original image coordinates
        boxes = r.boxes.xyxy.cpu().numpy().astype(np.int32)   # (N, 4)
        confs = r.boxes.conf.cpu().numpy()                    # (N,)
        cls_ids = r.boxes.cls.cpu().numpy().astype(np.int32)  # (N,)

        # Use your existing cropping helper – note: we return original boxes,
        # not padded ones (same behavior as YoloV8Onnx.detect)
        extracted_images, _ = get_extracted_image(img, boxes, self.padding)

        return extracted_images, boxes, confs, cls_ids, time.time() - since

    def batch_detect(self, images, classes=None, conf_thresh=None):
        """
        images: list of np.ndarray images (H, W, 3)
        returns:
            extracted_images (list[list[np.ndarray]]),
            boxes (np.array of per-image (N_i,4) arrays or None),
            confs (np.array of per-image (N_i,) arrays or None),
            classes (np.array of per-image (N_i,) arrays or None),
            det_time
        """
        since = time.time()

        if classes is None:
            classes = self.classes
        if conf_thresh is None:
            conf_thresh = self.conf_thresh

        results = self.model.predict(
            images,
            imgsz=self.img_size,
            conf=conf_thresh,
            iou=self.iou_thresh,
            classes=classes,
            device=self.device,
            verbose=False,
            half=True
        )
        
        since_1 = time.time()

        n = len(images)
        extracted_images = [None] * n
        boxes = [None] * n
        confs = [None] * n
        all_classes = [None] * n

        for i, r in enumerate(results):
            if i >= n:
                break
            if r.boxes is None or r.boxes.xyxy.numel() == 0:
                continue

            b = r.boxes.xyxy.cpu().numpy().astype(np.int32)
            c = r.boxes.conf.cpu().numpy()
            k = r.boxes.cls.cpu().numpy().astype(np.int32)

            crop_imgs, _ = get_extracted_image(images[i], b, self.padding)

            extracted_images[i] = crop_imgs
            boxes[i] = b
            confs[i] = c
            all_classes[i] = k

        # Match your original YoloV8Onnx.batch_detect return types
        return (
            extracted_images,
            np.array(boxes, dtype=object),
            np.array(confs, dtype=object),
            np.array(all_classes, dtype=object),
            since_1 - since
        )

    def batch_detect_fixed_batch(self, images, classes=None, conf_thresh=None, batch_size=1):
        """
        Alternative batch detection for fixed-shape TensorRT engines.
        Processes images in chunks matching the engine's fixed batch size.
        
        Use this if your TensorRT engine was exported with a fixed batch size > 1.
        
        Args:
            images: List of np.ndarray images (H, W, 3)
            classes: Override default classes
            conf_thresh: Override default confidence threshold
            batch_size: Fixed batch size from TensorRT export (default: 1)
            
        Returns:
            Same as batch_detect()
        """
        since = time.time()

        if classes is None:
            classes = self.classes
        if conf_thresh is None:
            conf_thresh = self.conf_thresh

        n = len(images)
        if n == 0:
            return ([], np.array([]), np.array([]), np.array([]), 0.0)

        extracted_images = [None] * n
        boxes = [None] * n
        confs = [None] * n
        all_classes = [None] * n

        # Process in chunks of batch_size
        for start_idx in range(0, n, batch_size):
            end_idx = min(start_idx + batch_size, n)
            batch_images = images[start_idx:end_idx]
            actual_batch_size = len(batch_images)
            
            # Pad batch if needed (for fixed batch engines)
            if len(batch_images) < batch_size:
                # Pad with pre-created dummy images (zeros) - extremely fast!
                padding_needed = batch_size - len(batch_images)
                batch_images = batch_images + [self._dummy_img] * padding_needed
            
            # Run inference on batch
            results = self.model(
                batch_images,
                imgsz=self.img_size,
                conf=conf_thresh,
                iou=self.iou_thresh,
                classes=classes,
                device=self.device,
                verbose=False,
                half=True,
                stream=True
            )
            
            # Process results (only for actual images, skip dummy padding)
            for batch_idx, r in enumerate(results):
                global_idx = start_idx + batch_idx
                
                # Skip results from dummy padding images
                if batch_idx >= actual_batch_size or global_idx >= n:
                    break
                    
                if r.boxes is None or len(r.boxes) == 0:
                    continue

                b = r.boxes.xyxy.cpu().numpy().astype(np.int32)
                c = r.boxes.conf.cpu().numpy()
                k = r.boxes.cls.cpu().numpy().astype(np.int32)

                crop_imgs, _ = get_extracted_image(images[global_idx], b, self.padding)

                extracted_images[global_idx] = crop_imgs
                boxes[global_idx] = b
                confs[global_idx] = c
                all_classes[global_idx] = k

        return (
            extracted_images,
            np.array(boxes, dtype=object),
            np.array(confs, dtype=object),
            np.array(all_classes, dtype=object),
            time.time() - since
        )
    

if __name__ == "__main__":
    # from utility_functions import draw_rectangle_with_text
    
    classes = ['person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck', 'boat', 'traffic light',
        'fire hydrant', 'stop sign', 'parking meter', 'bench', 'bird', 'cat', 'dog', 'horse', 'sheep', 'cow',
        'elephant', 'bear', 'zebra', 'giraffe', 'backpack', 'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee',
        'skis', 'snowboard', 'sports ball', 'kite', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard',
        'tennis racket', 'bottle', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple',
        'sandwich', 'orange', 'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake', 'chair', 'couch',
        'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop', 'mouse', 'remote', 'keyboard', 'cell phone',
        'microwave', 'oven', 'toaster', 'sink', 'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy bear',
        'hair drier', 'toothbrush']
    
    model = YoloV8Onnx('./yolov8s.onnx', 320, classes=[0])
    
    # Warmup
    for _ in range(10):
        img = np.random.randn(320, 320, 3)
        det_images, det_boxes, det_confs, det_class, det_time = model.batch_detect([img, img])
        print(det_time)
    # exit(0)
        
    # cap = cv2.VideoCapture(0)

    # while cap.isOpened():
    #     status, frame = cap.read()
        
    #     if not status:
    #         break
        
    #     img = frame[:, :, ::-1]
    #     det_images, det_boxes, det_confs, det_classes, det_time = model.detect(img)
    #     print(det_time)
        
    #     for i in range(len(det_boxes)):
    #         x1, y1, x2, y2 = det_boxes[i]
            
    #         # Draw  box
    #         c1 = (x1, y1)
    #         c2 = (x2, y2)
            
    #         draw_rectangle_with_text(frame, c1, c2, (0, 200, 0), text=classes[det_classes[i]])
            
    #     # cv2.resize(frame, (1280, 720))
    #     cv2.imshow('frame', frame)
    #     if cv2.waitKey(1) & 0xFF == ord('q'):
    #         break
            
    # cv2.destroyAllWindows()
    # cap.releasse()
