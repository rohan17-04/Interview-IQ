from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.interview_service import run_interview, get_random_question, INTERVIEW_QUESTIONS

app = FastAPI(
    title="AI Interview Coach",
    description="Holistic Interview Intelligence Platform - Analyze verbal and non-verbal communication",
    version="1.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request Models
class InterviewRequest(BaseModel):
    question: Optional[str] = None
    duration: Optional[int] = 10


# ================= ENDPOINTS =================

@app.get("/")
def root():
    return {
        "message": "AI Interview Coach API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "start_interview": "/start-interview",
            "get_question": "/get-question",
            "questions_list": "/questions"
        }
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "AI Interview Coach"}


@app.get("/get-question")
def get_question():
    """Get a random interview question."""
    return {"question": get_random_question()}


@app.get("/questions")
def list_questions():
    """Get all available interview questions."""
    return {"questions": INTERVIEW_QUESTIONS, "total": len(INTERVIEW_QUESTIONS)}


@app.post("/start-interview")
def start_interview(request: InterviewRequest = None):
    """
    Start an interview session with audio and video analysis.
    
    The interview will:
    1. Display a random question (or use provided question)
    2. Record audio and video for the specified duration
    3. Analyze speech: clarity, confidence, tone, filler words
    4. Analyze video: eye contact, facial expressions, posture
    5. Return comprehensive feedback
    """
    try:
        question = request.question if request else None
        result = run_interview(question=question)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
