from database_config import Database
from audio_to_text_whisperX import SpeechToText

import os
import time
import ast
import re
from datetime import datetime
import ollama
from typing import Optional, Union, List
from collections import Counter

import logging
from logging.handlers import RotatingFileHandler

logging.basicConfig(
    handlers=[RotatingFileHandler('data/logs/feedbacks.log', maxBytes=50 * 1024 * 1024, backupCount=4)],
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

logger = logging.getLogger(__name__)

class OpenFeedbackProcessor:
    def __init__(self):
        self.db = Database()  # Initialize the database connection
        # self.stt = SpeechToText("sw", "models/turbo/whisper-large-v3-ct2/", "models/diarization_config.yaml", "models/aligner-swahili")
        self.stt = SpeechToText("en", "frozen_models/whisper-tiny-ct2_float32", None, None, compute_type="float32") #whisper-large-v3-turbo-ct2
        self.pre_defined_feedbacks = self.db.get_feedback_questions()
        logger.info(f"self.pre_defined_feedbacks - {self.pre_defined_feedbacks}")
        self.rating_feedbacks_map = {}
        for rating_id, pre_defined_feedback_data in self.pre_defined_feedbacks.items():
            for pre_defined_feedback_id, pre_defined_feedback in pre_defined_feedback_data.items():
                self.rating_feedbacks_map[pre_defined_feedback_id] = rating_id
                
        logger.info(f"self.rating_feedbacks_map - {self.rating_feedbacks_map}")

    def llm_communication(self, feedback_data):
        if not feedback_data:
            return None

        result, output, ttft, generation_time, token_count, speed = None, None, None, None, None, None

        try:

            # ---------------------------------------------------
            # RESPONSE PARSER
            # ---------------------------------------------------

            def parse_response(text: str) -> Optional[dict]:
                """Safely extract and parse the dictionary, handling double-brace issues."""
                try:
                    start_idx = text.find('{')
                    end_idx = text.rfind('}')

                    if start_idx == -1 or end_idx == -1:
                        return None

                    content = text[start_idx : end_idx + 1].strip()

                    while content.startswith('{{') and content.endswith('}}'):
                        content = content[1:-1].strip()

                    return ast.literal_eval(content)

                except Exception as e:
                    logger.warning(f"error in parse_response - {e}")
                return None

            # ---------------------------------------------------
            # BENCHMARK SINGLE INPUT
            # ---------------------------------------------------

            def benchmark(model: str, customer_review: str):

                SYSTEM_PROMPT = """You are a precise customer feedback analyst. Your job is to extract meaning accurately — not infer, not embellish.

    Given a customer review, you must:
    1. Write a one-sentence summary that faithfully reflects ONLY what the customer said — use their tone and intent. Do NOT add assumptions or rephrase meaning. Be concise but specific.
    2. Match the review to pre-defined feedback categories based on EXPLICIT mentions.

    PRE-DEFINED FEEDBACK CATEGORIES:
    {pre_defined_feedback}

    MATCHING RULES:
    - Only match if the review EXPLICITLY mentions the same topic (staff, price, layout, checkout, variety, environment)
    - Match based on INTENT, not single keywords
    - Return multiple IDs if multiple topics are clearly mentioned
    - Return None if the review is too vague to confidently match any category
    - Never guess — precision over recall

    SUMMARY RULES:
    - Reflect the customer's actual sentiment — positive, negative, mixed, or neutral
    - Do NOT use generic filler phrases like "customer feels" or "customer believes" unless necessary
    - Do NOT invent details not present in the review
    - Keep it to one sentence, under 20 words if possible
    - Preserve the emotional tone of the review (frustrated, happy, disappointed, etc.)

    OUTPUT: Return ONLY a valid Python dictionary. No extra text, no markdown, no notes.

    EXAMPLES:
    Review: "The cashier was rude and I waited 20 minutes at checkout"
    Output: {{'summary': 'Rude staff and very slow checkout process.', 'pre_defined_feedback_ids': '1,5'}}

    Review: "Decent place, nothing special"
    Output: {{'summary': 'Average experience with nothing notable.', 'pre_defined_feedback_ids': '10'}}

    Review: "The products are way too expensive for what you get"
    Output: {{'summary': 'Customer feels prices are not justified by product quality.', 'pre_defined_feedback_ids': '4'}}

    Review: "It was okay I guess"
    Output: {{'summary': 'Vague neutral experience.', 'pre_defined_feedback_ids': None}}

    Now analyze the following review and return ONLY the dictionary:""".format(
                    pre_defined_feedback=self.pre_defined_feedbacks
                )

                USER_PROMPT = "Review: {customer_review}\nOutput:".format(
                    customer_review=customer_review
                )

                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": USER_PROMPT},
                ]

                start_time = time.time()
                first_token_time = None
                token_count = 0
                output = ""

                stream = ollama.chat(
                    model=model,
                    messages=messages,
                    stream=True,
                    options={
                        "temperature": 0.0,
                        "num_predict": 200,
                    },
                )

                for chunk in stream:
                    content = chunk["message"]["content"]
                    if first_token_time is None:
                        first_token_time = time.time()
                    output += content
                    token_count += 1

                end_time = time.time()

                ttft = (first_token_time - start_time) if first_token_time else 0
                generation_time = end_time - (first_token_time or end_time)
                speed = token_count / generation_time if generation_time > 0 else 0

                logger.info(f"llm output - {type(output)}")
                logger.info(f"llm_output - {output}")

                result = parse_response(output)

                logger.info(f"parsed result - {type(result), result}")
                return result, output, ttft, generation_time, token_count, speed

            result, output, ttft, generation_time, token_count, speed = benchmark(
                model="qwen2.5:3b", customer_review=feedback_data
            )

        except Exception as e:
            logger.warning(f"llm_communication error - {e}")

        return result, output, ttft, generation_time, token_count, speed

    def process_feedbacks(self):

        feedback_data = self.db.get_unprocessed_open_feedbacks()

        if feedback_data:
            try:
                logger.info(f"Processing feedback id: {feedback_data.id} - {feedback_data.audio_filename}")
                
                # transcribe audio feedback to text
                if os.path.exists(os.path.join('./data/feedbacks_audio', feedback_data.audio_filename)):
                    logger.info(f"Audio file found for feedback id {feedback_data.id}: {feedback_data.audio_filename}")
                else:
                    logger.warning(f"Audio file not found for feedback id {feedback_data.id}: {feedback_data.audio_filename}")
                    return

                since = time.time()
                transcribed_text, full_result = self.stt.transcribe(os.path.join('./data/feedbacks_audio', feedback_data.audio_filename))
                logger.info(f"Transcription time for feedback id {feedback_data.id}: {time.time()-since:.2f}s - transcribed_text: {transcribed_text}")

                #llm part
                result, output, ttft, generation_time, token_count, speed = self.llm_communication(transcribed_text)
                
                pre_defined_feedback_ids = None
                summary = None
                rating_id = None
                
                if result and "pre_defined_feedback_ids" in result:
                    pre_defined_feedback_ids = result["pre_defined_feedback_ids"]
                    rating_ids = []
                    if pre_defined_feedback_ids:
                        for pre_defined_feedback_id in pre_defined_feedback_ids:
                            rating_ids.append(self.rating_feedbacks_map[int(pre_defined_feedback_id)])
                        
                    rating_id = Counter(rating_ids)
                    most_common_data = rating_id.most_common(1)

                    if most_common_data:
                        rating_id = most_common_data[0][0]
                    else:
                        rating_id = None
                        
                if result and "summary" in result:
                    summary = result["summary"]
                    
                # update the database with the transcribed text
                self.db.update_open_feedbacks_with_audio_transcription(feedback_data.id, transcribed_text, 
                                                                       summary, rating_id, pre_defined_feedback_ids)
                logger.info(f"Updated feedback id {feedback_data.id} with transcribed text.")
            except Exception as e:
                logger.error(f"Error processing feedback id {feedback_data.id}: {str(e)}")

    def start_processing(self):
        while True:
            self.process_feedbacks()

if __name__ == "__main__":
    processor = OpenFeedbackProcessor()
    processor.start_processing()
