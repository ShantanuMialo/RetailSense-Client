from database_config import Database
import faiss
import math
import numpy as np
import logging
logger = logging.getLogger(__name__)

person_type_data = {'types':[], 'embeddings':[]}

def init(db):
    global person_type_data

    embeddings, person_types = db.get_person_embeddings()

    for embedding, person_type in zip(embeddings, person_types):
        logger.info(f"Loading person type data - person_type:, {person_type}")
        logger.info(f"Loading person type data - embedding:, {embedding}")
        if embedding:
            person_type_data['types'].append(person_type)
            person_type_data['embeddings'].append(embedding)

    person_type_data['embeddings'] = np.array(person_type_data['embeddings'], dtype=np.float32)

    logger.info(f'Created person_type_data - Total person type = {len(person_type_data)}')
