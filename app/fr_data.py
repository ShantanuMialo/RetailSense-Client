from database_config import Database
import faiss
import math
import datetime
import logging
logger = logging.getLogger(__name__)
import threading
import time
import config
import gc

fr_data = {}
fr_update_flag = False
db = Database()

def init(db):
    global fr_data

    start_time = time.time()
    known_encodings, user_names, employee_ids, blacklisted, last_id = db.get_all_embeddings()
    logger.info(f'fr_data employee_ids,- {employee_ids,}, time taken to read the data from db = {time.time()-start_time}')
    fr_data = {
        'user_names': user_names,
        'employee_ids': employee_ids,
        'blacklisted': blacklisted,
        'last_id': last_id,
        'index': None,
    }

    nlist = 0
    if last_id > 0:
        start_time_indexing = time.time()
        known_encodings = known_encodings.astype('float32')
        nlist = math.ceil(len(user_names) / 25)  # number of clusters
        nlist = min(nlist, 10)
        quantiser = faiss.IndexFlatL2(512)
        index = faiss.IndexIVFFlat(quantiser, 512, nlist, faiss.METRIC_L2)
        index.train(known_encodings)
        index.add(known_encodings)
        fr_data['index'] = index

        logger.info(f'Created {nlist} clusters for {len(user_names)}, time taken to do indexing = {time.time()-start_time_indexing}')

    if config.FACE_DATA_UPDATE_FLAG:
        threading.Thread(target=check_n_update_fr_data, daemon=True).start()

def check_n_update_fr_data():
    while True:
        time.sleep(config.FACE_DATA_UPDATE_TIME)
        re_update()

def re_update():
    global fr_data, fr_update_flag

    start_time = time.time()
    known_encodings, user_names, employee_ids, blacklisted, last_id = db.get_all_embeddings()
    logger.info(f'fr_data - re_update - employee_ids,- {employee_ids,}, time taken to read the data from db = {time.time()-start_time}')

    nlist = 0

    if len(fr_data['employee_ids'])!=len(employee_ids):
        logger.info(f"re_update fr data - previously {len(fr_data['employee_ids'])}, now - {len(employee_ids)}")

        start_time_indexing = time.time()
        
        if last_id > 0:
            known_encodings = known_encodings.astype('float32')
            nlist = math.ceil(len(user_names) / 25)  # number of clusters
            nlist = min(nlist, 10)
            quantiser = faiss.IndexFlatL2(512)
            index = faiss.IndexIVFFlat(quantiser, 512, nlist, faiss.METRIC_L2)
            index.train(known_encodings)
            index.add(known_encodings)

        else:
            index = None

        fr_update_flag = True

        old_index = fr_data['index']
        fr_data = {
            'user_names': user_names,
            'employee_ids': employee_ids,
            'blacklisted': blacklisted,
            'last_id': last_id,
            'index': index,
        }
        
        fr_update_flag = False

        logger.info(f'Created {nlist} clusters for {len(user_names)}, time taken to do indexing = {time.time()-start_time_indexing}')

        try:
            del index
            del old_index
            gc.collect()
        except Exception as e:
            logger.exception(f"fr_Data deleting the index is not successfull")

# def update_cluster(db):
#     global fr_data
#     if fr_data['last_id'] > 0:
#         new_encodings, new_users, new_employee_ids, blacklisted, last_id = db.get_all_embeddings(from_id=fr_data['last_id'])
#         fr_data['last_id'] = last_id

#         if new_users != []:
#             new_encodings = new_encodings.astype('float32')
#             fr_data['index'].add(new_encodings)
#             fr_data['user_names'] = fr_data['user_names'] + new_users
#             fr_data['employee_ids'] = fr_data['employee_ids'] + new_employee_ids
#             fr_data['blacklisted'] = fr_data['blacklisted'] + blacklisted
#             logger.info(f'Added new {len(new_users)} users to face cluster')
#     else:
#         init(db)
    
