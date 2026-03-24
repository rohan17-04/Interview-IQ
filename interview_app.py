"""
AI Interview Coach - Holistic Interview Intelligence Platform

This is the main entry point for running the interview system.
You can run this directly for CLI-based interviews or use the FastAPI server
for the web interface.

Usage:
    CLI Mode:  python interview_app.py
    Server:    uvicorn backend.app:app --reload
"""

import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.interview_service import run_interview


def print_results(result):
    """Pretty print interview results."""
    print("\n" + "=" * 60)
    print("    AI INTERVIEW FEEDBACK REPORT")
    print("=" * 60)
    
    # Question
    print(f"\n📝 Question: {result.get('question', 'N/A')}")
    
    # Audio Analysis
    audio = result.get('audio', {})
    print("\n🎤 SPEECH ANALYSIS (Verbal Communication)")
    print("-" * 40)
    print(f"  Transcript: {audio.get('transcript', 'No speech detected')[:100]}...")
    print(f"  Speech Rate: {audio.get('wpm', 0)} WPM")
    print(f"  Clarity: {audio.get('clarity', 'N/A')}")
    print(f"  Fluency: {audio.get('fluency', 'N/A')}")
    print(f"  Tone: {audio.get('tone', 'N/A')}")
    print(f"  Confidence: {audio.get('confidence', 'N/A')}")
    print(f"  Filler Words: {audio.get('fillers', 0)} ({audio.get('filler_level', 'N/A')})")
    
    # Video Analysis
    video = result.get('video', {})
    print("\n🎥 VIDEO ANALYSIS (Non-Verbal Communication)")
    print("-" * 40)
    print(f"  Eye Contact: {video.get('eye_contact_percentage', 0)}% ({video.get('eye_contact_rating', 'N/A')})")
    print(f"  Expression: {video.get('most_common_expression', 'N/A')}")
    print(f"  Posture: {video.get('posture_rating', 'N/A')} (Score: {video.get('posture_score', 'N/A')})")
    print(f"  Duration: {video.get('duration_seconds', 0)} seconds")
    
    # Feedback
    feedback = result.get('feedback', [])
    if feedback:
        print("\n💡 ACTIONABLE FEEDBACK")
        print("-" * 40)
        for item in feedback:
            icon = "✅" if item.get('issue') is None else "⚠️"
            print(f"\n  {icon} {item.get('category', 'General')}")
            if item.get('issue'):
                print(f"     Issue: {item['issue']}")
            print(f"     Tip: {item.get('suggestion', '')}")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    print("\n🎤 AI Interview Coach - Holistic Interview Intelligence")
    print("="*50)
    print("This platform evaluates both verbal and non-verbal communication.")
    print("\nPrepare yourself, then press Enter to begin...")
    input()
    
    try:
        result = run_interview()
        print_results(result)
    except KeyboardInterrupt:
        print("\n\n⚠️ Interview cancelled.")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise
