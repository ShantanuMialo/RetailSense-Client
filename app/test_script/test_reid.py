import cv2
import numpy as np
from torchreid import PersonReID

person_reid = PersonReID('osnet_ain_x1_0_imagenet.onnx')

image1 = cv2.imread('./test1.jpg')
image2 = cv2.imread('./test4.jpg')

embeddings1, _ = person_reid.get_embeddings([image1])
embeddings2, _ = person_reid.get_embeddings([image2])

distances_data = person_reid.get_distance(embeddings1, embeddings2, 'cosine')[0]
index = np.argmin(distances_data)
distance = distances_data[index]

print('Distance between the two images:', distance)