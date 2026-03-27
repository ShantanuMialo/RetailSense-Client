import requests
import io

def test_add_open_feedbacks_with_audio(store_id, feedback, token, audio_file_path=None, base_url="http://localhost:9990"):
    headers = {"x-access-token": f"{token}"}
    data = {"store_id": str(store_id), "feedback": feedback}
    files = {}
    
    if audio_file_path:
        files["audio"] = (audio_file_path.split("/")[-1], open(audio_file_path, "rb"), "audio/wav")
    
    response = requests.post(f"{base_url}/add_open_feedbacks_with_audio", headers=headers, data=data, files=files)
    print(response.json())


# ── Call it ──
test_add_open_feedbacks_with_audio(
    store_id=1,
    feedback="The store was clean.",
    token="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjoxLCJleHAiOjE3NzQ2MjM0Nzl9.sBkLxWPpaAeY1C3EyNUDriwp11eOFOw_jgc4njCbBns",
    audio_file_path="store_review.mp3"  # remove this line if no audio
)
