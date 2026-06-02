import os
import sys
import cv2
import shutil
import argparse
import numpy as np
from sklearn.cluster import DBSCAN, AgglomerativeClustering
from sklearn.preprocessing import normalize

# =====================================================================
# Path Setup: Ensures imports and models are found regardless of how run
# =====================================================================
current_dir = os.path.dirname(os.path.abspath(__file__))  # /app/test_script
app_dir = os.path.dirname(current_dir)                    # /app
root_dir = os.path.dirname(app_dir)                       # / (project root)

for path in [root_dir, app_dir, current_dir]:
    if path not in sys.path:
        sys.path.insert(0, path)

# Import models from the codebase
try:
    from models.yolov8 import YoloV8 as ObjectDetector
    from models.torchreid import PersonReID
except ImportError:
    try:
        from app.models.yolov8 import YoloV8 as ObjectDetector
        from app.models.torchreid import PersonReID
    except ImportError as e:
        print(f"[-] Error: Could not import models.yolo or models.torchreid. {e}")
        print("Please run this script from the project root or the app directory.")
        sys.path.append(os.path.join(os.getcwd(), 'app'))
        from models.yolov8 import YoloV8 as ObjectDetector
        from models.torchreid import PersonReID

# =====================================================================
# Configuration
# =====================================================================
# Define model paths dynamically
YOLO_MODEL_PATH = None
REID_MODEL_PATH = None

# Search paths for the models
yolo_search_paths = [
    './frozen_models/yolov8s_img640_dynamic_ultralytics.onnx'
]

reid_search_paths = [
    os.path.join(app_dir, 'frozen_models', 'osnet_ain_x1_0_imagenet.onnx'),
    os.path.join(root_dir, 'frozen_models', 'osnet_ain_x1_0_imagenet.onnx'),
    'frozen_models/osnet_ain_x1_0_imagenet.onnx',
    'app/frozen_models/osnet_ain_x1_0_imagenet.onnx'
]

for p in yolo_search_paths:
    if os.path.exists(p):
        YOLO_MODEL_PATH = p
        break

for p in reid_search_paths:
    if os.path.exists(p):
        REID_MODEL_PATH = p
        break

if not YOLO_MODEL_PATH or not os.path.exists(YOLO_MODEL_PATH):
    print("[-] Warning: yolov5s.onnx not found at standard search paths.")
    YOLO_MODEL_PATH = 'app/frozen_models/yolov5s.onnx'

if not REID_MODEL_PATH or not os.path.exists(REID_MODEL_PATH):
    print("[-] Warning: osnet_ain_x1_0_imagenet.onnx not found at standard search paths.")
    REID_MODEL_PATH = 'app/frozen_models/osnet_ain_x1_0_imagenet.onnx'

# Folders
INPUT_DIR = '/home/mahir/workspace/RetailSense/RetailSense-Client/app/data/Indira_nagar'
OUTPUT_DIR = '/home/mahir/workspace/RetailSense/RetailSense-Client/app/data/Indira_nagar_clustered'

# DBSCAN params from process_data.py
DBSCAN_EPS = 0.25  # Cosine distance threshold

# Agglomerative params from process_data.py
AGGLOMERATIVE_THRESHOLD = 0.3

def analyze_cluster_distances(norm_embeddings, labels, clustering_name):
    """
    Computes and reports pairwise cosine distances within each cluster.
    """
    print("=" * 80)
    print(f"       {clustering_name.upper()} INTRA-CLUSTER DISTANCE ANALYSIS       ")
    print("=" * 80)
    
    unique_labels = sorted(list(set(labels)))
    all_intra_distances = []
    
    # Header for the table
    print("+" + "-" * 15 + "+" + "-" * 10 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+")
    print("| Cluster ID     | Size     | Mean   | Median | Min    | Max    | StdDev |")
    print("+" + "-" * 15 + "+" + "-" * 10 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+")
    
    for label in unique_labels:
        # Special handling for DBSCAN noise label -1
        if label == -1:
            indices = np.where(labels == label)[0]
            print(f"| Noise ({label:<6}) | {len(indices):>8} |        |        |        |        |        |")
            continue
            
        indices = np.where(labels == label)[0]
        if len(indices) < 2:
            print(f"| Cluster {label:<6} | {len(indices):>8} |        |        |        |        |        |")
            continue
            
        cluster_embs = norm_embeddings[indices]
        
        # Compute all pairwise cosine distances within this cluster
        sim = np.dot(cluster_embs, cluster_embs.T)
        triu_indices = np.triu_indices(len(indices), k=1)
        distances = 1.0 - sim[triu_indices]
        distances = np.clip(distances, 0.0, 2.0)
        
        all_intra_distances.extend(distances)
        
        mean_d = np.mean(distances)
        med_d = np.median(distances)
        min_d = np.min(distances)
        max_d = np.max(distances)
        std_d = np.std(distances)
        
        print(f"| Cluster {label:<6} | {len(indices):>8} | {mean_d:.4f} | {med_d:.4f} | {min_d:.4f} | {max_d:.4f} | {std_d:.4f} |")
        
    print("+" + "-" * 15 + "+" + "-" * 10 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+")
    
    if all_intra_distances:
        all_intra_distances = np.array(all_intra_distances)
        overall_mean = np.mean(all_intra_distances)
        overall_med = np.median(all_intra_distances)
        overall_min = np.min(all_intra_distances)
        overall_max = np.max(all_intra_distances)
        overall_std = np.std(all_intra_distances)
        print(f"| OVERALL        | {len(all_intra_distances):>4} pairs | {overall_mean:.4f} | {overall_med:.4f} | {overall_min:.4f} | {overall_max:.4f} | {overall_std:.4f} |")
        print("+" + "-" * 15 + "+" + "-" * 10 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+" + "-" * 8 + "+")
    else:
        print("[-] No clusters with size >= 2 found to calculate intra-cluster distances.")
    print("=" * 80 + "\n")


def check_and_refine_clusters(norm_embeddings, labels, cropped_metadata, threshold=0.75, strategy='remove'):
    """
    Checks cluster purity by computing cosine similarity of each member to the cluster centroid.
    If similarity < threshold, the member is marked as suspicious.
    
    Strategies:
      - 'remove': Moves suspicious members to their own singleton clusters (new unique label).
      - 'recluster': Re-runs mini AgglomerativeClustering on the cluster elements with a tighter threshold.
    """
    refined_labels = labels.copy()
    
    # Noise label in DBSCAN is -1. Max label should exclude noise.
    valid_labels = [l for l in labels if l != -1]
    next_new_label = max(valid_labels) + 1 if len(valid_labels) > 0 else 0
    
    unique_labels = sorted(list(set(labels)))
    suspicious_count = 0
    
    print("=" * 80)
    print(f"     CLUSTER PURITY CHECK & REFINEMENT (Similarity Threshold: {threshold})     ")
    print("=" * 80)
    
    for label in unique_labels:
        if label == -1:
            continue
            
        indices = np.where(labels == label)[0]
        if len(indices) < 2:
            continue
            
        cluster_embs = norm_embeddings[indices]
        
        # Calculate cluster centroid
        centroid = np.mean(cluster_embs, axis=0)
        centroid_norm = np.linalg.norm(centroid)
        if centroid_norm == 0:
            continue
        centroid = centroid / centroid_norm
        
        # Cosine similarity to centroid
        similarities = np.dot(cluster_embs, centroid)
        
        suspicious_indices_in_cluster = np.where(similarities < threshold)[0]
        
        if len(suspicious_indices_in_cluster) > 0:
            print(f"\n[!] Cluster {label} ({len(indices)} members) is IMPURE!")
            print(f"    Centroid similarities: {['{:.4f}'.format(s) for s in similarities]}")
            
            for idx_in_c in suspicious_indices_in_cluster:
                global_idx = indices[idx_in_c]
                meta = cropped_metadata[global_idx]
                sim = similarities[idx_in_c]
                print(f"    --> Member (Crop {meta['id']} from {meta['source_file']}) is suspicious (Similarity: {sim:.4f} < {threshold})")
                suspicious_count += 1
                
            if strategy == 'remove':
                # Move each suspicious member to its own singleton cluster
                for idx_in_c in suspicious_indices_in_cluster:
                    global_idx = indices[idx_in_c]
                    refined_labels[global_idx] = next_new_label
                    next_new_label += 1
                print(f"    [+] Refinement: Moved suspicious members to new unique singleton clusters.")
                
            elif strategy == 'recluster':
                # Re-cluster this entire group of elements using AgglomerativeClustering with a tighter threshold
                from sklearn.cluster import AgglomerativeClustering
                tighter_dist_threshold = 1.0 - (threshold + 0.05)
                tighter_dist_threshold = max(0.05, tighter_dist_threshold)
                
                mini_agg = AgglomerativeClustering(
                    n_clusters=None,
                    distance_threshold=tighter_dist_threshold,
                    metric='cosine',
                    linkage='average'
                )
                mini_labels = mini_agg.fit_predict(cluster_embs)
                
                # Re-map mini labels to global labels
                mini_label_mapping = {}
                for mini_l in set(mini_labels):
                    mini_label_mapping[mini_l] = next_new_label
                    next_new_label += 1
                    
                for idx_in_c, mini_l in enumerate(mini_labels):
                    global_idx = indices[idx_in_c]
                    refined_labels[global_idx] = mini_label_mapping[mini_l]
                
                print(f"    [+] Refinement: Re-clustered into {len(set(mini_labels))} clean sub-clusters.")
                
        else:
            # Cluster is pure
            pass
            
    print("\n" + "=" * 80)
    print(f"PURITY CHECK SUMMARY: Found {suspicious_count} suspicious crops across all clusters.")
    print("=" * 80 + "\n")
    
    return refined_labels


# =====================================================================
# Main Pipeline (Clustering)
# =====================================================================
def run_clustering_pipeline(purity_threshold=0.75, purity_strategy='remove'):
    print("=" * 70)
    print("          RetailSense Person Detection & Clustering Test Script          ")
    print("=" * 70)
    print(f"YOLOv5 Model Path: {YOLO_MODEL_PATH}")
    print(f"Person Re-ID Path: {REID_MODEL_PATH}")
    print(f"Input Directory:   {INPUT_DIR}")
    print(f"Output Directory:  {OUTPUT_DIR}")
    print("=" * 70)

    # 1. Setup Folders
    if not os.path.exists(INPUT_DIR):
        os.makedirs(INPUT_DIR)
        print(f"[+] Created '{INPUT_DIR}' directory.")
        print("    --> Please place your person images inside this folder and run the script again!")
        print("    --> Exiting for now so you can add images.")
        return

    # Check if input directory is empty
    input_files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    if not input_files:
        print(f"[-] No image files found in '{INPUT_DIR}'.")
        print("    --> Please copy some images (.png, .jpg, .jpeg) containing people into that folder first!")
        return

    # Clear previous outputs
    if os.path.exists(OUTPUT_DIR):
        shutil.rmtree(OUTPUT_DIR)
    os.makedirs(OUTPUT_DIR)

    # 2. Initialize Models
    print("[*] Loading YOLOv5 Person Detector...")
    try:
        # Class 0 represents 'person' in COCO dataset
        detector = ObjectDetector(YOLO_MODEL_PATH, img_size=640, classes=[0])
    except Exception as e:
        print(f"[-] Failed to load YOLO detector: {e}")
        return

    print("[*] Loading OSNet Person Re-ID Model...")
    try:
        reid = PersonReID(REID_MODEL_PATH)
    except Exception as e:
        print(f"[-] Failed to load Person Re-ID model: {e}")
        return

    # 3. Detect and Crop Persons
    cropped_persons = []       # List of cropped person images (numpy arrays)
    cropped_metadata = []      # List of metadata dicts corresponding to each crop
    
    print(f"\n[*] Step 1: Detecting and cropping people from {len(input_files)} images...")
    
    crop_counter = 0
    for filename in sorted(input_files):
        img_path = os.path.join(INPUT_DIR, filename)
        image = cv2.imread(img_path)
        if image is None:
            print(f"    [-] Could not read image: {filename}")
            continue

        # YOLO expects RGB images internally but OpenCV loads BGR
        # ObjectDetector class will internally process, but let's pass the BGR image 
        # (YoloOnnx.detect converts to RGB inside via preprocess_image)
        try:
            # detect returns: extracted_images, boxes, confs, classes, time_taken
            image = image[:,:,::-1]
            extracted_imgs, boxes, confs, classes, _ = detector.detect(image)
        except Exception as e:
            print(f"    [-] Error running detector on {filename}: {e}")
            continue

        if len(extracted_imgs) == 0 or extracted_imgs is None:
            print(f"    [-] No persons detected in {filename}")
            continue

        print(f"    [+] Found {len(extracted_imgs)} person(s) in {filename}")
        
        for idx, (person_img, box, conf) in enumerate(zip(extracted_imgs, boxes, confs)):
            if person_img is None or person_img.size == 0:
                continue
            
            crop_counter += 1
            cropped_persons.append(person_img)
            cropped_metadata.append({
                'id': crop_counter,
                'source_file': filename,
                'box': box.tolist() if hasattr(box, 'tolist') else list(box),
                'confidence': float(conf),
                'original_image': image.copy()
            })

    if not cropped_persons:
        print("\n[-] No persons were successfully detected or cropped from the images.")
        return

    print(f"\n[+] Total person crops extracted: {len(cropped_persons)}")

    # 4. Generate Embeddings for each crop
    print("\n[*] Step 2: Generating Re-ID feature embeddings...")
    embeddings = []
    
    for idx, (person_img, meta) in enumerate(zip(cropped_persons, cropped_metadata)):
        try:
            # Convert crop to RGB for the ReID model
            # Note: process_data.py does frame[y1:y2, x1:x2][:, :, ::-1] to convert BGR to RGB
            rgb_crop = person_img[:, :, ::-1] if person_img.ndim == 3 else person_img
            
            # get_embeddings returns shape (batch_size, 512)
            crop_embeddings, _ = reid.get_embeddings([rgb_crop])
            emb = crop_embeddings[0]
            embeddings.append(emb)
        except Exception as e:
            print(f"    [-] Error generating embedding for crop {meta['id']} from {meta['source_file']}: {e}")
            # Add a zero vector placeholder so indexes align, but we'll filter them out
            embeddings.append(np.zeros(512))

    embeddings = np.array(embeddings)

    # Filter out any failed embeddings
    valid_indices = [i for i, emb in enumerate(embeddings) if not np.all(emb == 0)]
    if not valid_indices:
        print("[-] Error: No valid embeddings were generated.")
        return

    embeddings = embeddings[valid_indices]
    cropped_persons = [cropped_persons[i] for i in valid_indices]
    cropped_metadata = [cropped_metadata[i] for i in valid_indices]

    # Normalize embeddings to L2 norm (unit sphere) for Cosine Distance calculations
    # Note: process_data.py uses normalize(embeddings, norm='l2')
    norm_embeddings = normalize(embeddings, norm='l2')

    # 5. Perform DBSCAN Clustering
    print("\n[*] Step 3: Performing DBSCAN Clustering...")
    print(f"    Parameters: eps={DBSCAN_EPS}, min_samples=1, metric='cosine'")
    
    dbscan = DBSCAN(eps=DBSCAN_EPS, min_samples=1, metric='cosine')
    dbscan_labels = dbscan.fit_predict(norm_embeddings)
    
    unique_dbscan_persons = len(set(dbscan_labels))
    print(f"    [+] DBSCAN found {unique_dbscan_persons} unique person(s).")
    print(f"    [+] Cluster assignments: {dbscan_labels}")

    # 6. Perform Agglomerative Clustering (For comparison)
    print("\n[*] Step 4: Performing Agglomerative (Hierarchical) Clustering...")
    print(f"    Parameters: distance_threshold={AGGLOMERATIVE_THRESHOLD}, metric='cosine', linkage='average'")
    
    agg = AgglomerativeClustering(
        n_clusters=None,
        distance_threshold=AGGLOMERATIVE_THRESHOLD,
        metric='cosine',
        linkage='average'
    )
    agg_labels = agg.fit_predict(norm_embeddings)
    
    unique_agg_persons = len(set(agg_labels))
    print(f"    [+] Agglomerative clustering found {unique_agg_persons} unique person(s).")
    print(f"    [+] Cluster assignments: {agg_labels}")

    # 6.5 Run Cluster Purity Check & Refinement
    print("\n[*] Step 4.5: Checking Cluster Purity and Refining...")
    
    print("\n--- DBSCAN Purity Check ---")
    dbscan_labels_refined = check_and_refine_clusters(
        norm_embeddings, dbscan_labels, cropped_metadata, 
        threshold=purity_threshold, strategy=purity_strategy
    )
    unique_dbscan_persons_refined = len(set(dbscan_labels_refined))
    
    print("\n--- Agglomerative Purity Check ---")
    agg_labels_refined = check_and_refine_clusters(
        norm_embeddings, agg_labels, cropped_metadata, 
        threshold=purity_threshold, strategy=purity_strategy
    )
    unique_agg_persons_refined = len(set(agg_labels_refined))

    # 7. Save Clustered Crops to disk for visual verification
    print(f"\n[*] Step 5: Saving clustered crops to '{OUTPUT_DIR}'...")
    
    # Save DBSCAN results (original)
    dbscan_out_dir = os.path.join(OUTPUT_DIR, 'dbscan')
    os.makedirs(dbscan_out_dir, exist_ok=True)
    for label in set(dbscan_labels):
        cluster_dir = os.path.join(dbscan_out_dir, f"person_{label}")
        os.makedirs(cluster_dir, exist_ok=True)
    for idx, (label, crop, meta) in enumerate(zip(dbscan_labels, cropped_persons, cropped_metadata)):
        crop_filename = f"crop_{meta['id']}_from_{os.path.splitext(meta['source_file'])[0]}.png"
        cv2.imwrite(os.path.join(dbscan_out_dir, f"person_{label}", crop_filename), crop)

    # Save DBSCAN results (refined)
    dbscan_ref_out_dir = os.path.join(OUTPUT_DIR, 'dbscan_refined')
    os.makedirs(dbscan_ref_out_dir, exist_ok=True)
    for label in set(dbscan_labels_refined):
        cluster_dir = os.path.join(dbscan_ref_out_dir, f"person_{label}")
        os.makedirs(cluster_dir, exist_ok=True)
    for idx, (label, crop, meta) in enumerate(zip(dbscan_labels_refined, cropped_persons, cropped_metadata)):
        crop_filename = f"crop_{meta['id']}_from_{os.path.splitext(meta['source_file'])[0]}.png"
        cv2.imwrite(os.path.join(dbscan_ref_out_dir, f"person_{label}", crop_filename), crop)

    # Save Agglomerative results (original)
    agg_out_dir = os.path.join(OUTPUT_DIR, 'agglomerative')
    os.makedirs(agg_out_dir, exist_ok=True)
    for label in set(agg_labels):
        cluster_dir = os.path.join(agg_out_dir, f"person_{label}")
        os.makedirs(cluster_dir, exist_ok=True)
    for idx, (label, crop, meta) in enumerate(zip(agg_labels, cropped_persons, cropped_metadata)):
        crop_filename = f"crop_{meta['id']}_from_{os.path.splitext(meta['source_file'])[0]}.png"
        cv2.imwrite(os.path.join(agg_out_dir, f"person_{label}", crop_filename), crop)

    # Save Agglomerative results (refined)
    agg_ref_out_dir = os.path.join(OUTPUT_DIR, 'agglomerative_refined')
    os.makedirs(agg_ref_out_dir, exist_ok=True)
    for label in set(agg_labels_refined):
        cluster_dir = os.path.join(agg_ref_out_dir, f"person_{label}")
        os.makedirs(cluster_dir, exist_ok=True)
    for idx, (label, crop, meta) in enumerate(zip(agg_labels_refined, cropped_persons, cropped_metadata)):
        crop_filename = f"crop_{meta['id']}_from_{os.path.splitext(meta['source_file'])[0]}.png"
        cv2.imwrite(os.path.join(agg_ref_out_dir, f"person_{label}", crop_filename), crop)

    # 8. Analyze Intra-Cluster Distances (Before & After)
    print()
    analyze_cluster_distances(norm_embeddings, dbscan_labels, "DBSCAN (Before Refinement)")
    analyze_cluster_distances(norm_embeddings, dbscan_labels_refined, "DBSCAN (Refined)")
    analyze_cluster_distances(norm_embeddings, agg_labels, "Agglomerative (Before Refinement)")
    analyze_cluster_distances(norm_embeddings, agg_labels_refined, "Agglomerative (Refined)")

    print("\n" + "=" * 70)
    print("                              RESULTS SUMMARY                             ")
    print("=" * 70)
    print(f"Total person crops processed:        {len(cropped_persons)}")
    print(f"DBSCAN Unique Persons (Original):    {unique_dbscan_persons}")
    print(f"DBSCAN Unique Persons (Refined):     {unique_dbscan_persons_refined}")
    print(f"Agglomerative Persons (Original):    {unique_agg_persons}")
    print(f"Agglomerative Persons (Refined):     {unique_agg_persons_refined}")
    print("=" * 70)
    print(f"[+] Success! Cropped results have been saved to:")
    print(f"    --> Original: {dbscan_out_dir} & {agg_out_dir}")
    print(f"    --> Refined:  {dbscan_ref_out_dir} & {agg_ref_out_dir}")
    print("Open these folders to see how the purity checks resolved wrong merges!")
    print("=" * 70)

# =====================================================================
# Analysis Pipeline: Compare Crop Folders
# =====================================================================

def load_and_embed_folder(folder_path, reid_model):
    """
    Scans folder_path for subfolders (each representing a person).
    Loads images in each subfolder, generates normalized Re-ID embeddings.
    Returns:
        dict: {person_name: norm_embeddings_array}
        dict: {person_name: list_of_image_paths}
    """
    if not os.path.exists(folder_path):
        print(f"[-] Error: Folder '{folder_path}' does not exist.")
        return None, None

    person_embeddings = {}
    person_image_paths = {}
    
    print(f"[*] Scanning '{folder_path}'...")
    
    total_images_loaded = 0
    
    person_dir = folder_path
    valid_exts = ('.png', '.jpg', '.jpeg', '.bmp', '.tiff')
    img_files = [f for f in os.listdir(person_dir) if f.lower().endswith(valid_exts)]
    img_files = sorted(img_files)
    
    embeddings_list = []
    paths_list = []
        
    for f in img_files:
        img_path = os.path.join(person_dir, f)
        image = cv2.imread(img_path)
        if image is None:
            print(f"    [-] Warning: Could not read image '{img_path}'. Skipping.")
            continue
        
        try:
            # Convert to RGB (ReID expects RGB)
            rgb_crop = image[:,:,::-1]
            # get_embeddings returns shape (batch_size, 512)

            crop_embeddings, _ = reid_model.get_embeddings([rgb_crop])
            emb = crop_embeddings[0]
            embeddings_list.append(emb)
            paths_list.append(img_path)
            total_images_loaded += 1
        except Exception as e:
            print(f"    [-] Error generating embedding for '{img_path}': {e}")
                
    if embeddings_list:
        # L2 normalize them
        embeddings_arr = np.array(embeddings_list)
        norm_emb = normalize(embeddings_arr, norm='l2')
        person_embeddings[folder_path] = norm_emb
        person_image_paths[folder_path] = paths_list
            
    print(f"    [+] Successfully processed {total_images_loaded} images across {len(person_embeddings)} non-empty identities.")
    return person_embeddings, person_image_paths


def get_pairwise_distances(emb1, emb2=None):
    """
    If emb2 is None: computes pairwise distances between unique elements in emb1 (excluding self-distance).
    If emb2 is provided: computes all pairwise distances between elements of emb1 and emb2.
    Returns:
        np.array of distances (1D array)
    """
    if emb2 is None:
        n = len(emb1)
        if n < 2:
            return np.array([])
        # Dot products between all pairs
        sim = np.dot(emb1, emb1.T)  # Shape (N, N)
        triu_indices = np.triu_indices(n, k=1)
        distances = 1.0 - sim[triu_indices]
        # Keep distances bounded within [0, 2] in case of float inaccuracy
        return np.clip(distances, 0.0, 2.0)
    else:
        # All pairwise comparisons between emb1 and emb2
        sim = np.dot(emb1, emb2.T)  # Shape (N, M)
        distances = 1.0 - sim.flatten()
        return np.clip(distances, 0.0, 2.0)


def get_stats(distances):
    """Compiles basic stats for a 1D array of distances."""
    if len(distances) == 0:
        return {
            'count': 0, 'mean': float('nan'), 'median': float('nan'),
            'min': float('nan'), 'max': float('nan'), 'std': float('nan')
        }
    return {
        'count': len(distances),
        'mean': float(np.mean(distances)),
        'median': float(np.median(distances)),
        'min': float(np.min(distances)),
        'max': float(np.max(distances)),
        'std': float(np.std(distances))
    }


def generate_pairwise_distances_table(folder_path, embeddings, paths):
    """
    Computes and generates a table of pairwise distances between all images in the folder.
    """
    n = len(embeddings)
    if n < 2:
        return f"\n[-] Folder '{folder_path}' has less than 2 images. Cannot compute pairwise distances.\n"
    
    basenames = [os.path.basename(p) for p in paths]
    max_len = max(max(len(b) for b in basenames), 10)
    
    table_lines = []
    table_lines.append(f"\nPAIRWISE DISTANCES WITHIN FOLDER: {folder_path}")
    
    separator = "+" + "-" * (max_len + 2) + "+" + "-" * (max_len + 2) + "+" + "-" * 10 + "+"
    table_lines.append(separator)
    table_lines.append(f"| {'Image 1':<{max_len}} | {'Image 2':<{max_len}} | {'Distance':<8} |")
    table_lines.append(separator)
    
    sim = np.dot(embeddings, embeddings.T)
    for i in range(n):
        for j in range(i + 1, n):
            dist = 1.0 - sim[i, j]
            dist = np.clip(dist, 0.0, 2.0)
            img1 = basenames[i]
            img2 = basenames[j]
            table_lines.append(f"| {img1:<{max_len}} | {img2:<{max_len}} | {dist:.4f}   |")
            
    table_lines.append(separator)
    return "\n".join(table_lines)


def generate_cross_folder_pairwise_distances_table(folder1, folder2, embeddings1, paths1, embeddings2, paths2):
    """
    Computes and generates a table of pairwise distances between all images in folder1 and all images in folder2.
    """
    n1 = len(embeddings1)
    n2 = len(embeddings2)
    if n1 == 0 or n2 == 0:
        return f"\n[-] Cannot compute cross-folder distances: one of the folders is empty.\n"
        
    basenames1 = [os.path.basename(p) for p in paths1]
    basenames2 = [os.path.basename(p) for p in paths2]
    
    max_len1 = max(max(len(b) for b in basenames1), 10)
    max_len2 = max(max(len(b) for b in basenames2), 10)
    
    table_lines = []
    table_lines.append(f"\nCROSS-FOLDER PAIRWISE DISTANCES BETWEEN: {folder1} AND {folder2}")
    
    separator = "+" + "-" * (max_len1 + 2) + "+" + "-" * (max_len2 + 2) + "+" + "-" * 10 + "+"
    table_lines.append(separator)
    table_lines.append(f"| {'Image from Folder 1':<{max_len1}} | {'Image from Folder 2':<{max_len2}} | {'Distance':<8} |")
    table_lines.append(separator)
    
    # Sim shape (n1, n2)
    sim = np.dot(embeddings1, embeddings2.T)
    for i in range(n1):
        for j in range(n2):
            dist = 1.0 - sim[i, j]
            dist = np.clip(dist, 0.0, 2.0)
            img1 = basenames1[i]
            img2 = basenames2[j]
            table_lines.append(f"| {img1:<{max_len1}} | {img2:<{max_len2}} | {dist:.4f}   |")
            
    table_lines.append(separator)
    return "\n".join(table_lines)


def run_distance_analysis(folder1, folder2, output_report_path=None):
    print("=" * 70)
    print("          RetailSense Person Re-ID Distance Analysis Pipeline          ")
    print("=" * 70)
    print(f"Person Re-ID Path: {REID_MODEL_PATH}")
    print(f"Folder 1:          {folder1}")
    print(f"Folder 2:          {folder2}")
    if output_report_path:
        print(f"Output Report:     {output_report_path}")
    print("=" * 70)

    # 1. Initialize OSNet Re-ID
    print("[*] Loading OSNet Person Re-ID Model...")
    try:
        reid = PersonReID(REID_MODEL_PATH)
    except Exception as e:
        print(f"[-] Failed to load Person Re-ID model: {e}")
        return

    # 2. Load and Embed Crops
    print("\n[*] Processing Folder 1...")
    emb1, paths1 = load_and_embed_folder(folder1, reid)
    if not emb1:
        print("[-] Error: No valid embeddings generated from Folder 1.")
        return

    print("\n[*] Processing Folder 2...")
    emb2, paths2 = load_and_embed_folder(folder2, reid)
    if not emb2:
        print("[-] Error: No valid embeddings generated from Folder 2.")
        return

    # 3. Analyze Distances
    print("\n[*] Running distance analysis calculations...")

    # Same Person (Cross-Folder)
    same_cross_dists = []
    matched_identities = []
    for person in emb1:
        if person in emb2:
            dists = get_pairwise_distances(emb1[person], emb2[person])
            same_cross_dists.extend(dists)
            matched_identities.append(person)

    # Same Person (Intra-Folder 1)
    same_intra1_dists = []
    for person in emb1:
        dists = get_pairwise_distances(emb1[person], None)
        same_intra1_dists.extend(dists)

    # Same Person (Intra-Folder 2)
    same_intra2_dists = []
    for person in emb2:
        dists = get_pairwise_distances(emb2[person], None)
        same_intra2_dists.extend(dists)

    # Different People (Cross-Folder)
    diff_cross_dists = []
    for person1 in emb1:
        for person2 in emb2:
            if person1 != person2:
                dists = get_pairwise_distances(emb1[person1], emb2[person2])
                diff_cross_dists.extend(dists)

    # Different People (Intra-Folder 1)
    diff_intra1_dists = []
    people1 = list(emb1.keys())
    for i in range(len(people1)):
        for j in range(i + 1, len(people1)):
            dists = get_pairwise_distances(emb1[people1[i]], emb1[people1[j]])
            diff_intra1_dists.extend(dists)

    # Different People (Intra-Folder 2)
    diff_intra2_dists = []
    people2 = list(emb2.keys())
    for i in range(len(people2)):
        for j in range(i + 1, len(people2)):
            dists = get_pairwise_distances(emb2[people2[i]], emb2[people2[j]])
            diff_intra2_dists.extend(dists)

    # Convert lists to numpy arrays
    same_cross_dists = np.array(same_cross_dists)
    same_intra1_dists = np.array(same_intra1_dists)
    same_intra2_dists = np.array(same_intra2_dists)
    diff_cross_dists = np.array(diff_cross_dists)
    diff_intra1_dists = np.array(diff_intra1_dists)
    diff_intra2_dists = np.array(diff_intra2_dists)

    # Compute Stats
    stats_same_cross = get_stats(same_cross_dists)
    stats_same_intra1 = get_stats(same_intra1_dists)
    stats_same_intra2 = get_stats(same_intra2_dists)
    stats_diff_cross = get_stats(diff_cross_dists)
    stats_diff_intra1 = get_stats(diff_intra1_dists)
    stats_diff_intra2 = get_stats(diff_intra2_dists)

    # Compile report text
    report = []
    report.append("=" * 80)
    report.append("                       PERSON RE-ID DISTANCE ANALYSIS REPORT                    ")
    report.append("=" * 80)
    report.append(f"Folder 1 Path: {folder1}")
    report.append(f"Folder 2 Path: {folder2}")
    report.append(f"Identities in Folder 1: {len(emb1)}")
    report.append(f"Identities in Folder 2: {len(emb2)}")
    report.append(f"Matched Identities:     {len(matched_identities)} ({', '.join(matched_identities)})")
    report.append("=" * 80)
    report.append("\n" + "SUMMARY STATISTICS TABLE".center(80))
    report.append("+" + "-" * 36 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+")
    report.append("| Comparison Category                | Pairs | Mean  | Median| Min   | Max   | StdDev|")
    report.append("+" + "-" * 36 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+")
    
    for label, stat in [
        ("Same Person, Cross-Folder", stats_same_cross),
        ("Same Person, Intra-Folder 1", stats_same_intra1),
        ("Same Person, Intra-Folder 2", stats_same_intra2),
        ("Different People, Cross-Folder", stats_diff_cross),
        ("Different People, Intra-Folder 1", stats_diff_intra1),
        ("Different People, Intra-Folder 2", stats_diff_intra2)
    ]:
        p_str = f"{stat['count']}" if stat['count'] > 0 else "N/A"
        mean_str = f"{stat['mean']:.4f}" if not np.isnan(stat['mean']) else "N/A"
        med_str = f"{stat['median']:.4f}" if not np.isnan(stat['median']) else "N/A"
        min_str = f"{stat['min']:.4f}" if not np.isnan(stat['min']) else "N/A"
        max_str = f"{stat['max']:.4f}" if not np.isnan(stat['max']) else "N/A"
        std_str = f"{stat['std']:.4f}" if not np.isnan(stat['std']) else "N/A"
        report.append(f"| {label:<34} | {p_str:>5} | {mean_str:>5} | {med_str:>5} | {min_str:>5} | {max_str:>5} | {std_str:>5} |")
        
    report.append("+" + "-" * 36 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+" + "-" * 7 + "+")

    # Detailed matched identity stats
    report.append("\n" + "INDIVIDUAL IDENTITY METRICS & SEPARATION MARGINS".center(80))
    report.append("=" * 80)
    
    if not matched_identities:
        report.append("[-] No matching person folders found between Folder 1 and Folder 2 to evaluate margins.")
    else:
        for idx, person in enumerate(matched_identities):
            c1 = len(emb1[person])
            c2 = len(emb2[person])
            
            # Same person cross-folder
            p_cross_dists = get_pairwise_distances(emb1[person], emb2[person])
            p_cross_stats = get_stats(p_cross_dists)
            
            # Same person intra-folder
            p_intra1_dists = get_pairwise_distances(emb1[person], None)
            p_intra1_stats = get_stats(p_intra1_dists)
            
            p_intra2_dists = get_pairwise_distances(emb2[person], None)
            p_intra2_stats = get_stats(p_intra2_dists)
            
            # Diff people cross-folder: this person in F1 compared to other people in F2
            p_diff_cross_dists = []
            for other_person in emb2:
                if other_person != person:
                    dists = get_pairwise_distances(emb1[person], emb2[other_person])
                    p_diff_cross_dists.extend(dists)
            p_diff_cross_dists = np.array(p_diff_cross_dists)
            p_diff_stats = get_stats(p_diff_cross_dists)
            
            # Calculate separation margin (min of other-person cross - max of same-person cross)
            max_same = p_cross_stats['max']
            min_diff = p_diff_stats['min']
            margin = min_diff - max_same if (not np.isnan(min_diff) and not np.isnan(max_same)) else float('nan')
            
            report.append(f"\n({idx+1}) Identity: {person}")
            report.append(f"    Crops: {c1} in Folder 1, {c2} in Folder 2 ({len(p_cross_dists)} cross-folder pairs)")
            
            cross_str = f"Mean: {p_cross_stats['mean']:.4f} | Min: {p_cross_stats['min']:.4f} | Max: {p_cross_stats['max']:.4f}"
            report.append(f"    Same-Person, Cross-Folder:  {cross_str}")
            
            intra1_str = f"Mean: {p_intra1_stats['mean']:.4f} | Min: {p_intra1_stats['min']:.4f} | Max: {p_intra1_stats['max']:.4f}" if p_intra1_stats['count'] > 0 else "N/A"
            report.append(f"    Same-Person, Intra-Folder 1: {intra1_str}")
            
            intra2_str = f"Mean: {p_intra2_stats['mean']:.4f} | Min: {p_intra2_stats['min']:.4f} | Max: {p_intra2_stats['max']:.4f}" if p_intra2_stats['count'] > 0 else "N/A"
            report.append(f"    Same-Person, Intra-Folder 2: {intra2_str}")
            
            diff_str = f"Mean: {p_diff_stats['mean']:.4f} | Min: {p_diff_stats['min']:.4f} | Max: {p_diff_stats['max']:.4f}" if p_diff_stats['count'] > 0 else "N/A"
            report.append(f"    Diff-Person, Cross-Folder:  {diff_str}")
            
            if not np.isnan(margin):
                margin_status = "SUCCESSFUL SEPARATION" if margin > 0 else "OVERLAP DETECTED (Failure Risk)"
                report.append(f"    Separation Margin:          {margin:+.4f} ({margin_status})")
            else:
                report.append(f"    Separation Margin:          N/A (requires multiple people across folders)")

    # Detailed pairwise distance tables within same folder
    report.append("\n" + "DETAILED INTRA-FOLDER PAIRWISE DISTANCES".center(80))
    report.append("=" * 80)
    
    table1 = generate_pairwise_distances_table(folder1, emb1[folder1], paths1[folder1])
    report.append(table1)
    
    table2 = generate_pairwise_distances_table(folder2, emb2[folder2], paths2[folder2])
    report.append(table2)

    # Detailed pairwise distance tables across folder1 and folder2
    report.append("\n" + "DETAILED CROSS-FOLDER PAIRWISE DISTANCES".center(80))
    report.append("=" * 80)
    
    cross_table = generate_cross_folder_pairwise_distances_table(
        folder1, folder2, 
        emb1[folder1], paths1[folder1], 
        emb2[folder2], paths2[folder2]
    )
    report.append(cross_table)

    report.append("\n" + "=" * 80)
    report_text = "\n".join(report)
    
    # Print report
    print(report_text)
    
    # Save report if output path is provided
    if output_report_path:
        try:
            with open(output_report_path, 'w') as f:
                f.write(report_text)
            print(f"\n[+] Report successfully saved to: {output_report_path}")
        except Exception as e:
            print(f"\n[-] Failed to save report to '{output_report_path}': {e}")


def main():
    parser = argparse.ArgumentParser(
        description="RetailSense Person Detection, Clustering & Re-ID Evaluation Tool"
    )
    parser.add_argument(
        "--mode",
        choices=["cluster", "analyze"],
        default="cluster",
        help="Run mode: 'cluster' (default, run detector and clustering) or 'analyze' (compare two crop folders)"
    )
    parser.add_argument(
        "--folder1",
        type=str,
        help="Path to Folder 1 containing identity subfolders (required for 'analyze' mode)"
    )
    parser.add_argument(
        "--folder2",
        type=str,
        help="Path to Folder 2 containing identity subfolders (required for 'analyze' mode)"
    )
    parser.add_argument(
        "--output-report",
        type=str,
        help="Optional path to write out the full analysis report as a text file"
    )
    parser.add_argument(
        "--purity-threshold",
        type=float,
        default=0.75,
        help="Cosine similarity threshold for cluster purity check (default: 0.75)"
    )
    parser.add_argument(
        "--purity-strategy",
        choices=["remove", "recluster"],
        default="remove",
        help="Strategy to handle suspicious impure members: 'remove' (move to singletons) or 'recluster' (re-run tighter sub-clustering)"
    )

    args = parser.parse_args()

    if args.mode == "analyze":
        if not args.folder1 or not args.folder2:
            parser.error("--folder1 and --folder2 are required when --mode is 'analyze'")
        run_distance_analysis(args.folder1, args.folder2, args.output_report)
    else:
        run_clustering_pipeline(
            purity_threshold=args.purity_threshold,
            purity_strategy=args.purity_strategy
        )


if __name__ == "__main__":
    main()

