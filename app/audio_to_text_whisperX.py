# from pyannote.audio import Pipeline
from pydub import AudioSegment
import matplotlib.pyplot as plt
import shutil, os
import librosa
import gc
from transformers import pipeline
import torch
import whisperx
import whisperx.alignment as align_caller
import os
import json
from moviepy.editor import VideoFileClip, TextClip, CompositeVideoClip
import numpy as np
import filetype
import requests
from pyannote.audio.pipelines import SpeakerDiarization
import logging
import shutil
# Setup logging to file
logger = logging.getLogger(__name__)

os.makedirs('temp', exist_ok=True)
class SpeechToText:

    def __init__(self, language, whisperx_model, diarization_model, alignment_model, llm_api_url=None,
                 batch_size=1, compute_type="float16"):

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"STT - WhisperX model loading in {self.device}")
        self.batch_size = batch_size
        self.compute_type = compute_type
        self.language = language
        self.whisperx_model = whisperx_model
        self.diarization_model = diarization_model
        self.alignment_model = alignment_model

        self.load_model()

        self.llm_api_url = llm_api_url

    def load_model(self):
        if self.diarization_model:
            self.pipeline = Pipeline.from_pretrained(self.diarization_model,
                                          #use_auth_token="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",#self.token
                                          )
        """
        self.pipeline = SpeakerDiarization(
            segmentation='segment_pytorch_model.bin',
            embedding='pyannote_model_wespeaker-voxceleb-resnet34-LM.bin',
            clustering="AgglomerativeClustering",
            embedding_batch_size=32,  # Move batch sizes here
            segmentation_batch_size=32,
            embedding_exclude_overlap=True  # This can also go here
        )   
        
        self.pipeline.instantiate({
            'clustering': {
                'method': 'centroid',
                'min_cluster_size': 12,
                'threshold': 0.7045654963945799
            },
            'segmentation': {
                'min_duration_off': 0.0
            },
        })
        """

        self.model = whisperx.load_model(self.whisperx_model, self.device, 
                                         compute_type=self.compute_type, 
                                         language=self.language,
                                         )

        if self.alignment_model:
            align_caller.DEFAULT_ALIGN_MODELS_HF[self.language] = self.alignment_model

            self.model_alignment, self.alignment_model_metadata = whisperx.load_align_model(language_code=self.language, 
                                                                                        device=self.device
                                                                                        )
        
    def crop_audio_pydub(self, input_file, start_seconds, end_seconds):

        # Load audio file
        audio = AudioSegment.from_file(input_file)
        total_seconds = len(audio) / 1000.0
        #print('total_seconds', total_seconds, audio.frame_rate)
        
        # Convert seconds to milliseconds
        start_ms = start_seconds * 1000
        end_ms = end_seconds * 1000

        # Crop audio
        cropped_audio = audio[start_ms:end_ms]

        # Export cropped audio
        #cropped_audio.export(output_file, format="mp3")  # or "wav", "m4a", etc.

        return cropped_audio

    def merge_segments(self, segments, seg_threshold=3):
        if not segments:
            return []

        merged_segments = []
        current_segment = segments[0].copy()

        for i in range(1, len(segments)):
            next_segment = segments[i]

            gap = next_segment['start'] - current_segment['end']
            same_speaker = next_segment['speaker'] == current_segment['speaker']

            if gap < seg_threshold and same_speaker:
                current_segment['end'] = next_segment['end']
                current_segment['duration'] = current_segment['end'] - current_segment['start']
            else:
                merged_segments.append(current_segment)
                current_segment = next_segment.copy()
        
        merged_segments.append(current_segment)

        return merged_segments

    def plot_segments(self, modified_segments):
        speakers = sorted(set(seg['speaker'] for seg in modified_segments))
        y_positions = {s: i for i, s in enumerate(speakers)}

        y = [y_positions[seg['speaker']] for seg in modified_segments]
        starts = [seg['start'] for seg in modified_segments]
        durations = [seg['duration'] for seg in modified_segments]

        plt.figure(figsize=(10, 6))
        plt.barh(y, durations, left=starts, height=0.8, color='skyblue')
        plt.yticks(range(len(speakers)), speakers)
        plt.xlabel('Time (seconds)')
        plt.title('Speaker Durations Over Time')
        plt.grid(axis='x', linestyle='--', alpha=0.5)
        plt.tight_layout()
        plt.show()

    def crop_base(self, input_audio, segments, save_segment_directory, duration_in_seconds, usual_threshold=0.3):
        try:
            shutil.rmtree(save_segment_directory)
        except:
            pass
        
        os.makedirs(save_segment_directory, exist_ok=True)

        for index, segment in enumerate(segments):
            from_time = segment['start']-usual_threshold
            to_time = segment['end']+usual_threshold
            if from_time<0:
                from_time = 0
            if to_time>duration_in_seconds:
                to_time = duration_in_seconds
            audio = self.crop_audio_pydub(input_audio, from_time, to_time)
            audio.export(os.path.join(save_segment_directory, f'{index}.mp3'), format="mp3")
    
    def crop_without_overlap(self, input_audio, segments, save_segment_directory, duration_in_seconds, usual_threshold=0.3, unusual_theshold=1):
        """
        cropping the audio for each segment with +/- usual_threshold
        if any segment duration is less than 1 sec, then taking the +/- unusual_theshold 
        and trimp the segment, if that segment overlaps with its previous or next segment 
        """
        try:
            shutil.rmtree(save_segment_directory)
        except:
            pass
        
        os.makedirs(save_segment_directory, exist_ok=True)
        
        segment_audio_mapping = {}
        for index, segment in enumerate(segments):

            prev_segment = None
            if index!=0:
                prev_segment = segments[index-1]

            next_segment = None
            if index!=len(segments)-1:
                next_segment = segments[index+1]

            if segment['duration']<1: # checking total duration should be atleast 1 sec
                threshold_value = unusual_theshold
            else:
                threshold_value = usual_threshold
            
            from_time = segment['start']-threshold_value
            to_time = segment['end']+threshold_value

            if from_time<0:
                from_time = 0
            if to_time>duration_in_seconds:
                to_time = duration_in_seconds

            if prev_segment and from_time-prev_segment['end'] < 0:
                from_time = prev_segment['end']+0.1

            if next_segment and next_segment['start']-to_time < 0:
                to_time = next_segment['start']-0.1
            
            segment['start'] = from_time
            segment['end'] = to_time

            audio = self.crop_audio_pydub(input_audio, from_time, to_time)
            audio_file_name = os.path.join(save_segment_directory, f'{index}.mp3')
            audio.export(audio_file_name, format="mp3")
            segment_audio_mapping[index] = audio_file_name

        return segment_audio_mapping
        
    def diarization(self, input_audio):
        result = self.pipeline(input_audio)

        segments = []
        index = 0
        diff = []

        for turn, _, speaker in result.itertracks(yield_label=True):
            segments.append({
                'speaker': speaker,
                'start': turn.start,
                'end': turn.end,
                'duration': turn.end - turn.start
            })

            index += 1

            if index > 1:
              diff.append(turn.start - segments[index-2]['end'])

        return result, segments

    def check_sampling_rate(self, input_audio):
        flag = False
        dir_path, file_with_ext = os.path.split(input_audio)
        file_base_name, file_ext = os.path.splitext(file_with_ext)

        y, sr = librosa.load(input_audio, sr=None)
        logger.info(f"Sampling rate: {sr} Hz")

        duration_in_seconds = len(y) / sr
        logger.info(f"Duration: {duration_in_seconds:.2f} seconds")

        if sr != 16000:
            flag = True
            audio = AudioSegment.from_file(input_audio, format=file_ext.replace('.',''))
            audio_resampled = audio.set_frame_rate(16000)
            input_audio = os.path.join('temp', file_base_name+'_16Hz.'+file_ext.replace('.',''))

            audio_resampled.export(input_audio, format=file_ext.replace('.',''))
        
        logger.info('completed sampling rate converstion')

        return input_audio, duration_in_seconds, flag

    def transcribe(self, audio_path, save_segment_directory="./data/tmp/audio_processing_stage"):
        full_text = ''
        results = {}

        try:
            # audio_file = str(index)+'.mp3'
            audio = whisperx.load_audio(audio_path)

            result = self.model.transcribe(audio, batch_size=self.batch_size)

            # logger.info(f"result - {type(result), type(result['segments'])}")# dict, list

            temp_text = ''
            for index, segment in enumerate(result['segments']):
                temp_text += segment['text'] + ' '
                results[index] = segment

            full_text += temp_text + ' '

        except Exception as e:
            logger.exception(f'error in transcribe - {audio_path, e}')
            temp_text = '###'
            full_text += temp_text + ' '
            results[index] = None
    
        finally:
            # shutil.rmtree("save_segment_directory")
            ...

        return full_text, results

    def alignment(self, input_audio, transcribe_results):
        input_data = [transcribe_results[i] for i in range(len(transcribe_results)) if transcribe_results[i]]
        result = whisperx.align(input_data, 
                                self.model_alignment, self.alignment_model_metadata, 
                                input_audio, self.device, return_char_alignments=False
                                )

        return result

    def format_time(self, t: float) -> str:
        hours, rem = divmod(int(t), 3600)
        minutes, secs = divmod(rem, 60)
        milliseconds = int((t - int(t)) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"

    def transcribe_n_alignment(self, save_segment_directory, merged_segments, alignment_model_flag=True):
        full_text = ''
        transcribe_results = {}
        alignment_results = {}
        srt_text = []

        assert len(os.listdir(save_segment_directory)) == len(merged_segments), "Segment and Audio files are not saved properly"

        for index in range(len(os.listdir(save_segment_directory))):
            try:
                if index not in transcribe_results:
                    transcribe_results[index] = []
                    alignment_results[index] = []

                audio_file = str(index)+'.mp3'
                audio = whisperx.load_audio(os.path.join(save_segment_directory, audio_file))

                transcribe_result = self.model.transcribe(audio, batch_size=self.batch_size)

                temp_text = ''
                for sub_index, segment in enumerate(transcribe_result['segments']):
                    temp_text += segment['text'] + ' '
                    transcribe_results[index].append({'data':segment, 
                                                 'speaker':merged_segments[index]['speaker'],
                                                 'from_time':merged_segments[index]['start']+segment['start'],
                                                 'to_time':merged_segments[index]['start']+segment['end']
                                                 })
                    
                    srt_text.append({'text':segment['text'], 
                                     'start':self.format_time(merged_segments[index]['start']+segment['start']),
                                     'end':self.format_time(merged_segments[index]['start']+segment['end'])
                                     })

                full_text += temp_text + ' '

                if alignment_model_flag:
                    try:
                        alignment_result = whisperx.align(transcribe_result['segments'], 
                                    self.model_alignment, self.alignment_model_metadata, 
                                    os.path.join(save_segment_directory, audio_file), 
                                    self.device, return_char_alignments=False,
                                    )
                    except Exception as e:
                        logger.exception(f'error in alignment result - {e}')

                    for alignment_result_one in alignment_result['word_segments']:
                        alignment_result_one['start'] = merged_segments[index]['start']+alignment_result_one['start']
                        alignment_result_one['end'] = merged_segments[index]['start']+alignment_result_one['end']

                    for alignment_result_one in alignment_result['segments']:
                        alignment_result_one['start'] = merged_segments[index]['start']+alignment_result_one['start']
                        alignment_result_one['end'] = merged_segments[index]['start']+alignment_result_one['end']

                    alignment_results[index].append({'data':alignment_result, 
                                                'speaker':merged_segments[index]['speaker'],
                                                'from_time':merged_segments[index]['start']+segment['start'],
                                                'to_time':merged_segments[index]['start']+segment['end']
                                                })

            except Exception as e:
                logger.exception(f'error in transcribe_n_alignment- {audio_file, e}')
                temp_text = '###'
                full_text += temp_text + ' '
                transcribe_results[index] = {'data':None, 'speaker':None}
                alignment_results[index] = {'data':None, 'speaker':None}
        
        return full_text, transcribe_results, alignment_results, srt_text

    def transcribe_n_alignment_without_diarization(self, audio_file, alignment_model_flag=True):
        full_text = ''
        transcribe_result = None
        alignment_result = None
        srt_text = []

        try:

            audio = whisperx.load_audio(audio_file)

            transcribe_result = self.model.transcribe(audio, batch_size=self.batch_size)

            for sub_index, segment in enumerate(transcribe_result['segments']):
                full_text += segment['text'] + ' '
                
                srt_text.append({'text':segment['text'], 
                                    'start':self.format_time(segment['start']),
                                    'end':self.format_time(segment['end'])
                                    })
                
            if alignment_model_flag:
                alignment_result = whisperx.align(transcribe_result['segments'], 
                                self.model_alignment, self.alignment_model_metadata, 
                                audio_file, 
                                self.device, return_char_alignments=False
                                )
            
        except Exception as e:
            logger.exception(f'error transcribe_n_alignment_without_diarization- {audio_file, e}')
        
        return full_text, transcribe_result, alignment_result, srt_text

    def plot_diarization_result(self, result):
        speakers = sorted(set(seg['speaker'] for seg in result))
        y_positions = {s: i for i, s in enumerate(speakers)}

        y = [y_positions[seg['speaker']] for seg in result]
        starts = [seg['start'] for seg in result]
        durations = [seg['duration'] for seg in result]

        # Plot bars using 'base' to offset by start-time
        plt.figure(figsize=(10, 6))
        plt.barh(y, durations, left=starts, height=0.8, color='skyblue')
        plt.yticks(range(len(speakers)), speakers)
        plt.xlabel('Time (seconds)')
        plt.title('Speaker Durations Over Time')
        plt.grid(axis='x', linestyle='--', alpha=0.5)
        plt.tight_layout()
        plt.savefig("speaker_chart.png", dpi=300)

    def add_captions_to_video_enhanced(self, word_data, input_video_path, output_video_path=None,
                                    font_size=24, font_color='white', font_family='Arial-Bold',
                                    caption_position=('center', 'bottom'), margin=50,
                                    stroke_color='black', stroke_width=2,
                                    max_width=None, line_spacing=1.2):
        """
        Enhanced version with automatic text wrapping for long captions.
        """
        
        if output_video_path is None:
            base_name = os.path.splitext(input_video_path)[0]
            output_video_path = f"{base_name}_with_captions.mp4"
        
        try:
            video = VideoFileClip(input_video_path)
            video_duration = video.duration
            
            # Set max width based on video width if not specified
            if max_width is None:
                max_width = int(video.w * 0.8)  # 80% of video width
            
            text_clips = []

            for segment_id, segment_data_all in word_data.items():
                for segment_data in segment_data_all:
                    current_speaker = segment_data['speaker']
                    
                    for segment_word_datum in segment_data['data']['segments']:
                        transcribe_text = segment_word_datum['text']
                        transcribe_text_in_words = [x for x in transcribe_text.split(' ') if x]

                        assert len(segment_word_datum['words'])==len(transcribe_text_in_words), "text's words count is not matched with word_data"

                        from_time = segment_word_datum['start']
                        from_time_for_loop = segment_word_datum['start']
                        to_time = segment_word_datum['end']

                        for word_index, word_datum in enumerate(segment_word_datum['words']):
                            duration = word_datum['start']-from_time_for_loop
                            if duration > 0:
                                                        
                                try:
                                    # Create text clip with word wrapping and fallback
                                    try:
                                        text_clip = TextClip(
                                            current_speaker + " : " +transcribe_text.strip(),
                                            fontsize=36,
                                            color='white',
                                            font=font_family,
                                            bg_color='black',
                                            #stroke_color=stroke_color,
                                            #stroke_width=stroke_width,
                                            size=(max_width, None),  # Enable word wrapping
                                            method='pango'#'caption'
                                        ).set_start(from_time_for_loop).set_duration(duration)
                                    except Exception as font_error:
                                        logger.exception(f"add_captions_to_video_enhanced: Font error for segment {segment_id}, trying simplified version: {font_error}")
                                        # Fallback with basic options
                                        text_clip = TextClip(
                                            current_speaker + " : " +transcribe_text.strip(),
                                            fontsize=font_size,
                                            color=font_color,
                                            size=(max_width, None),
                                            method='caption'
                                        ).set_start(word_datum['start']).set_duration(duration)

                                    # Set position
                                    if caption_position == ('center', 'bottom'):
                                        text_clip = text_clip.set_position(('center', video.h - margin - text_clip.h))
                                    else:
                                        text_clip = text_clip.set_position(caption_position)
                                    
                                    text_clips.append(text_clip)

                                except Exception as e:
                                    logger.exception(f"add_captions_to_video_enhanced: Error creating text clip for segment {segment_id}: {e}")
                                    continue

                                from_time_for_loop = word_datum['end']

                    
                        for word_index, word_datum in enumerate(segment_word_datum['words']):
                            modifing_text = transcribe_text_in_words[word_index]
                            transcribe_text_in_words[word_index] =  "<span foreground='#00FF00'>"+transcribe_text_in_words[word_index]+"</span>"# size='x-large'
                            print_text = current_speaker + " : " + ' '.join(transcribe_text_in_words)
                            transcribe_text_in_words[word_index] = modifing_text

                            duration = word_datum['end']-word_datum['start']
                            if duration <= 0:
                                continue

                            try:
                                # Create text clip with word wrapping and fallback
                                try:
                                    text_clip = TextClip(
                                        print_text,
                                        fontsize=36,
                                        color='white',
                                        font=font_family,
                                        bg_color='black',
                                        #stroke_color=stroke_color,
                                        #stroke_width=stroke_width,
                                        size=(max_width, None),  # Enable word wrapping
                                        method='pango'#'caption'
                                    ).set_start(word_datum['start']).set_duration(duration)
                                except Exception as font_error:
                                    logger.exception(f"add_captions_to_video_enhanced: Font error for segment {segment_id}, trying simplified version: {font_error}")
                                    # Fallback with basic options
                                    text_clip = TextClip(
                                        print_text,
                                        fontsize=font_size,
                                        color=font_color,
                                        size=(max_width, None),
                                        method='caption'
                                    ).set_start(word_datum['start']).set_duration(duration)

                                # Set position
                                if caption_position == ('center', 'bottom'):
                                    text_clip = text_clip.set_position(('center', video.h - margin - text_clip.h))
                                else:
                                    text_clip = text_clip.set_position(caption_position)
                                
                                text_clips.append(text_clip)

                            except Exception as e:
                                logger.exception(f"add_captions_to_video_enhanced: Error creating text clip for segment {segment_id}: {e}")
                                continue
                    

            if text_clips:
                final_video = CompositeVideoClip([video] + text_clips)
            else:
                final_video = video
            
            logger.info(f"add_captions_to_video_enhanced: Writing enhanced video with captions to: {output_video_path}")
            final_video.write_videofile(
                output_video_path,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True
            )
            
            # Clean up
            video.close()
            final_video.close()
            for clip in text_clips:
                clip.close()
            
            logger.info(f"add_captions_to_video_enhanced: Enhanced video with captions saved successfully: {output_video_path}")
            return output_video_path
            
        except Exception as e:
            logger.exception(f"add_captions_to_video_enhanced: Error processing video2: {e}")
            return None
        
    def extract_audio(self, video_file_path):
        try:
            dir_path, file_with_ext = os.path.split(video_file_path)
            file_base_name, file_ext = os.path.splitext(file_with_ext)
            save_audio_filename = file_base_name+'.mp3'
            output_audio = os.path.join('temp', save_audio_filename)

            clip = VideoFileClip(video_file_path)
            clip.audio.write_audiofile(output_audio, codec="libmp3lame")

            return output_audio, save_audio_filename
        
        except Exception as e:
            logger.exception(f"Error in extract_audio - {e}")
            return None

    def post_processing_with_llm(self, text):
        output = ''
        payload = {
        "model": "llama3.1:8b",
        "messages": [
            {
            "role": "system",
            "content": "you are the Swahili language Content Correction Agent Your task is to correct the given Swahili text by:  1. Adding **punctuation marks** where appropriate (commas, periods, question marks, etc.). 2. Correcting **spelling mistakes** according to standard Swahili language rules. Do **not translate** the content. Keep the language in **Swahili**. our output should be: -  Grammatically correct. - Properly punctuated. - Free from any spelling errors. -Written only in **corrected Swahili**, without any explanations, notes, or commentary. Note - This text is from the trascribe of an audio file - from speech to text model, and also provide only the output, no extra messages "
            },
            {
            "role": "user",
            "content": "Text to correct:- *** "+ text + " ***"
            }
        ],
        "stream": False
        }
        try:
            r = requests.post(self.llm_api_url, json=payload, verify=False, timeout=60)
            r.raise_for_status()
            if r.status_code == requests.codes.ok:
                r_data = r.json()
                output = r_data['choices'][0]['message']['content']

        except Exception as e:
            logger.exception(f'error in post_processing_with_llm - {e}')

        return output

    def post_processing_with_llm_full(self, text):
        output = ''
        payload = {
        "model": "llama3.1:8b",
        "messages": [
            {
            "role": "system",
            "content": "you are the Swahili language Content Correction Agent Your task is to correct the given Swahili text by:  1. Adding **punctuation marks** where appropriate (commas, periods, question marks, etc.). 2. Correcting **spelling mistakes** according to standard Swahili language rules. Do **not translate** the content. Keep the language in **Swahili**. our output should be: -  Grammatically correct. - Properly punctuated. - Free from any spelling errors. -Written only in **corrected Swahili**, without any explanations, notes, or commentary. Note - This text is from the trascribe of an audio file - from speech to text model, and also provide only the output, no extra messages but **strictly** it should be in the same format as the given text"
            },
            {
            "role": "user",
            "content": "Text to correct:- *** "+ text + " ***"
            }
        ],
        "stream": False
        }
        try:
            r = requests.post(self.llm_api_url, json=payload, verify=False, timeout=60)
            r.raise_for_status()
            if r.status_code == requests.codes.ok:
                r_data = r.json()
                output = r_data['choices'][0]['message']['content']

        except Exception as e:
            logger.exception(f'error in post_processing_with_llm - {e}')

        return output

    def transcribe_results_to_vtt(self, transcribe_results, output_file):
        """
        Convert transcribe_results output to VTT format efficiently.

        Args:
            transcribe_results
            output_file

        Returns:
            str: VTT formatted string
        """
        try:
            def format_time(seconds):
                """Convert seconds to VTT timestamp format (HH:MM:SS.mmm)"""
                hours = int(seconds // 3600)
                minutes = int((seconds % 3600) // 60)
                secs = seconds % 60
                return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"

            # Start VTT content
            vtt_lines = ["WEBVTT", ""]

            subtitle_count = 1

            # Process each segment efficiently
            for segment_id, segment_data in transcribe_results.items():
                # Skip empty segments
                if not segment_data or segment_data is None:
                    continue

                # Handle segments that contain list of utterances
                if isinstance(segment_data, list):
                    for utterance in segment_data:
                        if utterance.get('data') and utterance['data'].get('text'):
                            start_time = utterance['from_time']
                            end_time = utterance['to_time']
                            text = utterance['data']['text'].strip()
                            speaker = utterance.get('speaker', '')

                            # Format speaker info if available
                            display_text = f"{speaker}: {text}" if speaker else text

                            # Add subtitle entry
                            vtt_lines.extend([
                                str(subtitle_count),
                                f"{format_time(start_time)} --> {format_time(end_time)}",
                                display_text,
                                ""
                            ])
                            subtitle_count += 1

                # Handle single utterance segments
                elif isinstance(segment_data, dict) and segment_data.get('data'):
                    if segment_data['data'].get('text'):
                        start_time = segment_data['from_time']
                        end_time = segment_data['to_time']
                        text = segment_data['data']['text'].strip()
                        speaker = segment_data.get('speaker', '')

                        # Format speaker info if available
                        display_text = f"{speaker}: {text}" if speaker else text

                        # Add subtitle entry
                        vtt_lines.extend([
                            str(subtitle_count),
                            f"{format_time(start_time)} --> {format_time(end_time)}",
                            display_text,
                            ""
                        ])
                        subtitle_count += 1

            # Join all lines
            vtt_content = "\n".join(vtt_lines)

            # Save to file if specified
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(vtt_content)

        except Exception as e:
            logger.exception(f'error in transcribe_results_to_vtt-{e}')

        finally:
            f.close()

    def alignment_results_to_vtt(self, alignment_data, output_file):
        """
        Convert WhisperX alignment output to VTT format efficiently.
        """

        def format_time(seconds):
            """Convert seconds to VTT timestamp format (HH:MM:SS.mmm)"""
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = seconds % 60
            return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"

        vtt_lines = ["WEBVTT", ""]
        subtitle_count = 1

        try:
            for segment_list in alignment_data.values():
                if not segment_list:
                    continue
                    
                # Handle both list and dict formats
                utterances = segment_list if isinstance(segment_list, list) else [segment_list]
                
                for utterance in utterances:
                    data = utterance.get('data', {})
                    segments = data.get('segments', [])
                    
                    if not segments:
                        continue

                    # Get timing from word segments (most accurate) or fallback to segments
                    word_segments = data.get('word_segments', [])
                    if word_segments:
                        start_time = word_segments[0]['start']
                        end_time = word_segments[-1]['end']
                    else:
                        start_time = segments[0]['start']
                        end_time = segments[-1]['end']

                    # Combine all text
                    full_text = ''.join(seg.get('text', '') for seg in segments).strip()
                    
                    if full_text:
                        speaker = utterance.get('speaker', '')
                        display_text = f"{speaker}: {full_text}" if speaker else full_text

                        vtt_lines.extend([
                            str(subtitle_count),
                            f"{format_time(start_time)} --> {format_time(end_time)}",
                            display_text,
                            ""
                        ])
                        subtitle_count += 1

            # Write to file
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(vtt_lines))
            
            return '\n'.join(vtt_lines)
            
        except Exception as e:
            logger.exception(f'Error in alignment_results_to_vtt: {e}')
            raise

        finally:
            f.close()

    def process(self, input_file, diarization_flag=True, alignment_model_flag=True, llm_postprocessing_flag=True, generate_vtt_flag=True, generate_subtitle_video_flag=False):
        
        to_delete = {'files':[], 'folders':[]}
        org_input_file = input_file

        kind = filetype.guess(input_file)
        if kind:
            file_type = kind.mime.split('/')[0]  # 'audio', 'video', etc.

        if file_type == 'video':
            input_audio, input_audio_filename = self.extract_audio(input_file)
            to_delete['files'].append(input_audio)
        else:
            input_audio = input_file

        logger.info(f"the audio file {input_audio} is started to process")

        full_text = ''
        transcribe_results = None
        alignment_results = None
        processed_video_path = None

        if diarization_flag:
            try:
                save_segment_directory = os.path.join('temp', 'temp_processing_audio_'+input_audio_filename.replace('.','_'))
                to_delete['folders'].append(save_segment_directory)

                input_audio, duration_in_seconds, sampling_flag = self.check_sampling_rate(input_audio)
                logger.info(f'checking sampling rate is done')
                if sampling_flag:
                    to_delete['files'].append(input_audio)

                diarization_result, segments = self.diarization(input_audio)
                # self.plot_diarization_result(segments)

                merged_segments = self.merge_segments(segments, seg_threshold=1)
                segment_audio_mapping = self.crop_without_overlap(input_audio, merged_segments, save_segment_directory, duration_in_seconds) # merged_segments or segments

                #if False:
                #    full_text, transcribe_results = self.transcribe(save_segment_directory)
                #    alignment_results = self.alignment(input_audio, transcribe_results)

                full_text, transcribe_results, alignment_results, srt_text = self.transcribe_n_alignment(save_segment_directory, 
                                                                                        merged_segments, alignment_model_flag
                                                                                        )
            except Exception as e:
                logger.info(f'error in diarization - {e}')

        else:
            input_audio, duration_in_seconds = self.check_sampling_rate(input_audio)
            full_text, transcribe_results, alignment_results, srt_text = self.transcribe_n_alignment_without_diarization(
                                                                    input_audio, alignment_model_flag)

        seg_str_text = ""
        llm_output = ""
        # Need to test the below logic codes
        if llm_postprocessing_flag:
            llm_str_text = []
            full_str_text = ""
            seg_str_text = ""

            for srt_text_one in srt_text:
                llm_output = self.post_processing_with_llm(srt_text_one['text'])
                llm_str_text.append({'text':llm_output, 
                                    'start':srt_text_one['start'],
                                    'end':srt_text_one['end']
                                    })
                seg_str_text += llm_output

                full_str_text += f"[text: {srt_text_one['text']}, from_time: {srt_text_one['start']}, to_time: {srt_text_one['end']}] \n"
            
            llm_output = self.post_processing_with_llm_full(full_str_text)
        
        if file_type == 'video' and alignment_model_flag and generate_subtitle_video_flag:
            processed_video_path = self.add_captions_to_video_enhanced(alignment_results, input_file)
            logger.info(f"Caption is added to the given input file - {processed_video_path}")
        
        if generate_vtt_flag:
            logger.info(f'generating vtt files started')

            filename = os.path.splitext(os.path.basename(org_input_file))[0]
            full_path = os.path.normpath(org_input_file)
            path_parts = full_path.split(os.sep)
            relative_path = path_parts[-2] if len(path_parts) > 1 else ''
            
            # Create output directory
            output_dir = os.path.join('data/vtt/original', relative_path)
            os.makedirs(output_dir, exist_ok=True)
            
            transcribe_vtt_filename = os.path.join(output_dir, filename.replace('.','_')+'_transcribe.vtt')
            alignment_vtt_filename = os.path.join(output_dir, filename.replace('.','_')+'_alignment.vtt')

            self.transcribe_results_to_vtt(transcribe_results, transcribe_vtt_filename)
            self.alignment_results_to_vtt(alignment_results, alignment_vtt_filename)

        model_output = [full_text, transcribe_results, alignment_results, srt_text]
        llm_outputs = [seg_str_text, llm_output]
        
        #deleting the processed files and folders
        for del_file in to_delete['files']:
            try:
                shutil.os.remove(del_file)
            except Exception as e:
                logger.exception(f"Error in deleting the temp processed files")

        try:
            for del_folder in to_delete['folders']:
                shutil.rmtree(del_folder)
        except Exception as e:
            logger.exception(f"Error in deleting the temp processed folder")
        
        return model_output, llm_output, processed_video_path, transcribe_vtt_filename, alignment_vtt_filename

def download_models_diarization():
    """
    Download pyannote/speaker-diarization-3.1 model 
    Reference - https://github.com/pyannote/pyannote-audio/blob/main/tutorials/applying_a_pipeline.ipynb
    """

    import yaml
    from huggingface_hub import hf_hub_download

    config = {
        "version": "3.1.0",
        "pipeline": {
            "name": "pyannote.audio.pipelines.SpeakerDiarization",
            "params": {
                "clustering": "AgglomerativeClustering",
                "embedding": "./wespeaker_pytorch_model.bin",
                "embedding_batch_size": 1,
                "embedding_exclude_overlap": True,
                "segmentation": "./segment_pytorch_model.bin",
                "segmentation_batch_size": 1
            }
        },
        "params": {
            "clustering": {
                "method": "centroid",
                "min_cluster_size": 12,
                "threshold": 0.7045654963945799
            },
            "segmentation": {
                "min_duration_off": 0.0
            }
        }
    }

    # Save to config.yaml
    with open("diarization_config.yaml", "w") as f:
        yaml.dump(config, f, sort_keys=False)

    print("✅ diarization_config.yaml created.")

    # Download the wespeaker model file
    wespeaker_model_path = hf_hub_download(repo_id="pyannote/wespeaker-voxceleb-resnet34-LM",
                                        filename="pytorch_model.bin",
                                        use_auth_token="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",
                                        cache_dir="./" # Download to /content/
                                        )
    print(f"Downloaded wespeaker model to: {wespeaker_model_path}")

    # Download the segmentation model file
    segmentation_model_path = hf_hub_download(repo_id="pyannote/segmentation-3.0",
                                            filename="pytorch_model.bin",
                                            use_auth_token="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",
                                            cache_dir="./" # Download to /content/
                                            )
    print(f"Downloaded segmentation model to: {segmentation_model_path}")

    # Update the config dictionary with the correct local paths
    config["pipeline"]["params"]["embedding"] = wespeaker_model_path
    config["pipeline"]["params"]["segmentation"] = segmentation_model_path

    # Save the updated config to config.yaml
    with open("diarization_config.yaml", "w") as f:
        yaml.dump(config, f, sort_keys=False)

    print("✅ config.yaml updated with local model paths.")

def download_models_alignment():
    from huggingface_hub import snapshot_download

    local_dir = snapshot_download(
        repo_id="eddiegulay/wav2vec2-large-xlsr-mvc-swahili",
        use_auth_token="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",  # replace with your actual HF token
        cache_dir="./"               # optional: specify local target directory
    )

    print("Model downloaded to:", local_dir)

    from transformers import AutoProcessor, AutoModelForCTC
    import torchaudio

    #local_dir = "./models/models--eddiegulay--wav2vec2-large-xlsr-mvc-swahili/snapshots/fc0d824e4ebacc09562436993497d350e9ac97c3"  # as returned above
    """
    processor = AutoProcessor.from_pretrained(local_dir)
    model = AutoModelForCTC.from_pretrained(local_dir)

    model = model.to("cuda")

    def transcribe(audio_path):
        # Load the audio file
        print('test transcribe started')
        audio_input, sample_rate = torchaudio.load(audio_path)
        target_sample_rate = 16000
        audio_input = torchaudio.transforms.Resample(orig_freq=sample_rate, new_freq=target_sample_rate)(audio_input)

        # Preprocess the audio data
        input_dict = processor(audio_input[0], return_tensors="pt", padding=True, sampling_rate=16000)

        # Perform inference and transcribe
        logits = model(input_dict.input_values.to("cuda")).logits
        pred_ids = torch.argmax(logits, dim=-1)[0]
        transcription = processor.decode(pred_ids)

        return transcription

    transcript = transcribe('test2.mp3')
    transcript
    """

if __name__ == '__main__':
    # download_models_diarization()
    # download_models_alignment()
    # to download whisper model - use this command 
    """
    ct2-transformers-converter   --model openai/whisper-large-v3   --output_dir whisper-large-v3-turbo-ct2   --copy_files tokenizer.json preprocessor_config.json   --quantization float16
    """

    obj = SpeechToText("sw", "whisper-large-v3-turbo-ct2", "diarization_config.yaml", "eddiegulay/wav2vec2-large-xlsr-mvc-swahili",
                       "http://192.168.20.135:5012/v1/chat/completions")
    obj.process('test2.wav', diarization_flag=True, alignment_model_flag=True, llm_postprocessing_flag=False)

"""
save diarization_config.yaml using this -

    ""
    version: 3.1.0
    pipeline:
    name: pyannote.audio.pipelines.SpeakerDiarization
    params:
        clustering: AgglomerativeClustering
        embedding: ./models--pyannote--wespeaker-voxceleb-resnet34-LM/snapshots/837717ddb9ff5507820346191109dc79c958d614/pytorch_model.bin
        embedding_batch_size: 1
        embedding_exclude_overlap: true
        segmentation: ./models--pyannote--segmentation-3.0/snapshots/e66f3d3b9eb0873085418a7b813d3b369bf160bb/pytorch_model.bin
        segmentation_batch_size: 1
    params:
    clustering:
        method: centroid
        min_cluster_size: 12
        threshold: 0.7045654963945799
    segmentation:
        min_duration_off: 0.0
    ""

    warning - in embedding - it is better to mention the pyannote in the embedding model path
            for reference - https://github.com/pyannote/pyannote-audio/issues/1660
"""
