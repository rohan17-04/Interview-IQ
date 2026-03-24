import time
import threading
import random
import subprocess
import os
from speech_model.live_speech_evaluator import (
    record_audio_only,
    analyze_audio_only,
    analyze_audio_file,
    set_recording_duration,
    preload_model
)
from video_model.video_analyzer import run_video_analysis, analyze_video_file
from backend.db import get_connection

# Default interview duration (seconds)
INTERVIEW_DURATION = 30

# Interview questions bank organized by category
INTERVIEW_QUESTIONS = {
    "introduction": [
        "Tell me about yourself and your background.",
        "Walk me through your resume.",
        "What makes you unique?"
    ],
    "strengths": [
        "What are your greatest strengths?",
        "What skills would you bring to this role?",
        "What do you consider your biggest professional achievement?"
    ],
    "weaknesses": [
        "What are your weaknesses?",
        "What areas are you working to improve?",
        "Describe a time when you failed and what you learned."
    ],
    "behavioral": [
        "Describe a challenging situation you faced and how you handled it.",
        "Tell me about a time you worked in a team.",
        "How do you handle stress and pressure?",
        "Give an example of when you showed leadership.",
        "Describe a conflict with a coworker and how you resolved it."
    ],
    "motivation": [
        "Why do you want to work at this company?",
        "Where do you see yourself in five years?",
        "Why should we hire you?",
        "What motivates you?",
        "Why are you leaving your current job?"
    ],
    "situational": [
        "How would you handle a difficult customer?",
        "What would you do if you disagreed with your manager?",
        "How do you prioritize tasks when everything is urgent?"
    ]
}

# Flat list for random selection
ALL_QUESTIONS = [q for questions in INTERVIEW_QUESTIONS.values() for q in questions]


def get_random_question(category=None):
    """Get a random interview question."""
    if category and category in INTERVIEW_QUESTIONS:
        return random.choice(INTERVIEW_QUESTIONS[category])
    return random.choice(ALL_QUESTIONS)


def get_question_categories():
    """Get all question categories."""
    return list(INTERVIEW_QUESTIONS.keys())


def run_interview(question=None, duration=None):
    """
    Run the full interview with audio and video analysis.
    
    Flow:
    1. Select/display question
    2. Start audio + video recording simultaneously
    3. Wait for recording to complete
    4. Analyze audio (speech-to-text, metrics)
    5. Compile video analysis results
    6. Generate comprehensive feedback
    7. Return all results
    """
    global INTERVIEW_DURATION
    
    # Set duration
    if duration is not None:
        INTERVIEW_DURATION = duration
    
    # Sync duration with audio recorder
    set_recording_duration(INTERVIEW_DURATION)
    
    video_result = {}
    audio_recording_success = False
    
    # Get interview question
    if question is None:
        question = get_random_question()
    
    print("\n" + "="*50)
    print("🎤 AI INTERVIEW COACH")
    print("="*50)
    print(f"\n📝 Question: {question}")
    print(f"\n⏱️  Duration: {INTERVIEW_DURATION} seconds")
    print("\n🚀 Recording started - Speak clearly!\n")

    # THREADS for parallel recording
    def audio_job():
        nonlocal audio_recording_success
        audio_recording_success = record_audio_only(duration=INTERVIEW_DURATION)

    def video_job():
        nonlocal video_result
        video_result = run_video_analysis(duration=INTERVIEW_DURATION)

    audio_thread = threading.Thread(target=audio_job)
    video_thread = threading.Thread(target=video_job)

    # START BOTH TOGETHER
    start_time = time.time()
    audio_thread.start()
    video_thread.start()

    # WAIT FOR RECORDING TO FINISH
    audio_thread.join()
    video_thread.join()
    
    actual_duration = time.time() - start_time

    print(f"\n⏹️ Recording finished ({actual_duration:.1f}s)")
    print("🔍 Analyzing your response...\n")

    # ANALYZE AUDIO
    audio_result = analyze_audio_only()

    # Generate comprehensive feedback
    feedback = generate_comprehensive_feedback(audio_result, video_result)

    # SAVE TO DATABASE (non-blocking)
    try:
        save_to_database(audio_result, video_result, question)
    except Exception as e:
        print(f"⚠️ Database save skipped: {e}")

    print("✅ Analysis complete!\n")

    return {
        "question": question,
        "duration": int(actual_duration),
        "audio": audio_result,
        "video": video_result,
        "feedback": feedback
    }


def generate_comprehensive_feedback(audio_result, video_result):
    """Generate actionable feedback based on all analysis."""
    feedback = []
    
    # Audio-based feedback
    if audio_result.get("confidence") == "Low":
        feedback.append({
            "category": "Confidence",
            "issue": "Your confidence level appears low.",
            "suggestion": "Try speaking with more conviction. Practice power poses before interviews and take deep breaths."
        })
    
    if audio_result.get("clarity") in ["Too Slow", "Slow"]:
        feedback.append({
            "category": "Speech Pace",
            "issue": "You're speaking too slowly.",
            "suggestion": "Increase your pace slightly to maintain engagement. Aim for 130-150 words per minute."
        })
    elif audio_result.get("clarity") in ["Fast", "Too Fast"]:
        feedback.append({
            "category": "Speech Pace",
            "issue": "You're speaking too quickly.",
            "suggestion": "Slow down to ensure clarity. Pause between key points for emphasis."
        })
    
    if audio_result.get("filler_level") in ["High", "Excessive"]:
        feedback.append({
            "category": "Filler Words",
            "issue": f"High filler word usage detected ({audio_result.get('fillers', 0)} fillers).",
            "suggestion": "Practice pausing instead of using fillers. Record yourself and identify patterns."
        })
    
    if audio_result.get("tone") in ["Very Monotone", "Monotone"]:
        feedback.append({
            "category": "Tone",
            "issue": "Your tone lacks variation.",
            "suggestion": "Vary your pitch to emphasize important points. Practice reading with emotion."
        })
    
    # Video-based feedback
    eye_contact = video_result.get("eye_contact_percentage", 0)
    if eye_contact < 50:
        feedback.append({
            "category": "Eye Contact",
            "issue": f"Low eye contact ({eye_contact}%).",
            "suggestion": "Look directly at the camera. Place a sticky note near the camera as a reminder."
        })
    
    expression = video_result.get("most_common_expression", "")
    if expression == "Tensed":
        feedback.append({
            "category": "Facial Expression",
            "issue": "You appear tense during the interview.",
            "suggestion": "Relax your facial muscles. Practice smiling naturally before speaking."
        })
    
    posture = video_result.get("posture_rating", "")
    if posture in ["Poor", "Needs Improvement"]:
        feedback.append({
            "category": "Posture",
            "issue": "Your posture needs improvement.",
            "suggestion": "Sit up straight with shoulders back. Keep your head level with the camera."
        })
    
    # Positive feedback
    if audio_result.get("confidence") == "High" and eye_contact >= 70:
        feedback.append({
            "category": "Overall",
            "issue": None,
            "suggestion": "Great job! Your answer showed confidence and good engagement."
        })
    
    return feedback


def run_interview_from_files(video_path, audio_path, question, duration=30):
    """
    Run interview analysis on uploaded video and audio files.
    This is used when the browser records and uploads the media.
    Handles WebM format from browser MediaRecorder.
    """
    print("\n" + "="*50)
    print("🎤 AI INTERVIEW COACH - File Analysis")
    print("="*50)
    print(f"\n📝 Question: {question}")
    print(f"📹 Video: {video_path} ({os.path.getsize(video_path) / 1024:.1f} KB)" if os.path.exists(video_path) else f"📹 Video: {video_path} (NOT FOUND)")
    print(f"🎵 Audio: {audio_path} ({os.path.getsize(audio_path) / 1024:.1f} KB)" if os.path.exists(audio_path) else f"🎵 Audio: {audio_path} (NOT FOUND)")
    
    video_result = {}
    audio_result = {}
    
    # Convert webm to wav for better audio analysis compatibility
    wav_path = audio_path.replace('.webm', '.wav')
    temp_files = []
    
    try:
        if audio_path.endswith('.webm'):
            print("\n🔄 Converting audio from WebM to WAV...")
            # Use ffmpeg with proper settings for speech recognition
            result = subprocess.run(
                [
                    'ffmpeg', '-y', '-i', audio_path,
                    '-ar', '16000',      # Sample rate for speech
                    '-ac', '1',          # Mono channel
                    '-acodec', 'pcm_s16le',  # PCM format
                    '-f', 'wav',
                    wav_path
                ],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode == 0 and os.path.exists(wav_path):
                file_size = os.path.getsize(wav_path)
                print(f"✅ Audio converted successfully: {file_size / 1024:.1f} KB")
                temp_files.append(wav_path)
            else:
                print(f"⚠️ FFmpeg conversion issue: {result.stderr[:200] if result.stderr else 'Unknown'}")
                wav_path = audio_path  # Fall back to original
        else:
            wav_path = audio_path
            
    except subprocess.TimeoutExpired:
        print("⚠️ Audio conversion timed out, using original file")
        wav_path = audio_path
    except FileNotFoundError:
        print("⚠️ FFmpeg not found - please install FFmpeg for better audio analysis")
        wav_path = audio_path
    except Exception as e:
        print(f"⚠️ Audio conversion error: {e}")
        wav_path = audio_path
    
    # Run video and audio analysis in parallel for speed
    def video_job():
        nonlocal video_result
        try:
            print("\n📹 Starting video analysis...")
            video_result = analyze_video_file(video_path)
            print(f"✅ Video analysis done: Eye Contact={video_result.get('eye_contact_percentage', 0)}%, Posture={video_result.get('posture_rating', 'N/A')}")
        except Exception as e:
            print(f"❌ Video analysis error: {e}")
            import traceback
            traceback.print_exc()
            video_result = {
                "eye_contact_percentage": 0,
                "eye_contact_rating": "Error",
                "most_common_expression": "Unknown",
                "posture_rating": "N/A",
                "posture_score": 50,
                "error": str(e)
            }
    
    def audio_job():
        nonlocal audio_result
        try:
            print("\n🎵 Starting audio analysis...")
            audio_result = analyze_audio_file(wav_path)
            print(f"✅ Audio analysis done: WPM={audio_result.get('wpm', 0)}, Confidence={audio_result.get('confidence', 'N/A')}, Fillers={audio_result.get('fillers', 0)}")
        except Exception as e:
            print(f"❌ Audio analysis error: {e}")
            import traceback
            traceback.print_exc()
            audio_result = {
                "transcript": "",
                "wpm": 0,
                "clarity": "Error",
                "fluency": "N/A",
                "tone": "N/A",
                "confidence": "Low",
                "fillers": 0,
                "filler_level": "N/A",
                "error": str(e)
            }
    
    # Start both analyses in parallel
    video_thread = threading.Thread(target=video_job)
    audio_thread = threading.Thread(target=audio_job)
    
    start_time = time.time()
    video_thread.start()
    audio_thread.start()
    
    # Wait for both to complete
    video_thread.join(timeout=120)  # 2 minute timeout
    audio_thread.join(timeout=120)
    
    actual_duration = time.time() - start_time
    print(f"\n✅ Analysis complete in {actual_duration:.1f}s")
    
    # Cleanup temp files
    for temp_file in temp_files:
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except:
            pass
    
    # Log final results
    print(f"\n--- FINAL RESULTS ---")
    print(f"Audio: WPM={audio_result.get('wpm', 0)}, Fillers={audio_result.get('fillers', 0)}, Confidence={audio_result.get('confidence', 'N/A')}")
    print(f"Video: Eye Contact={video_result.get('eye_contact_percentage', 0)}%, Expression={video_result.get('most_common_expression', 'N/A')}, Posture={video_result.get('posture_rating', 'N/A')}")
    print(f"Transcript: {audio_result.get('transcript', '')[:100]}..." if len(audio_result.get('transcript', '')) > 100 else f"Transcript: {audio_result.get('transcript', '')}")
    
    # Generate comprehensive feedback
    feedback = generate_comprehensive_feedback(audio_result, video_result)
    
    # Try to save to database (non-blocking, don't fail if DB unavailable)
    try:
        save_to_database(audio_result, video_result, question)
    except Exception as e:
        print(f"⚠️ Database save skipped: {e}")
    
    return {
        "question": question,
        "duration": duration,
        "audio": audio_result,
        "video": video_result,
        "feedback": feedback
    }


def save_to_database(audio_result, video_result, question):
    """Save interview results to the database."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO interview_results
        (question, transcript, speech_wpm, speech_clarity, speech_fluency,
         speech_tone, speech_confidence, filler_count, filler_level,
         eye_contact_percentage, eye_contact_rating, most_common_expression,
         posture_rating, multiple_persons, eyes_closed_count, duration_seconds)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            question,
            audio_result.get("transcript", ""),
            audio_result.get("wpm", 0),
            audio_result.get("clarity", "Unknown"),
            audio_result.get("fluency", "Unknown"),
            audio_result.get("tone", "Unknown"),
            audio_result.get("confidence", "Unknown"),
            audio_result.get("fillers", 0),
            audio_result.get("filler_level", "Unknown"),
            video_result.get("eye_contact_percentage", 0),
            video_result.get("eye_contact_rating", "Unknown"),
            video_result.get("most_common_expression", "Unknown"),
            video_result.get("posture_rating", "Unknown"),
            video_result.get("multiple_persons", 0),
            video_result.get("eyes_closed_count", 0),
            video_result.get("duration_seconds", 0)
        )
    )

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Results saved to database")

