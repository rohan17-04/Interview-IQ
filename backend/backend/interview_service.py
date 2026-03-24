import time
import threading
from speech_model.live_speech_evaluator import (
    record_audio_only,
    analyze_audio_only
)
from video_model.video_analyzer import run_video_analysis
from backend.db import get_connection

INTERVIEW_DURATION = 10  # seconds

# Interview questions bank
INTERVIEW_QUESTIONS = [
    "Tell me about yourself and your background.",
    "What are your greatest strengths and weaknesses?",
    "Why do you want to work at this company?",
    "Describe a challenging situation you faced and how you handled it.",
    "Where do you see yourself in five years?",
    "Why should we hire you?",
    "Tell me about a time you worked in a team.",
    "How do you handle stress and pressure?",
    "What motivates you?",
    "Do you have any questions for us?"
]


def get_random_question():
    import random
    return random.choice(INTERVIEW_QUESTIONS)


def run_interview(question=None):
    """Run the full interview with audio and video analysis."""
    video_result = {}
    
    # Get interview question
    if question is None:
        question = get_random_question()
    
    print(f"\n📝 Interview Question: {question}")
    print("\n🚀 Interview started (Audio + Video together)")
    print(f"⏱️ You have {INTERVIEW_DURATION} seconds to answer.\n")

    # THREADS
    audio_thread = threading.Thread(target=record_audio_only)

    def video_job():
        nonlocal video_result
        video_result = run_video_analysis(duration=INTERVIEW_DURATION)

    video_thread = threading.Thread(target=video_job)

    # START BOTH TOGETHER
    audio_thread.start()
    video_thread.start()

    # WAIT FOR INTERVIEW TO FINISH
    audio_thread.join()
    video_thread.join()

    print("\n⏹️ Recording finished. Analyzing...")

    # ANALYZE AUDIO AFTER INTERVIEW
    audio_result = analyze_audio_only()

    # Generate comprehensive feedback
    feedback = generate_comprehensive_feedback(audio_result, video_result)

    # SAVE TO DATABASE
    try:
        save_to_database(audio_result, video_result, question)
    except Exception as e:
        print(f"⚠️ Database save failed: {e}")

    return {
        "question": question,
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

