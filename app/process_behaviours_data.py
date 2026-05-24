"""
process the behaviours data based on each_frame_processing is False and processing_flag is only device [0]
from the logs which are saved in db
Uses multiprocessing with shared memory references to db, retailbot, and cameras
"""
import fr_data
import person_type_data

import cv2
import time
import logging
from logging.handlers import RotatingFileHandler
import os, json
import config
import requests
from urllib.parse import urljoin
from typing import Dict, List
import numpy as np

import numpy as np
from sklearn.cluster import DBSCAN, AgglomerativeClustering
from sklearn.preprocessing import normalize
from sklearn.neighbors import NearestNeighbors

from models.model import Model
from database_config import Database

logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/behaviours_data.log', maxBytes=25 * 1024 * 1024, backupCount=3)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)

class ProcessBehavioursData:

    def __init__(self):
        logger.info(f"Initializing ProcessBehavioursData DB and Model - Started")
        self.db = Database()
        self.rb = Model(None,
                        config.GENDER_CLASSIFIER,
                        config.GENDER_CLASSIFIER_FACE_IMG,
                        config.PERSON_REID,
                        config.IMAGE_SIZE,
                        config.FACE_RECOGNIZER_MODEL,
                        config.FACE_DETECTION_MODEL,
                        config.FACE_DETECTION_THRESH,
                        config.FER_MODEL,
                        config.FER_MODEL_THRESHOLD,
                        config.FER_SIDE_FACE_THRESHOLD,
                        config.FER_ENGAGEMENT_MODEL,
                        config.FR_FLAG, config.PERSON_TYPE_DATA_FLAG,
                        config.FER_FLAG, config.AGE_N_GENDER_FLAG
        )

        self.postive_engagement = ['Happiness', 'Neutral', 'Surprise']
        self.negative_engagement = ['Anger', 'Contempt', 'Disgust', 'Fear', 'Sadness']

        fr_data.init(self.db)
        person_type_data.init(self.db)
        
        self.unique_visitors_timestamp = time.time()

        logger.info(f"Initializing ProcessBehavioursData DB and Model - Completed")

    def age_n_gender_process_frames(self, frames, person_bboxes, event_timestamp, track_id):
        """
        process each person on given frames
        """
        # output_parameters
        flag = False
        output = {"age": None, "age_average": None, "gender": None}

        ages = {}
        genders = {}

        try:
            # process each frame
            for frame, person_bbox in zip(frames, person_bboxes):
                x1, y1, x2, y2 = person_bbox
                start_time = time.time()
                person_img = frame[y1:y2, x1:x2]
                gender, age = self.rb.classify_gender(person_img)
                logger.info(f"a_n_g time - {time.time() - start_time}")
                
                if age:
                    if age[0] not in ages:
                        ages[age[0]] = 0

                    ages[age[0]] += 1

                if gender:
                    if gender[0] not in genders:
                        genders[gender[0]] = 0
                    
                    genders[gender[0]] += 1

            #sort the results
            if ages:
                output["age"] = int(max(ages, key=ages.get))
                output["age_average"] = int(sum(ages.keys()) / len(ages))

            if genders:
                output["gender"] = max(genders, key=genders.get)

            flag = True

        except Exception as e:
            logger.exception(f"warning in process_frames AgeGender - {e}")

        return flag, output

    def fer_process_frames(self, frames, person_bboxes, event_timestamp, track_id):
        """
        process each person on given frames
        """
        # output_parameters
        flag = False
        output = {"emotion_durations": {}, "emotion_engagement": None}

        try:
            # process each frame
            for frame, person_bbox in zip(frames, person_bboxes):
    
                x1, y1, x2, y2 = person_bbox
                person_img = frame[y1:y2, x1:x2][:, :, ::-1]

                person_emotion, person_emotion_score, person_face_position = self.rb.get_emotion(person_img)
                if person_emotion:
                    if person_emotion not in output["emotion_durations"]:
                        output["emotion_durations"][person_emotion] = 0

                    output["emotion_durations"][person_emotion] += 1

            # sort the results
            overall_emotion_duration = sum(output["emotion_durations"].values())
            if overall_emotion_duration:
                postive_engagement_percentage = 0
                negative_engagement_percentage = 0
                for emotion, seconds in output["emotion_durations"].items():
                    if emotion in self.postive_engagement:
                        postive_engagement_percentage += seconds/overall_emotion_duration
                    else:
                        negative_engagement_percentage += seconds/overall_emotion_duration

                if postive_engagement_percentage > negative_engagement_percentage:
                    output["emotion_engagement"] = True
                else:
                    output["emotion_engagement"] = False

            flag = True

        except Exception as e:
            logger.exception(f"warning in process_frames FER - {e}")

        return flag, output

    def fr_process_frames(self, frames, person_bboxes, event_timestamp, track_id):
        """
        process each person on given frames
        """
        # output_parameters
        flag = False
        output = {"employee_id": None, "user_name": None, "is_allowed": None, "prediction": -1, "distance": float('inf')}
        
        try:
            # process each frame
            for frame, person_bbox in zip(frames, person_bboxes):
                if output["is_allowed"]:
                    # if the fr is detected, then no need to check again for the same person on the next frames
                    continue
                    
                x1, y1, x2, y2 = person_bbox
                person_img = frame[y1:y2, x1:x2][:, :, ::-1]

                face_images, face_embeddings, face_poses = self.rb.detect_face_n_embeddings(person_img)

                for face_image, face_embedding, face_pose in zip(face_images, face_embeddings, face_poses):
                    if fr_data.fr_data['last_id'] > 0:
                        distances, indices = fr_data.fr_data['index'].search(np.array([face_embedding]), 1)
                        output["prediction"] = indices[0][0] if distances[0][0] <= config.FACE_RECOGNIZER_THRESH else -1
                        output["prediction"] = int(output["prediction"])

                        if output["prediction"] != -1:
                            output["user_name"] = fr_data.fr_data['user_names'][output["prediction"]]
                            output["employee_id"] = fr_data.fr_data['employee_ids'][output["prediction"]]
                            output["distance"] = float(distances[0][0])
                            if not fr_data.fr_data['blacklisted'][output["prediction"]]:
                                output["is_allowed"] = True
                            else:
                                output["is_allowed"] = False

            if output["distance"] == float('inf'):
                output["distance"] = -1

            flag = True

        except Exception as e:
            logger.exception(f"warning in process_frames FR - {e}")

        return flag, output

    def person_classification_process_frames(self, frames, person_bboxes, event_timestamp, track_id):
        """
        process each person on given frames
        """
        # output_parameters
        flag = False
        output = {"person_type": None, "current_person_type": None, "current_person_distance": None}

        #processing data
        person_types = {'other':0} #save the person_type for each frame

        try:
            if len(person_type_data.person_type_data['embeddings']):

                # process each frame
                for frame, person_bbox in zip(frames, person_bboxes):

                    person_type_flag = False

                    x1, y1, x2, y2 = person_bbox
                    person_img = frame[y1:y2, x1:x2][:, :, ::-1]
                    embeddings = self.rb.get_person_embeddings([person_img])
                    similarity_data = self.rb.get_embedding_similarity(embeddings, person_type_data.person_type_data['embeddings'])
                    index, distance = similarity_data[0]

                    if distance <= config.PERSON_REID_similarity_threshold:
                        person_type_flag = True

                        person_type = person_type_data.person_type_data['types'][index]

                        if person_type not in person_types:
                            person_types[person_type] = 0

                        person_types[person_type] += 1
                        output["current_person_type"] = person_type
                        output["current_person_distance"] = distance

                    if not person_type_flag:
                        person_types['other'] += 1
                        output["current_person_type"] = 'other'
                        output["current_person_distance"] = None

            # sort the results
            if person_types:
                output["person_type"] = max(person_types, key=person_types.get)

            flag = True

        except Exception as e:
            logger.exception(f"warning in process_frames Person Classification - {e}")

        return flag, output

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
    
    def process_DBSCAN_clustering(self, embeddings, best_eps):
        try:
            embeddings = normalize(embeddings, norm='l2')
            
            # # Finding the best eps for DBSCAN using elbow method on distances to nearest neighbor
            # nbrs = NearestNeighbors(n_neighbors=2, metric='cosine').fit(embeddings)
            # distances, _ = nbrs.kneighbors(embeddings)

            # # Sort distances
            # distances = np.sort(distances[:, 1])

            # # ── Elbow detection using maximum curvature ──────────────────────────
            # n_points = len(distances)
            # all_coords = np.column_stack([np.arange(n_points), distances])

            # # Vector from first to last point
            # line_vec = all_coords[-1] - all_coords[0]
            # line_vec_norm = line_vec / np.linalg.norm(line_vec)

            # # Distance from each point to the line
            # vec_from_first = all_coords - all_coords[0]
            # scalar_proj = np.dot(vec_from_first, line_vec_norm)
            # proj = np.outer(scalar_proj, line_vec_norm)
            # rejection = vec_from_first - proj
            # distances_to_line = np.linalg.norm(rejection, axis=1)

            # # Elbow = point with max distance from the line
            # elbow_idx = np.argmax(distances_to_line)
            # best_eps = distances[elbow_idx]

            # logger.info(f"process_unique_person_embeddings - Best eps for DBSCAN determined as {best_eps} using elbow method")
            
            # best_eps = 0.25

            db = DBSCAN(eps=best_eps, min_samples=1, metric='cosine')
            
            labels = db.fit_predict(embeddings)
            return labels
        
        except Exception as e:
            logger.exception(f"Exception in process_DBSCAN_clustering: {e}")
            return []

    def process_Agglomerative_clustering(self, embeddings):
        try:
            embeddings = normalize(embeddings, norm='l2')
            
            agg = AgglomerativeClustering(
                n_clusters=None,
                distance_threshold=0.3,
                metric='cosine',
                linkage='average'
            )
            labels = agg.fit_predict(embeddings)
            return labels
        
        except Exception as e:
            logger.exception(f"Exception in process_Agglomerative_clustering: {e}")
            return []

    def process_behaviours_data(self, store_id=None):
        logs = self.db.get_unprocessed_data_logs_v3(store_id)
        # logs = self.db.get_unprocessed_data_logs(store_id)
        # logs = self.db.get_unprocessed_data_logs_v2(store_id)

        if logs:
            logger.info(f"process_behaviours_data - Found {len(logs)} unprocessed logs on store_id = {store_id}")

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

            # process only if processing_flag is device [0]
            if behaviour_meta_data['processing_flag'] == 1:
                
                if image_paths:
                    image_paths = eval(image_paths)
                else:
                    image_paths = []
                
                try:
                    if 'bboxes' in behaviour_meta_data and behaviour_meta_data['bboxes']:
                        if isinstance(behaviour_meta_data['bboxes'], str):
                            behaviour_meta_data['bboxes'] = eval(behaviour_meta_data['bboxes'])
                        behaviour_meta_data['bboxes'] = [[int(coord) for coord in bbox] for bbox in behaviour_meta_data['bboxes']]
                    else:
                        behaviour_meta_data['bboxes'] = []
                except Exception as e_bbox:
                    logger.error(f"process_behaviours_data - Failed to parse bboxes for log ID {log_id} - {e_bbox}")
                    behaviour_meta_data['bboxes'] = []
                    
                logger.info(f"process_behaviours_data - log ID {log_id} - image_paths: {image_paths}, bboxes: {behaviour_meta_data['bboxes']}")
                if len(image_paths) != len(behaviour_meta_data['bboxes']):
                    logger.error(f"process_behaviours_data - image_paths and bboxes are not matched - {log_id}")
                    continue

                images = []
                bboxes = []

                for image_path, bbox in zip(image_paths, behaviour_meta_data['bboxes']):
                    
                    if not os.path.exists(os.path.join('data', 'img', image_path)):
                        logger.info(f"process_behaviours_data - Image path does not exist: {os.path.join('data', 'img', image_path)} for log ID {log_id}")
                        continue

                    try:
                        image = cv2.imread(os.path.join('data', 'img', image_path))
                        if image is not None:
                            images.append(image)
                            bboxes.append(bbox)
                        else:
                            # images.append(None)
                            logger.error(f"process_behaviours_data - Image at path {image_path} is None for log ID {log_id}")

                    except Exception as e:
                        logger.error(f"process_behaviours_data - Failed to load image from path {image_path} for log ID {log_id}")

                if not images or not bboxes:
                    logger.error(f"process_behaviours_data - No valid images or bboxes for log ID {log_id}")
                    continue

                # call the process_frames method of the behaviour
                if behaviour_id == 3:
                    flag, output = self.fr_process_frames(
                        images, bboxes,
                        event_timestamp, track_id
                    )
                elif behaviour_id == 4:
                    flag, output = self.fer_process_frames(
                        images, bboxes,
                        event_timestamp, track_id
                    )
                elif behaviour_id == 5:
                    if self.db.check_event_by_reference_no_and_behaviour(reference_id, 1):
                        flag, output = self.age_n_gender_process_frames(
                            images, bboxes,
                            event_timestamp, track_id
                        )
                    else:
                        flag = True
                        output = {"age": None, "age_average": None, "gender": None}
                elif behaviour_id == 6:
                    if self.db.check_event_by_reference_no_and_behaviour(reference_id, 1) or \
                        self.db.check_event_by_reference_no_and_behaviour(reference_id, 2):
                        flag, output = self.person_classification_process_frames(
                            images, bboxes,
                            event_timestamp, track_id
                        )
                    else:
                        flag = True
                        output = {"person_type": None, "current_person_type": None, "current_person_distance": None}

                # save the output to db
                for behaviour_meta_data_k, behaviour_meta_data_v in behaviour_meta_data.items():
                    if behaviour_meta_data_k not in output:
                        output[behaviour_meta_data_k] = behaviour_meta_data_v
                self.db.mark_zone_log_as_processed(log_id, flag, output)

                logger.info(f"process_behaviours_data - Processed log ID {log_id} for behaviour {behaviour_id} - {flag}")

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
                    else:
                        embeddings = None
                    
                save_embedding_log_id = self.db.save_event_person_embedding(log_id, embeddings)
                logger.info(f"process_person_embeddings - Saved person embeddings for log ID {log_id} - embedding log ID {save_embedding_log_id}")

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
                logger.info(f"process_unique_person_embeddings - Found {len(logs)} logs with embeddings")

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

    def run_process_behaviours_data_by_org_id(self):
        logger.info(f"Started run_process_behaviours_data")
        while True:
            try:
                stores_data = self.db.get_stores_by_organization_id(config.ORGANIZATION_ID)

                # process behaviours data
                for stores_datum in stores_data:
                    self.process_behaviours_data(stores_datum['id'])
                
                if config.UNIQUE_VISITORS_FLAG:
                    # process the logs and save the person_embeddings
                    for stores_datum in stores_data:
                        self.process_person_embeddings(stores_datum)

                    if time.time()-self.unique_visitors_timestamp >= config.PROCESSING_INTERVAL:
                        # process the logs and find the unique person
                        # for stores_datum in stores_data:
                        for store_id, zone_data in config.PROCESSING_ZONES.items():
                            for zone_processing_type, zone_ids in zone_data.items():
                                
                                if not zone_ids:
                                    continue
                                
                                if zone_processing_type == "separate_processing":
                                    logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {stores_datum['id']} and separate zone processing with zone_ids {zone_ids}")
                                    for zone_id in zone_ids:
                                        self.process_unique_person_embeddings({'id': store_id}, [zone_id], 0.20)
                                
                                elif zone_processing_type == "combined_processing":
                                    logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {stores_datum['id']} and zone_processing_type {zone_processing_type} with zone_ids {zone_ids}")
                                    self.process_unique_person_embeddings({'id': store_id}, zone_ids, 0.25)

                        self.unique_visitors_timestamp = time.time()

                time.sleep(1)  # Add a small delay to prevent excessive CPU usage
                # break
            
            except Exception as e:
                logger.exception(f"Exception in run_process_behaviours_data: {e}")

    def run_process_behaviours_data(self):
        logger.info(f"Started run_process_behaviours_data")
        while True:
            try:

                # process behaviours data
                self.process_behaviours_data()
                
                if config.UNIQUE_VISITORS_FLAG:
                    # process the logs and save the person_embeddings
                    self.process_person_embeddings()

                    if time.time()-self.unique_visitors_timestamp >= config.PROCESSING_INTERVAL:
                        # process the logs and find the unique person
                        # for stores_datum in stores_data:
                        for store_id, zone_data in config.PROCESSING_ZONES.items():
                            for zone_processing_type, zone_ids in zone_data.items():
                                
                                if not zone_ids:
                                    continue
                                
                                if zone_processing_type == "separate_processing":
                                    logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {store_id} and separate zone processing with zone_ids {zone_ids}")
                                    for zone_id in zone_ids:
                                        self.process_unique_person_embeddings({'id': store_id}, [zone_id], 0.20)
                                
                                elif zone_processing_type == "combined_processing":
                                    logger.info(f"run_process_behaviours_data - Starting unique person embedding processing for store ID {store_id} and combined_processing with zone_ids {zone_ids}")
                                    self.process_unique_person_embeddings({'id': store_id}, zone_ids, 0.25)

                        self.unique_visitors_timestamp = time.time()

                time.sleep(1)  # Add a small delay to prevent excessive CPU usage
                # break
            
            except Exception as e:
                logger.exception(f"Exception in run_process_behaviours_data: {e}")

if __name__ == "__main__":
    logger.info(f"Starting ProcessBehavioursData")
    print(f"Starting ProcessBehavioursData")
    obj = ProcessBehavioursData()
    obj.run_process_behaviours_data()
