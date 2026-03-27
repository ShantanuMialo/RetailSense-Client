from gtts import gTTS

text = """
I recently visited the store and I have to say, it was a wonderful experience overall. 
The moment I walked in, I was greeted by a clean and well-organized environment. 
The shelves were neatly stocked and easy to navigate. 
The staff members were friendly, approachable, and very helpful whenever I had a question. 
The checkout process was smooth and quick, with no long waiting lines. 
The pricing was fair and there were some great deals available as well. 
I will definitely be coming back and would highly recommend this store to anyone looking for a pleasant shopping experience.
"""

tts = gTTS(text=text, lang='en', slow=False)
tts.save("store_review.mp3")
print("Audio saved as store_review.mp3")
