import os
import json
import logging
from logging.handlers import RotatingFileHandler
import datetime
import time
import shutil
from dateutil.parser import parse as dateutil_parse
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.schedulers.background import BackgroundScheduler
from sklearn.cluster import DBSCAN, AgglomerativeClustering
from sklearn.preprocessing import normalize
from sklearn.neighbors import NearestNeighbors
import cv2
import numpy as np

import networkx as nx
import random
from sklearn.preprocessing import normalize
from sklearn.metrics.pairwise import cosine_similarity
from collections import Counter, defaultdict

import config
logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/process_data.log', maxBytes=25 * 1024 * 1024, backupCount=3)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)

from database_config import Database

class ProcessData:
    def __init__(self, load_model=True):
        logger.info(f"Initializing ProcessData DB and Model - Started")
        self.db = Database()
        self.rb = None

        # if load_model:
            # self.rb = Model(None,
            #                 config.GENDER_CLASSIFIER,
            #                 config.GENDER_CLASSIFIER_FACE_IMG,
            #                 config.PERSON_REID,
            #                 config.PERSON_REID_IMG_SIZE,
            #                 config.IMAGE_SIZE,
            #                 config.FACE_RECOGNIZER_MODEL,
            #                 config.FACE_DETECTION_MODEL,
            #                 config.FACE_DETECTION_THRESH,
            #                 config.FER_MODEL,
            #                 config.FER_MODEL_THRESHOLD,
            #                 config.FER_SIDE_FACE_THRESHOLD,
            #                 config.FER_ENGAGEMENT_MODEL,
            #                 config.FR_FLAG, config.PERSON_TYPE_DATA_FLAG,
            #                 config.FER_FLAG, config.AGE_N_GENDER_FLAG
            # )
        logger.info(f"Initializing ProcessData DB and Model - Completed")

    def get_person_embeddings(self, frames, person_bboxes):
        """
        process each person on given frames
        """
        # output_parameters
        embeddings = []

        try:
            # process each frame
            for frame, person_bbox in zip(frames, person_bboxes):
                x1, y1, x2, y2 = person_bbox
                person_img = frame[y1:y2, x1:x2][:, :, ::-1]
                frame_embeddings = self.rb.get_person_embeddings([person_img]) #(1, 512)
                embeddings.append(frame_embeddings[0].tolist())

        except Exception as e:
            logger.exception(f"warning in get_person_embeddings - {e}")
            
        return embeddings
    
    def get_person_embeddings_person_crop(self, frames):
        """
        process each person on given frames
        """
        # output_parameters
        embeddings = []

        try:
            # process each frame
            for frame in frames:
                person_img = frame[:, :, ::-1]
                frame_embeddings = self.rb.get_person_embeddings([person_img]) #(1, 512)
                embeddings.append(frame_embeddings[0].tolist())

        except Exception as e:
            logger.exception(f"warning in get_person_embeddings_person_crop - {e}")
            
        return embeddings
    
    def process_DBSCAN_clustering(self, embeddings, best_eps):
        try:
            embeddings = normalize(embeddings, norm='l2')
            
            db = DBSCAN(eps=best_eps, min_samples=1, metric='cosine')
            
            labels = db.fit_predict(embeddings)
            return labels
        
        except Exception as e:
            logger.exception(f"Exception in process_DBSCAN_clustering: {e}")
            return []

    def process_Agglomerative_clustering(self, embeddings, distance_threshold=0.3):
        try:
            embeddings = normalize(embeddings, norm='l2')
            
            agg = AgglomerativeClustering(
                n_clusters=None,
                distance_threshold=distance_threshold,
                metric='cosine',
                linkage='average'
            )
            labels = agg.fit_predict(embeddings)
            return labels
        
        except Exception as e:
            logger.exception(f"Exception in process_Agglomerative_clustering: {e}")
            return []

    def process_chinese_whispers_clustering(self, embeddings, threshold=0.65):
        """
        Graph-based clustering — ideal for Re-ID.
        Nodes = persons, Edges = similarity above threshold.
        Iteratively propagates labels until convergence.
        """
        try:
            embeddings = normalize(embeddings, norm='l2')
            sim_matrix = cosine_similarity(embeddings)

            # Build graph
            G = nx.Graph()
            n = len(embeddings)
            G.add_nodes_from(range(n))

            for i in range(n):
                for j in range(i + 1, n):
                    if sim_matrix[i][j] >= threshold:
                        G.add_edge(i, j, weight=sim_matrix[i][j])

            # Initialize each node with its own label
            for node in G.nodes():
                G.nodes[node]['label'] = node

            # Iterative label propagation
            nodes = list(G.nodes())
            for _ in range(100):  # max iterations
                random.shuffle(nodes)
                changed = False
                for node in nodes:
                    neighbors = list(G.neighbors(node))
                    if not neighbors:
                        continue
                    # Count weighted votes per label
                    label_weights = {}
                    for nb in neighbors:
                        lbl = G.nodes[nb]['label']
                        w = G[node][nb]['weight']
                        label_weights[lbl] = label_weights.get(lbl, 0) + w
                    
                    best_label = max(label_weights, key=label_weights.get)
                    if G.nodes[node]['label'] != best_label:
                        G.nodes[node]['label'] = best_label
                        changed = True
                
                if not changed:
                    break

            # Remap labels to 0-indexed integers
            raw_labels = [G.nodes[i]['label'] for i in range(n)]
            unique = {lbl: idx for idx, lbl in enumerate(sorted(set(raw_labels)))}
            return [unique[lbl] for lbl in raw_labels]

        except Exception as e:
            logger.exception(f"Exception in process_chinese_whispers_clustering: {e}")
            return []

    def process_ensemble_clustering(self, embeddings, sim_threshold=0.65, k=5):
        """
        Combines cosine similarity + RNN agreement + embedding magnitude
        into a unified affinity score before clustering.
        """
        try:
            embeddings = normalize(embeddings, norm='l2')
            sim_matrix = cosine_similarity(embeddings)
            n = len(embeddings)
            np.fill_diagonal(sim_matrix, -1)

            # Build KNN sets
            knn = {i: set(np.argsort(sim_matrix[i])[::-1][:k]) for i in range(n)}

            # Compute affinity: base cosine + bonus for reciprocal NN
            affinity = np.copy(sim_matrix)
            np.fill_diagonal(affinity, 0)

            for i in range(n):
                for j in range(i + 1, n):
                    reciprocal_bonus = 0.1 if (i in knn[j] and j in knn[i]) else 0
                    affinity[i][j] += reciprocal_bonus
                    affinity[j][i] += reciprocal_bonus

            # Union-Find clustering on affinity
            parent = list(range(n))

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x

            def union(x, y):
                parent[find(x)] = find(y)

            for i in range(n):
                for j in range(i + 1, n):
                    if affinity[i][j] >= sim_threshold:
                        union(i, j)

            root_to_label = {}
            labels = []
            for i in range(n):
                root = find(i)
                if root not in root_to_label:
                    root_to_label[root] = len(root_to_label)
                labels.append(root_to_label[root])

            return labels

        except Exception as e:
            logger.exception(f"Exception in process_ensemble_clustering: {e}")
            return []
        
    def process_person_embeddings(self, stores_datum=None):
        try:
            if stores_datum:
                logs = self.db.get_events_for_embedding(store_id=stores_datum['id'], limit=100, latest=False)
            else:
                logs = self.db.get_events_for_embedding(store_id=None, limit=100, latest=False)

            if logs:
                logger.info(f"process_person_embeddings - Found {len(logs)} unprocessed logs")

            for log in logs:
                log_id = log['id']
                zone_id = log['zone_id']
                store_id = log['store_id']
                camera_id = log['camera_id']
                track_id = log['track_id']
                behaviour_id = int(log['behaviour_id'])
                event_date = log['event_date']
                event_time = log['event_time']
                image_paths = log['image_paths']
                reference_id = log['reference_no']
                behaviour_meta_data = log['event_metadata']
                event_timestamp = f"{event_date} {event_time}"

                if image_paths:
                    image_paths = eval(image_paths)
                else:
                    image_paths = []
                
                if 'bboxes' in behaviour_meta_data and behaviour_meta_data['bboxes']:
                    if isinstance(behaviour_meta_data['bboxes'], str):
                        behaviour_meta_data['bboxes'] = eval(behaviour_meta_data['bboxes'])
                    behaviour_meta_data['bboxes'] = [[int(coord) for coord in bbox] for bbox in behaviour_meta_data['bboxes']]
                else:
                    behaviour_meta_data['bboxes'] = []

                logger.info(f"process_person_embeddings - log ID {log_id} - image_paths: {image_paths}, bboxes: {behaviour_meta_data['bboxes']}")
                # if len(image_paths) != len(behaviour_meta_data['bboxes']):
                #     logger.error(f"process_person_embeddings - image_paths and bboxes are not matched - {log_id}")
                #     continue

                images = []
                bboxes = []

                for image_path, bbox in zip(image_paths, behaviour_meta_data['bboxes']):
                    
                    if not os.path.exists(os.path.join('data', 'img', image_path)):
                        logger.info(f"process_person_embeddings - Image path does not exist: {os.path.join('data', 'img', image_path)} for log ID {log_id}")
                        continue

                    try:
                        image = cv2.imread(os.path.join('data', 'img', image_path))
                        if image is not None:
                            images.append(image)
                            bboxes.append(bbox)
                        else:
                            # images.append(None)
                            logger.error(f"process_person_embeddings - Image at path {image_path} is None for log ID {log_id}")

                    except Exception as e:
                        logger.error(f"process_person_embeddings - Failed to load image from path {image_path} for log ID {log_id}")

                if not images or not bboxes:
                    logger.error(f"process_person_embeddings - No valid images or bboxes for log ID {log_id}")
                    embeddings = None
                else:
                    embeddings = self.get_person_embeddings(images, bboxes)
                    if embeddings:
                        embeddings = str(embeddings)
                        # save_embedding_log_id = self.db.save_event_person_embedding(log_id, embeddings)
                        save_embedding_log_id = self.db.save_event_person_embedding_by_reference_id(reference_id, embeddings)
                        logger.info(f"process_person_embeddings - Saved person embeddings for log ID {log_id} - embedding log ID {save_embedding_log_id}")
                    else:
                        embeddings = None
                        logger.error(f"process_person_embeddings - Failed to save person embeddings for log ID {log_id}")

        except Exception as e:
            logger.exception(f"Exception in process_person_embeddings: {e}")

    def process_unique_person_embeddings(self, stores_datum, zone_ids_to_process, best_eps):
        try:
            # if 0 in config.PROCESSING_BEHAVIOURS:
            #     behaviour_ids_to_process = None
            # else:
            #     behaviour_ids_to_process = config.PROCESSING_BEHAVIOURS
                
            # logs = self.db.get_events_by_date_and_behaviours(store_id=stores_datum['id'], behaviour_ids=behaviour_ids_to_process)
            
                            
            logs = self.db.get_events_by_date_and_zone(store_id=stores_datum['id'], zone_ids=zone_ids_to_process)

            if logs:
                logger.info(f"process_unique_person_embeddings - Found {len(logs)} logs with embeddings on store_id {stores_datum['id']}")

            log_ids = []
            embeddings = []
            for log in logs:
                log_id = log['id']
                zone_id = log['zone_id']
                store_id = log['store_id']
                camera_id = log['camera_id']
                track_id = log['track_id']
                behaviour_id = int(log['behaviour_id'])
                event_date = log['event_date']
                event_time = log['event_time']
                image_paths = log['image_paths']
                reference_id = log['reference_no']
                behaviour_meta_data = log['event_metadata']
                event_timestamp = f"{event_date} {event_time}"
                embedding = log['event_person_embedding']
                
                if embedding:
                    embedding = eval(embedding)
                    embeddings.extend(embedding)
                    log_ids.extend([log_id] * len(embedding))

            logger.info(f"process_unique_person_embeddings - Total embeddings collected - {len(embeddings), len(log_ids)}")

            if not embeddings:
                logger.info(f"process_unique_person_embeddings - No embeddings found for store ID {stores_datum['id']}")
                return
            
            embeddings = np.array(embeddings)
            logger.info(f"process_unique_person_embeddings - Embeddings converted to numpy array - {embeddings.shape}")

            # if 0 in config.PROCESSING_BEHAVIOURS:
            #     best_eps = 0.25
            # elif len(list(set(config.PROCESSING_BEHAVIOURS))) == 1:
            #     best_eps = 0.20
            # else:
            #     best_eps = 0.25

            labels = self.process_DBSCAN_clustering(embeddings, best_eps)
            # labels = self.process_Agglomerative_clustering(embeddings, 0.3)
            # self.analyze_cluster_distances(embeddings, labels, 'Agglomerative' + str(stores_datum['id']))
            logger.info(f"process_unique_person_embeddings - DBSCAN clustering completed - len - {len(labels)}, and unique persons - {len(set(labels))}")

            # save the unique person embeddings to db
            unique_reference_nos = {}
            unique_reference_nos_mapping = {}

            for label in labels:
                if label not in unique_reference_nos_mapping:
                    unique_reference_nos_mapping[label] = f"{stores_datum['id']}_{time.time()}"
            
            for log_id, label in zip(log_ids, labels):
                unique_reference_nos[log_id] = unique_reference_nos_mapping[label]
            
            save_flag = self.db.save_unique_person_embeddings(unique_reference_nos)
            logger.info(f"process_unique_person_embeddings - Saved unique person embeddings for store ID {stores_datum['id']} - total unique persons {len(set(labels))}, save_flag={save_flag}")
            
        except Exception as e:
            logger.exception(f"Exception in process_unique_person_embeddings: {e}")

    def process_staff_interactions(self):
        from_date = datetime.datetime.now().date()
        to_date = datetime.datetime.now().date()

        # stores_data = self.db.get_stores_by_organization_id(config.ORGANIZATION_ID)
        stores_data = self.db.get_all_stores_dict()
        
        for stores_datum in stores_data:
            if stores_datum['id'] not in config.staff_customer_interaction_store_ids:
                logger.info(f"process_staff_interactions - {stores_datum['id']} is not processing")
                continue

            logger.info(f"process_staff_interactions - {stores_datum['id']} is starting to process")
            
            store_id = stores_datum['id']
            store_name = stores_datum['name']
            zones_data = self.db.get_zones_by_store_id(store_id)
            logger.info(f"process_staff_interactions - zones_data - {len(zones_data)}")
            
            for zones_datum in zones_data:
                zone_id = zones_datum['id']
                zone_name = zones_datum['name']
                
                visitor_results, visitor_ref_nos, employee_results, employee_ref_nos, behaviour6_visitor_results = \
                    self.db.get_data_to_map_staff_interactions(store_id, from_date, to_date, zone_id)
                
                logger.info(f"process_staff_interactions - visitor lens - {len(visitor_results), len(behaviour6_visitor_results)}")
                logger.info(f"process_staff_interactions - employee lens - {len(employee_results)}")
                
                employee_data = []
                for employee_result in employee_results:
                    meta = {}
                    if employee_result.event_metadata:
                        if isinstance(employee_result.event_metadata, dict):
                            meta = employee_result.event_metadata
                        elif isinstance(employee_result.event_metadata, str):
                            try:
                                meta = json.loads(employee_result.event_metadata)
                            except Exception:
                                meta = {}
                    
                    employee_data.append({
                        "id": employee_result.id,
                        "reference_no": employee_result.reference_no,
                        "from_time": meta["from_time"],
                        "to_time": meta["to_time"],
                        "duration": meta["duration"],})
                
                behaviour6_visitor_data = {}
                for behaviour6_visitor_result in behaviour6_visitor_results:
                    behaviour6_visitor_data[behaviour6_visitor_result.reference_no] = behaviour6_visitor_result.id
                
                update_data = {}
                for visitor_result in visitor_results:
                    meta = {}
                    if visitor_result.event_metadata:
                        if isinstance(visitor_result.event_metadata, dict):
                            meta = visitor_result.event_metadata
                        elif isinstance(visitor_result.event_metadata, str):
                            try:
                                meta = json.loads(visitor_result.event_metadata)
                            except Exception:
                                meta = {}
                    
                    if not meta:
                        continue

                    visitor_from_time = dateutil_parse(meta["from_time"])
                    visitor_to_time = dateutil_parse(meta["to_time"])
                    
                    staff_interaction_flag = False
                    # logger.info(f"???????????? {type(visitor_from_time), type(visitor_to_time), visitor_from_time, visitor_to_time}")

                    for employee_datum in employee_data:
                        employee_from_time = dateutil_parse(employee_datum["from_time"])
                        employee_to_time = dateutil_parse(employee_datum["to_time"])
                        # logger.info(f"!!!!!!!!!!!!!!!! {type(employee_from_time), type(employee_to_time), employee_from_time, employee_to_time}")

                        if visitor_from_time <= employee_to_time and employee_from_time <= visitor_to_time:
                            logger.info(f"process_staff_interactions - interaction found for the visitor event_id - {visitor_result.id} with the employee event_id - {employee_datum['id']}")
                            staff_interaction_flag = True

                            # overlap start = latest of the two start times
                            interaction_from_time = max(visitor_from_time, employee_from_time)
                            # overlap end = earliest of the two end times
                            interaction_to_time = min(visitor_to_time, employee_to_time)
                            # duration of interaction
                            interaction_duration = interaction_to_time - interaction_from_time

                            update_id = behaviour6_visitor_data.get(visitor_result.reference_no, None)
                            if update_id:
                                logger.info(f"process_staff_interactions - update found for visitor reference_no - {visitor_result.reference_no} is {employee_datum['reference_no']} interaction duration - {interaction_duration}")
                                update_data[update_id] = {
                                    "staff_interaction_flag": staff_interaction_flag,
                                    "interaction_from_time": interaction_from_time,
                                    "interaction_to_time": interaction_to_time,
                                    "interaction_duration": interaction_duration,   
                                }
                            else:
                                logger.info(f"process_staff_interactions - for visitor reference_no - {visitor_result.reference_no} the corresponding behaviour_id 6 log is not found")
                                
                            break
                
                logger.info(f"update the staff interaction data to be get update - {len(update_data)}")
                update_flag = self.db.update_staff_interaction_flag(update_data)
                logger.info(f"update the staff interaction flag - {update_flag}")
                
    def employee_finding_from_event_logs(self):
        try:
            logs = self.db.get_logs_by_behaviour_ids(primary_behaviour_id=1, secondary_behaviour_ids=[], 
                                                     from_date=datetime.datetime.now().date(), 
                                                     to_date=datetime.datetime.now().date(),
                                                     store_ids=config.employee_finding_store_ids
                                                     )

            unique_reference_ids = {} # key = reference_no, value = list of log ids
            for log in logs:
                primary_behaviour_id = log['primary_behaviour_id']
                secondary_behaviour = log['secondary_behaviour']
                
                if primary_behaviour_id['unique_reference_no'] and primary_behaviour_id['unique_reference_no'] not in unique_reference_ids:
                    unique_reference_ids[primary_behaviour_id['unique_reference_no']] = []
                
                unique_reference_ids[primary_behaviour_id['unique_reference_no']].append(primary_behaviour_id["id"])
            
            employee_dict = {unique_ref_no: log_ids for unique_ref_no, log_ids in unique_reference_ids.items() if len(log_ids) > config.employee_finding_unique_ref_id_threshold}
            for unique_ref_no, log_ids in employee_dict.items():
                logger.info(f"employee_finding_from_event_logs - MARKING as EMPLOYEE - reference_no - {unique_ref_no} with log ids - {log_ids}")
                marking_flag = self.db.mark_logs_as_employee(unique_ref_no)
                logger.info(f"employee_finding_from_event_logs - MARKED as EMPLOYEE - reference_no - {unique_ref_no} with log ids - {log_ids} - marking_flag - {marking_flag}")
                
        except Exception as e:
            logger.error(f"employee_finding_from_event_logs - error - {str(e)}")

    def analyze_cluster_distances(self, norm_embeddings, labels, clustering_name):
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
 
    def _parse_customer_event_metadata(self, metadata):
        if not metadata:
            return {}
        if isinstance(metadata, dict):
            return metadata
        if isinstance(metadata, str):
            try:
                return json.loads(metadata)
            except Exception:
                try:
                    return eval(metadata)
                except Exception:
                    return {}
        return {}

    def _parse_customer_event_embeddings(self, embedding):
        if not embedding:
            return []
        try:
            if isinstance(embedding, str):
                emb_list = eval(embedding)
            else:
                emb_list = list(embedding)

            if len(emb_list) > 0:
                if not isinstance(emb_list[0], (list, np.ndarray)):
                    emb_list = [emb_list]
                return emb_list
        except Exception:
            logger.exception("Failed parsing customer event embedding")
        return []

    def get_grouped_customer_dwell_logs(self, store_id, target_date='2026-06-12', threshold_seconds=60, best_eps=0.02):
        """
        Groups customer logs chronologically by from_time and performs DBSCAN clustering.
        """
        import json
        from collections import defaultdict, Counter
        from sklearn.cluster import DBSCAN
        from sklearn.preprocessing import normalize
        from dateutil.parser import parse as dateutil_parse
        import numpy as np

        customer_logs = self.db.get_customer_dwell_logs(store_id, target_date)
        if not customer_logs:
            return {}

        # Safe helper to parse event metadata (handles dict/str/None)
        def parse_metadata(metadata):
            if not metadata:
                return {}
            if isinstance(metadata, str):
                try:
                    return json.loads(metadata)
                except:
                    try:
                        return eval(metadata)
                    except:
                        return {}
            return metadata

        # Safe helper to parse embeddings
        def parse_embedding(embedding):
            if not embedding:
                return []
            try:
                if isinstance(embedding, str):
                    emb_list = eval(embedding)
                else:
                    emb_list = list(embedding)
                if len(emb_list) > 0:
                    if not isinstance(emb_list[0], (list, np.ndarray)):
                        emb_list = [emb_list]
                    return emb_list
            except:
                pass
            return []

        # Separate logs by person (reference_no)
        logs_by_person = defaultdict(list)
        for log in customer_logs:
            ref_no = log.get('reference_no')
            if ref_no:
                logs_by_person[ref_no].append(log)

        grouped_result = {}

        for ref_no, logs in logs_by_person.items():
            def get_from_time(l):
                meta = parse_metadata(l.get('event_metadata'))
                from_time_str = meta.get('from_time')
                if from_time_str:
                    try:
                        return dateutil_parse(from_time_str)
                    except:
                        pass
                return datetime.datetime.combine(l.get('event_date'), l.get('event_time'))

            sorted_logs = sorted(logs, key=get_from_time)
            
            # Group chronologically (gap <= threshold_seconds)
            time_groups = []
            current_group = []
            for log in sorted_logs:
                if not current_group:
                    current_group.append(log)
                else:
                    prev_log = current_group[-1]
                    prev_metadata = parse_metadata(prev_log.get('event_metadata'))
                    prev_to_str = prev_metadata.get('to_time')
                    
                    curr_metadata = parse_metadata(log.get('event_metadata'))
                    curr_from_str = curr_metadata.get('from_time')
                    
                    if prev_to_str and curr_from_str:
                        try:
                            prev_to = dateutil_parse(prev_to_str)
                            curr_from = dateutil_parse(curr_from_str)
                            gap = (curr_from - prev_to).total_seconds()
                            if gap <= threshold_seconds:
                                current_group.append(log)
                            else:
                                time_groups.append(current_group)
                                current_group = [log]
                        except:
                            time_groups.append(current_group)
                            current_group = [log]
                    else:
                        time_groups.append(current_group)
                        current_group = [log]
            if current_group:
                time_groups.append(current_group)
                
            # Perform DBSCAN clustering inside chronological groups
            person_groups = []
            for group in time_groups:
                group_embeddings = []
                embedding_to_log = []
                
                for log in group:
                    emb_list = parse_embedding(log.get('event_person_embedding'))
                    for emb in emb_list:
                        group_embeddings.append(emb)
                        embedding_to_log.append(log)
                
                if len(group_embeddings) > 0:
                    try:
                        norm_embeddings = normalize(group_embeddings, norm='l2')
                        db = DBSCAN(eps=best_eps, min_samples=1, metric='cosine')
                        labels = db.fit_predict(norm_embeddings)
                        
                        if len(labels) != len(embedding_to_log):
                            logger.info(f"DBSCAN labels mismatch for reference_no {ref_no}")
                            continue
                        
                        log_labels = defaultdict(list)
                        for label, log in zip(labels, embedding_to_log):
                            log_labels[log['id']].append(label)
                            
                        log_consensus_label = {}
                        for log_id, lbls in log_labels.items():
                            log_consensus_label[log_id] = Counter(lbls).most_common(1)[0][0]
                            
                        cluster_groups = defaultdict(list)
                        for log in group:
                            lbl = log_consensus_label.get(log['id'], -1)
                            cluster_groups[lbl].append(log)
                            
                        for lbl, sub_group in cluster_groups.items():
                            person_groups.append(sub_group)
                    except:
                        person_groups.append(group)
                else:
                    person_groups.append(group)
            
            # Filter out groups with only 1 log, and print warning
            filtered_groups = []
            for g in person_groups:
                if len(g) > 1:
                    filtered_groups.append(g)
                else:
                    print(f"insufficient logs for reference_no: {ref_no}")
                    
            if filtered_groups:
                grouped_result[ref_no] = filtered_groups

        return grouped_result  
    
    def cluster_and_mark_customers(self, store_id, target_date='2026-06-12', threshold_seconds=60, best_eps=0.02):
        grouped_data = self.get_grouped_customer_dwell_logs(
            store_id=store_id,
            target_date=target_date,
            threshold_seconds=threshold_seconds,
            best_eps=best_eps
        )

        if not grouped_data:
            print("No verified customer dwell groups found")
            return []

        all_logs = []
        for ref_no, groups in grouped_data.items():
            for group in groups:
                all_logs.extend(group)

        def parse_embedding(embedding):
            if not embedding:
                return []
            try:
                emb_list = eval(embedding) if isinstance(embedding, str) else list(embedding)
                if emb_list and not isinstance(emb_list[0], (list, np.ndarray)):
                    emb_list = [emb_list]
                return emb_list
            except Exception as e:
                logger.exception(f"failed to parse embedding: {e}")
                return []

        def parse_metadata(metadata):
            if not metadata:
                return {}

            if isinstance(metadata, dict):
                return metadata

            if isinstance(metadata, str):
                try:
                    return json.loads(metadata)
                except Exception:
                    try:
                        return eval(metadata)
                    except Exception:
                        return {}

            return {}
        
        def parse_image_paths(image_paths):
            if not image_paths:
                return []
            try:
                return eval(image_paths) if isinstance(image_paths, str) else image_paths
            except Exception:
                return image_paths

        embeddings = []
        embedding_to_log = []

        for log in all_logs:
            for emb in parse_embedding(log.get("event_person_embedding")):
                embeddings.append(emb)
                embedding_to_log.append(log)

        if not embeddings:
            print("No embeddings found for verified customer logs")
            return []

        labels = self.process_DBSCAN_clustering(np.array(embeddings), best_eps)

        if len(labels) != len(embedding_to_log):
            logger.info("DBSCAN labels mismatch")
            return []

        event_labels = defaultdict(list)
        event_log_by_id = {}

        for label, log in zip(labels, embedding_to_log):
            event_id = log.get("id")
            if not event_id:
                continue
            event_labels[event_id].append(int(label))
            event_log_by_id[event_id] = log

        cluster_groups = defaultdict(list)

        for event_id, event_label_list in event_labels.items():
            consensus_label = Counter(event_label_list).most_common(1)[0][0]
            cluster_groups[consensus_label].append(event_log_by_id[event_id])

        result = []

        for label, logs in cluster_groups.items():
            if len(logs) <= 1:
                continue

            cluster_logs = []

            for log in logs:
                metadata = parse_metadata(log.get("event_metadata"))

                cluster_logs.append({
                    "event_id": log.get("id"),
                    "reference_no": log.get("reference_no"),
                    "image_paths": parse_image_paths(log.get("image_paths")),
                    "from_time": metadata.get("from_time"),
                    "to_time": metadata.get("to_time")
                })

            result.append({
                "cluster_label": int(label),
                "logs": cluster_logs
            })

        return result
       # return result
    """
            embeddings = []
        embedding_to_log = []

        for log in all_logs:
            emb_list = parse_embedding(log.get('event_person_embedding'))

            if not emb_list:
                print(f"No embedding found for log_id: {log.get('id')}")
                continue

            for emb in emb_list:
                embeddings.append(emb)
                embedding_to_log.append(log)

        if not embeddings:
            print("No embeddings found for dwell logs")
            return []

        labels = self.process_DBSCAN_clustering(np.array(embeddings), best_eps)

        if len(labels) != len(embedding_to_log):
            logger.info("DBSCAN labels mismatch in cluster_and_mark_customers")
            return []

        cluster_groups = defaultdict(list)

        for label, log in zip(labels, embedding_to_log):
            cluster_groups[int(label)].append(log)

        result = []

        for label, logs in cluster_groups.items():
            if len(logs) <= 1:
                for log in logs:
                    print(f"insufficient logs for reference_no: {log.get('reference_no')}")
                continue

            proposed_unique_reference_no = f"{store_id}_customer_cluster_{label}_{int(time.time())}"

            cluster_logs = []

            for log in logs:
                cluster_logs.append({
                    "event_id": log.get('id'),
                    "reference_no": log.get('reference_no'),
                    "old_unique_reference_no": log.get('unique_reference_no'),
                    "new_unique_reference_no": proposed_unique_reference_no,
                    "image_paths": log.get('image_paths'),
                    "zone_id": log.get('zone_id'),
                    "camera_id": log.get('camera_id'),
                    "event_date": str(log.get('event_date')),
                    "event_time": str(log.get('event_time'))
                })

            result.append({
                "cluster_label": int(label),
                "unique_reference_no": proposed_unique_reference_no,
                "total_logs": len(cluster_logs),
                "logs": cluster_logs
            })

    """
    
    def start(self):
                
        if config.UNIQUE_VISITORS_FLAG:

            # process the logs and find the unique person
            # for stores_datum in stores_data:
            for store_id, zone_data in config.PROCESSING_ZONES.items():
                for zone_processing_type, zone_ids in zone_data.items():

                    if not zone_ids:
                        continue
                    
                    if zone_processing_type == "separate_processing":
                        logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {store_id} and separate zone processing with zone_ids {zone_ids}")
                        for zone_id in zone_ids:
                            logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {store_id} and separate zone processing with zone_id {zone_id} - STARTING")
                            self.process_unique_person_embeddings({'id': store_id}, [zone_id], 0.20)
                    
                    elif zone_processing_type == "combined_processing":
                        logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {store_id} and combined_processing with zone_ids {zone_ids}")
                        self.process_unique_person_embeddings({'id': store_id}, zone_ids, 0.20)

        if config.employee_finding_flag:
            self.employee_finding_from_event_logs()
            
        if config.staff_customer_interaction_flag:
            self.process_staff_interactions()
                  

if __name__ == "__main__":
    obj = ProcessData()
    obj.cluster_and_mark_customers()
    # scheduler = BackgroundScheduler()

    # scheduler.add_job(obj.start, 'interval', hours=config.process_data_interval_in_hr,
    #                    max_instances=1, coalesce=True, misfire_grace_time=None
    #                    )
        
    # if scheduler.get_jobs():
    #      scheduler.start()
    # loop_timestamp = time.time()

    # if config.UNIQUE_VISITORS_FLAG:
    #      while True:
    #          # process the logs and save the person_embeddings
    #          obj.process_person_embeddings()

    #          if time.time() - loop_timestamp >= config.process_data_interval_in_hr * 3600:
    #              obj.start()
    #              loop_timestamp = time.time()
    
