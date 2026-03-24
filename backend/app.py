from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os
import sys
import uuid
import json
import tempfile
import shutil
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.interview_service import (
    run_interview, 
    run_interview_from_files,
    get_random_question, 
    get_question_categories,
    INTERVIEW_QUESTIONS,
    ALL_QUESTIONS,
    INTERVIEW_DURATION
)

app = FastAPI(
    title="AI Interview Coach",
    description="Holistic Interview Intelligence Platform - Analyze verbal and non-verbal communication",
    version="2.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================= SESSION STORAGE =================
# Store interview sessions in memory (for production, use Redis or database)
interview_sessions: Dict[str, Dict[str, Any]] = {}


# Request/Response Models
class InterviewRequest(BaseModel):
    question: Optional[str] = None
    duration: Optional[int] = 30
    category: Optional[str] = None


class SingleQuestionRequest(BaseModel):
    session_id: str
    question: str
    duration: Optional[int] = 30


class QuestionResponse(BaseModel):
    question: str
    category: Optional[str] = None
    preparation_time: int = 10
    answer_duration: int = 30


# ================= ENDPOINTS =================

@app.get("/")
def root():
    return {
        "message": "AI Interview Coach API",
        "version": "2.0.0",
        "description": "Holistic Interview Intelligence - Verbal & Non-verbal Analysis",
        "endpoints": {
            "health": "GET /health",
            "get_question": "GET /get-question",
            "get_question_by_category": "GET /get-question?category=behavioral",
            "categories": "GET /categories",
            "all_questions": "GET /questions",
            "start_interview": "POST /start-interview"
        }
    }


@app.get("/health")
def health():
    return {
        "status": "ok", 
        "service": "AI Interview Coach",
        "version": "2.0.0"
    }


@app.get("/get-question")
def get_question(category: Optional[str] = None):
    """
    Get a random interview question.
    Optionally filter by category: introduction, strengths, weaknesses, behavioral, motivation, situational
    """
    question = get_random_question(category)
    return {
        "question": question,
        "category": category,
        "preparation_time": 10,
        "answer_duration": INTERVIEW_DURATION
    }


@app.get("/categories")
def list_categories():
    """Get all question categories."""
    categories = get_question_categories()
    return {
        "categories": categories,
        "descriptions": {
            "introduction": "Self-introduction and background questions",
            "strengths": "Questions about your strengths and achievements",
            "weaknesses": "Questions about areas of improvement",
            "behavioral": "Situational questions about past experiences",
            "motivation": "Questions about career goals and motivation",
            "situational": "Hypothetical scenario questions"
        }
    }


@app.get("/questions")
def list_questions(category: Optional[str] = None):
    """Get all available interview questions, optionally filtered by category."""
    if category and category in INTERVIEW_QUESTIONS:
        questions = INTERVIEW_QUESTIONS[category]
        return {
            "category": category,
            "questions": questions,
            "total": len(questions)
        }
    return {
        "questions_by_category": INTERVIEW_QUESTIONS,
        "all_questions": ALL_QUESTIONS,
        "total": len(ALL_QUESTIONS)
    }


# ================= NEW MULTI-QUESTION FLOW =================

@app.post("/session/start")
def start_session():
    """
    Start a new interview session.
    Returns a session_id to track multiple questions.
    """
    session_id = str(uuid.uuid4())
    interview_sessions[session_id] = {
        "created_at": datetime.now().isoformat(),
        "questions": [],
        "results": [],
        "total_duration": 0
    }
    return {
        "session_id": session_id,
        "message": "Interview session started",
        "created_at": interview_sessions[session_id]["created_at"]
    }


@app.post("/session/answer")
def record_answer(request: SingleQuestionRequest):
    """
    Record and analyze a single question answer.
    """
    session_id = request.session_id
    
    if session_id not in interview_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    try:
        # Run interview for this question
        result = run_interview(question=request.question, duration=request.duration or 30)
        
        # Store result in session
        question_num = len(interview_sessions[session_id]["questions"]) + 1
        interview_sessions[session_id]["questions"].append(request.question)
        interview_sessions[session_id]["results"].append(result)
        interview_sessions[session_id]["total_duration"] += result.get("duration", 0)
        
        return {
            "question_number": question_num,
            "question": request.question,
            "audio": result.get("audio", {}),
            "video": result.get("video", {}),
            "feedback": result.get("feedback", [])
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze-recording")
async def analyze_recording(
    session_id: str = Form(...),
    question: str = Form(...),
    duration: int = Form(30),
    video: UploadFile = File(...),
    audio: UploadFile = File(...)
):
    """
    Analyze uploaded video and audio recordings.
    This receives the actual recorded media from the browser.
    """
    print("\n" + "="*60)
    print("📥 RECEIVED RECORDING FOR ANALYSIS")
    print("="*60)
    
    if session_id not in interview_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Use uploads directory for debugging (keeps files)
    debug_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads", f"debug_{session_id[:8]}")
    os.makedirs(debug_dir, exist_ok=True)
    
    try:
        # Read uploaded file contents
        video_content = await video.read()
        audio_content = await audio.read()
        
        print(f"📹 Video upload: {len(video_content)} bytes, filename: {video.filename}")
        print(f"🎵 Audio upload: {len(audio_content)} bytes, filename: {audio.filename}")
        
        # Check if files are empty
        if len(audio_content) < 1000:
            print("⚠️ WARNING: Audio file is very small or empty!")
        if len(video_content) < 1000:
            print("⚠️ WARNING: Video file is very small or empty!")
        
        # Save files for analysis
        video_path = os.path.join(debug_dir, "video.webm")
        audio_path = os.path.join(debug_dir, "audio.webm")
        
        with open(video_path, "wb") as f:
            f.write(video_content)
        print(f"✅ Saved video to: {video_path}")
        
        with open(audio_path, "wb") as f:
            f.write(audio_content)
        print(f"✅ Saved audio to: {audio_path}")
        
        # Verify files exist and have content
        if os.path.exists(audio_path):
            actual_size = os.path.getsize(audio_path)
            print(f"✅ Audio file verified: {actual_size} bytes on disk")
        else:
            print("❌ Audio file NOT saved!")
        
        # Run analysis on the uploaded files
        print("\n🔍 Starting analysis...")
        result = run_interview_from_files(
            video_path=video_path,
            audio_path=audio_path,
            question=question,
            duration=duration
        )
        
        # Log the results
        print("\n📊 ANALYSIS RESULTS:")
        print(f"   Transcript: {result.get('audio', {}).get('transcript', 'NONE')[:100]}")
        print(f"   WPM: {result.get('audio', {}).get('wpm', 0)}")
        print(f"   Fillers: {result.get('audio', {}).get('fillers', 0)}")
        print(f"   Eye Contact: {result.get('video', {}).get('eye_contact_percentage', 0)}%")
        
        # Store result in session
        question_num = len(interview_sessions[session_id]["questions"]) + 1
        interview_sessions[session_id]["questions"].append(question)
        interview_sessions[session_id]["results"].append(result)
        interview_sessions[session_id]["total_duration"] += result.get("duration", duration)
        
        return {
            "question_number": question_num,
            "question": question,
            "audio": result.get("audio", {}),
            "video": result.get("video", {}),
            "feedback": result.get("feedback", [])
        }
        
    except Exception as e:
        import traceback
        print(f"\n❌ ERROR in analyze_recording:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/session/end/{session_id}")
def end_session(session_id: str):
    """
    End the interview session and get aggregated analysis.
    """
    if session_id not in interview_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = interview_sessions[session_id]
    results = session["results"]
    
    if not results:
        raise HTTPException(status_code=400, detail="No questions answered in this session")
    
    # Aggregate metrics
    total_questions = len(results)
    
    # Audio aggregation
    total_wpm = 0
    total_fillers = 0
    confidence_scores = {"High": 0, "Medium": 0, "Low": 0}
    clarity_scores = []
    fluency_scores = []
    tone_scores = []
    transcripts = []
    
    # Video aggregation
    total_eye_contact = 0
    expression_counts = {}
    posture_scores = []
    
    for i, result in enumerate(results):
        audio = result.get("audio", {})
        video = result.get("video", {})
        
        # Audio
        total_wpm += audio.get("wpm", 0)
        total_fillers += audio.get("fillers", 0)
        conf = audio.get("confidence", "Medium")
        if conf in confidence_scores:
            confidence_scores[conf] += 1
        clarity_scores.append(audio.get("clarity", "N/A"))
        fluency_scores.append(audio.get("fluency", "N/A"))
        tone_scores.append(audio.get("tone", "N/A"))
        transcripts.append({
            "question": session["questions"][i],
            "answer": audio.get("transcript", "")
        })
        
        # Video
        total_eye_contact += video.get("eye_contact_percentage", 0)
        expr = video.get("most_common_expression", "Neutral")
        expression_counts[expr] = expression_counts.get(expr, 0) + 1
        posture_scores.append(video.get("posture_score", 50))
    
    # Calculate averages
    avg_wpm = round(total_wpm / total_questions)
    avg_eye_contact = round(total_eye_contact / total_questions)
    avg_posture = round(sum(posture_scores) / len(posture_scores)) if posture_scores else 50
    
    # Determine overall ratings
    dominant_confidence = max(confidence_scores, key=confidence_scores.get)
    most_common_expression = max(expression_counts, key=expression_counts.get) if expression_counts else "Neutral"
    
    # Calculate overall score
    overall_score = 0
    if dominant_confidence == "High": overall_score += 30
    elif dominant_confidence == "Medium": overall_score += 20
    else: overall_score += 10
    
    overall_score += min(30, avg_eye_contact * 0.3)
    overall_score += min(20, avg_posture * 0.2)
    
    # Bonus for answering more questions
    overall_score += min(20, total_questions * 2)
    
    overall_score = min(100, round(overall_score))
    
    # Generate comprehensive feedback
    final_feedback = generate_final_feedback(
        avg_wpm, total_fillers, dominant_confidence,
        avg_eye_contact, most_common_expression, avg_posture,
        total_questions
    )
    
    # Determine ratings
    eye_rating = "Excellent" if avg_eye_contact >= 70 else "Good" if avg_eye_contact >= 50 else "Needs Improvement"
    posture_rating = "Excellent" if avg_posture >= 80 else "Good" if avg_posture >= 60 else "Needs Improvement"
    
    aggregated_result = {
        "session_id": session_id,
        "total_questions": total_questions,
        "total_duration": session["total_duration"],
        "overall_score": overall_score,
        "summary": {
            "speech": {
                "average_wpm": avg_wpm,
                "total_fillers": total_fillers,
                "dominant_confidence": dominant_confidence,
                "confidence_breakdown": confidence_scores
            },
            "video": {
                "average_eye_contact": avg_eye_contact,
                "eye_contact_rating": eye_rating,
                "most_common_expression": most_common_expression,
                "expression_breakdown": expression_counts,
                "average_posture_score": avg_posture,
                "posture_rating": posture_rating
            }
        },
        "transcripts": transcripts,
        "individual_results": [
            {
                "question_number": i + 1,
                "question": session["questions"][i],
                "audio": r.get("audio", {}),
                "video": r.get("video", {})
            }
            for i, r in enumerate(results)
        ],
        "feedback": final_feedback,
        "created_at": session["created_at"],
        "ended_at": datetime.now().isoformat()
    }
    
    # Store final result for download
    interview_sessions[session_id]["final_result"] = aggregated_result
    
    return aggregated_result


def generate_final_feedback(avg_wpm, total_fillers, confidence, eye_contact, expression, posture, num_questions):
    """Generate comprehensive feedback based on aggregated metrics."""
    feedback = []
    
    # Confidence feedback
    if confidence == "High":
        feedback.append({
            "category": "Confidence",
            "type": "positive",
            "message": "Excellent confidence level throughout the interview!",
            "tip": "Keep maintaining this strong presence in real interviews."
        })
    elif confidence == "Low":
        feedback.append({
            "category": "Confidence",
            "type": "improvement",
            "message": "Your confidence could be improved.",
            "tip": "Practice power poses before interviews. Speak with conviction and maintain good posture."
        })
    
    # Speech pace feedback
    if avg_wpm < 100:
        feedback.append({
            "category": "Speech Pace",
            "type": "improvement",
            "message": f"Your average speaking pace ({avg_wpm} WPM) is slow.",
            "tip": "Try to increase your pace slightly to 120-150 WPM for better engagement."
        })
    elif avg_wpm > 170:
        feedback.append({
            "category": "Speech Pace",
            "type": "improvement",
            "message": f"Your average speaking pace ({avg_wpm} WPM) is fast.",
            "tip": "Slow down a bit to ensure clarity. Pause between key points."
        })
    else:
        feedback.append({
            "category": "Speech Pace",
            "type": "positive",
            "message": f"Good speaking pace ({avg_wpm} WPM).",
            "tip": "Your pace is ideal for clear communication."
        })
    
    # Filler words feedback
    avg_fillers_per_q = total_fillers / num_questions if num_questions > 0 else 0
    if avg_fillers_per_q > 3:
        feedback.append({
            "category": "Filler Words",
            "type": "improvement",
            "message": f"You used {total_fillers} filler words across {num_questions} questions.",
            "tip": "Practice pausing instead of using fillers like 'um', 'uh', 'like'. Silence is more powerful."
        })
    else:
        feedback.append({
            "category": "Filler Words",
            "type": "positive",
            "message": "Good control over filler words!",
            "tip": "Continue being mindful of unnecessary fillers."
        })
    
    # Eye contact feedback
    if eye_contact >= 70:
        feedback.append({
            "category": "Eye Contact",
            "type": "positive",
            "message": f"Excellent eye contact ({eye_contact}%)!",
            "tip": "Great job maintaining camera focus. This shows engagement."
        })
    elif eye_contact < 50:
        feedback.append({
            "category": "Eye Contact",
            "type": "improvement",
            "message": f"Your eye contact needs improvement ({eye_contact}%).",
            "tip": "Look directly at the camera. Place a sticky note near it as a reminder."
        })
    
    # Expression feedback
    if expression == "Tensed":
        feedback.append({
            "category": "Facial Expression",
            "type": "improvement",
            "message": "You appeared tense during the interview.",
            "tip": "Relax your face muscles. Practice smiling naturally before speaking."
        })
    elif expression == "Smiling":
        feedback.append({
            "category": "Facial Expression",
            "type": "positive",
            "message": "Great! You maintained a pleasant expression.",
            "tip": "A friendly demeanor creates positive impressions."
        })
    
    # Posture feedback
    if posture >= 70:
        feedback.append({
            "category": "Posture",
            "type": "positive",
            "message": "Good posture throughout the interview!",
            "tip": "Maintaining good posture shows professionalism."
        })
    else:
        feedback.append({
            "category": "Posture",
            "type": "improvement",
            "message": "Your posture could be improved.",
            "tip": "Sit up straight with shoulders back. Keep your head level with the camera."
        })
    
    return feedback


@app.get("/session/download/{session_id}")
def download_report(session_id: str, format: str = "txt"):
    """
    Download the interview report.
    Supports formats: txt, pdf
    """
    if session_id not in interview_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = interview_sessions[session_id]
    
    if "final_result" not in session:
        raise HTTPException(status_code=400, detail="Session not ended yet. Call /session/end first.")
    
    result = session["final_result"]
    
    # Generate report text
    report = f"""
================================================================================
                    AI INTERVIEW COACH - PERFORMANCE REPORT
================================================================================

Session ID: {session_id}
Date: {result['created_at'][:10]}
Total Questions: {result['total_questions']}
Total Duration: {result['total_duration']} seconds

================================================================================
                              OVERALL SCORE: {result['overall_score']}%
================================================================================

--- SPEECH ANALYSIS ---
Average Speaking Rate: {result['summary']['speech']['average_wpm']} WPM
Dominant Confidence Level: {result['summary']['speech']['dominant_confidence']}
Total Filler Words: {result['summary']['speech']['total_fillers']}
Confidence Breakdown:
  - High: {result['summary']['speech']['confidence_breakdown'].get('High', 0)} questions
  - Medium: {result['summary']['speech']['confidence_breakdown'].get('Medium', 0)} questions
  - Low: {result['summary']['speech']['confidence_breakdown'].get('Low', 0)} questions

--- BODY LANGUAGE ANALYSIS ---
Average Eye Contact: {result['summary']['video']['average_eye_contact']}% ({result['summary']['video']['eye_contact_rating']})
Most Common Expression: {result['summary']['video']['most_common_expression']}
Average Posture Score: {result['summary']['video']['average_posture_score']} ({result['summary']['video']['posture_rating']})

================================================================================
                           QUESTIONS & RESPONSES
================================================================================
"""
    
    for i, transcript in enumerate(result['transcripts'], 1):
        report += f"""
Question {i}: {transcript['question']}
Your Answer: {transcript['answer'] if transcript['answer'] else '[No speech detected]'}
{'-' * 60}
"""
    
    report += """
================================================================================
                           ACTIONABLE FEEDBACK
================================================================================
"""
    
    for fb in result['feedback']:
        icon = "✓" if fb['type'] == 'positive' else "!"
        report += f"""
[{icon}] {fb['category']}
    {fb['message']}
    Tip: {fb['tip']}
"""
    
    report += """
================================================================================
                Generated by AI Interview Coach - InterviewAI
================================================================================
"""
    
    # Return based on format
    if format == "pdf":
        try:
            pdf_content = generate_pdf_report(result, session_id)
            return Response(
                content=pdf_content,
                media_type="application/pdf",
                headers={
                    "Content-Disposition": f"attachment; filename=interview_report_{session_id[:8]}.pdf"
                }
            )
        except ImportError:
            # Fall back to text if reportlab not installed
            pass
    
    return Response(
        content=report,
        media_type="text/plain",
        headers={
            "Content-Disposition": f"attachment; filename=interview_report_{session_id[:8]}.txt"
        }
    )


def generate_pdf_report(result, session_id):
    """Generate a PDF report using reportlab."""
    from io import BytesIO
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.units import inch
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = getSampleStyleSheet()
    story = []
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#6366f1'),
        spaceAfter=20
    )
    story.append(Paragraph("AI Interview Coach", title_style))
    story.append(Paragraph("Performance Report", styles['Heading2']))
    story.append(Spacer(1, 20))
    
    # Summary Table
    summary_data = [
        ["Metric", "Value"],
        ["Session ID", session_id[:8]],
        ["Total Questions", str(result['total_questions'])],
        ["Overall Score", f"{result['overall_score']}%"],
        ["Avg. WPM", str(result['summary']['speech']['average_wpm'])],
        ["Confidence", result['summary']['speech']['dominant_confidence']],
        ["Eye Contact", f"{result['summary']['video']['average_eye_contact']}%"],
        ["Posture", result['summary']['video']['posture_rating']]
    ]
    
    table = Table(summary_data, colWidths=[2.5*inch, 3*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#6366f1')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f3f4f6')),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e5e7eb')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9fafb')])
    ]))
    story.append(table)
    story.append(Spacer(1, 30))
    
    # Feedback Section
    story.append(Paragraph("Actionable Feedback", styles['Heading2']))
    story.append(Spacer(1, 10))
    
    for fb in result['feedback']:
        icon = "✓" if fb['type'] == 'positive' else "!"
        story.append(Paragraph(f"<b>[{icon}] {fb['category']}</b>", styles['Normal']))
        story.append(Paragraph(fb['message'], styles['Normal']))
        story.append(Paragraph(f"<i>Tip: {fb['tip']}</i>", styles['Normal']))
        story.append(Spacer(1, 10))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# ================= LEGACY SINGLE INTERVIEW ENDPOINT =================

@app.post("/start-interview")
def start_interview(request: InterviewRequest = None):
    """
    Start a single interview session (legacy endpoint).
    For multi-question flow, use /session/start, /session/answer, /session/end
    """
    try:
        question = None
        duration = 30
        
        if request:
            question = request.question
            duration = request.duration or 30
            
            if not question and request.category:
                question = get_random_question(request.category)
        
        result = run_interview(question=question, duration=duration)
        return result
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
