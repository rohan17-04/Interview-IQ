def analyze_interview(video_file, audio_file):
    # save files
    video_path = f"uploads/{video_file.filename}"
    audio_path = f"uploads/{audio_file.filename}"

    with open(video_path, "wb") as v:
        v.write(video_file.file.read())

    with open(audio_path, "wb") as a:
        a.write(audio_file.file.read())

    # call your existing logic here
    # face analysis from video_path
    # speech analysis from audio_path

    return {
        "eye_contact": "Good",
        "expression": "Neutral",
        "speech_wpm": 120,
        "fillers": 3,
        "confidence": "Medium"
    }
