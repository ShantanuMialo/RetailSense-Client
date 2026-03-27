from database_config import Database
from audio_to_text_whisperX import SpeechToText

import logging

logger = setup_logger('data/logs/feedbacks.log', __name__)

class OpenFeedbackProcessor:
    def __init__(self):
        self.db = Database()  # Initialize the database connection
        # self.stt = SpeechToText("sw", "models/turbo/whisper-large-v3-ct2/", "models/diarization_config.yaml", "models/aligner-swahili")
        self.stt = SpeechToText("en", "models/turbo/whisper-large-v3-ct2/", None, None)

    def process_feedbacks(self):
        feedback_data = self.db.get_unprocessed_feedbacks()
        if feedback_data:
            try:
                logger.info(f"Processing feedback id: {feedback_data.id}")
                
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

                # update the database with the transcribed text
                self.db.update_open_feedbacks_with_audio_transcription(feedback_data.id, transcribed_text)
                logger.info(f"Updated feedback id {feedback_data.id} with transcribed text.")
            except Exception as e:
                logger.error(f"Error processing feedback id {feedback_data.id}: {str(e)}")

    def start_processing(self):
        while True:
            self.process_feedbacks()

if __name__ == "__main__":
    processor = OpenFeedbackProcessor()
    processor.start_processing()
