import os
from process_data import ProcessData
import cv2
import numpy as np
obj = ProcessData()
input_dir = '/home/mialo/shanmu/retailsense/retailsense_client/RetailSense-Client/app/test_script/pairs'
print(f"input_dir - {input_dir}")

images = []
filepaths = []

for folder in os.listdir(input_dir):
    for filename in os.listdir(os.path.join(input_dir, folder)):    
        img = cv2.imread(os.path.join(input_dir, folder, filename))
        
        images.append(img)
        filepaths.append(filename) #os.path.join(input_dir, folder, filename)

print(f"Number of images: {len(images)}, Number of filepaths: {len(filepaths)}")

embeddings = obj.get_person_embeddings_person_crop(images)
print(f"Embeddings shape: {len(embeddings)}")

embeddings = np.array(embeddings)
print(f"embeddings - Embeddings converted to numpy array - {embeddings.shape}")

labels = obj.process_DBSCAN_clustering(embeddings, 0.2)
# labels = obj.process_Agglomerative_clustering(embeddings, 0.2)
# labels = obj.process_chinese_whispers_clustering(embeddings, 0.8)
# labels = obj.process_ensemble_clustering(embeddings, sim_threshold=0.70, k=2)

print(f"process_unique_person_embeddings - DBSCAN clustering completed - len - {len(labels)}, and unique persons - {len(set(labels))}")
print(f"labels - {labels}")

if not isinstance(labels, list):
    labels = labels.tolist()

for lab in set(labels):
    print(f"Cluster {lab} has {labels.count(lab)} images")
    print(f"Cluster {lab} has images: {[filepaths[i] for i in range(len(labels)) if labels[i] == lab]}")
    
    print()
    print()
