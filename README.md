# AI Interview Coach - Holistic Interview Intelligence Platform

🎤 An AI-powered Interview Preparation & Evaluation Platform that analyzes both verbal and non-verbal communication to provide actionable feedback to candidates.

**Built for the GDG "Holistic Interview Intelligence" Challenge (PS4)**

![Interview Flow](https://img.shields.io/badge/Flow-Question→Record→Analyze→Report-blue)
![Python](https://img.shields.io/badge/Python-3.10+-green)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-orange)

## ✨ Key Features

### 🎯 Interview Flow
- **Unlimited Questions** - Practice as many questions as you want
- **Configurable Duration** - 15s, 30s, or 60s per answer
- **Preparation Time** - 10 seconds to read and prepare
- **Skip/End Anytime** - Full control over your session
- **Aggregate Scoring** - Overall performance report at the end

### 🎤 Verbal Communication Analysis
- **Speech Clarity** - Words per minute (WPM) analysis (optimal: 120-160 WPM)
- **Confidence Level** - Based on tone, volume, and pitch variation
- **Tone Modulation** - Detects monotone vs expressive speech
- **Filler Word Detection** - Tracks "um", "uh", "like", "you know", etc.
- **Fluency** - Analyzes pause patterns and speech flow

### 🎥 Non-Verbal Communication Analysis
- **Eye Contact** - Tracks if you're looking at the camera (% score)
- **Facial Expressions** - Detects smiling, neutral, tensed, surprised
- **Posture** - Analyzes shoulder alignment and head position
- **Multiple Person Detection** - Alerts if others are in frame

### 📊 Reports & Feedback
- **Real-time Quick Stats** - After each question
- **Comprehensive Final Report** - Aggregate analysis of all questions
- **PDF/TXT Download** - Professional report download
- **Session History** - Track your improvement over time
- **Actionable Tips** - Specific suggestions for improvement

## 📋 Requirements

- Python 3.10+
- Webcam
- Microphone
- MySQL Server (for storing results)

## 🚀 Setup

### 1. Clone and Navigate
```bash
cd speech_analysis2
```

### 2. Create Virtual Environment
```bash
python -m venv ml_env
ml_env\Scripts\activate  # Windows
# or
source ml_env/bin/activate  # Linux/Mac
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Setup Database
```bash
# Login to MySQL and run:
mysql -u root -p < database/schema.sql
```

Update database credentials in `backend/db.py` if needed.

### 5. Download MediaPipe Models
The face landmark model should be in `video_model/`:
- `blaze_face_short_range.tflite`
- `face_landmarker.task`

## 💻 Usage

### Option 1: Web Interface (Recommended)

Start the FastAPI server:
```bash
cd speech_analysis2
uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
```

Open `frontend/index.html` in your browser, or serve it:
```bash
# Using Python's HTTP server
python -m http.server 3000 --directory frontend
```

Then visit: http://localhost:3000

### Option 2: Command Line Interface

Run directly:
```bash
python interview_app.py
```

## 📡 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API information |
| `/health` | GET | Health check |
| `/get-question` | GET | Get random interview question |
| `/questions` | GET | List all questions |
| `/start-interview` | POST | Start interview session |

### Start Interview Request
```json
POST /start-interview
{
    "question": "Tell me about yourself",  // optional
    "duration": 10  // optional, in seconds
}
```

### Response Format
```json
{
    "question": "Tell me about yourself",
    "audio": {
        "transcript": "I am a software developer...",
        "wpm": 145,
        "clarity": "Good",
        "fluency": "Excellent",
        "tone": "Good",
        "confidence": "High",
        "fillers": 2,
        "filler_level": "Acceptable"
    },
    "video": {
        "eye_contact_percentage": 78,
        "eye_contact_rating": "Excellent",
        "most_common_expression": "Neutral",
        "posture_rating": "Good",
        "posture_score": 85
    },
    "feedback": [
        {
            "category": "Overall",
            "issue": null,
            "suggestion": "Great job! Your answer showed confidence and good engagement."
        }
    ]
}
```

## 🏗️ Project Structure

```
GDG/
├── backend/
│   ├── app.py                  # FastAPI application with all endpoints
│   ├── interview_service.py    # Core interview logic & ML orchestration
│   ├── db.py                   # Database connection (MySQL)
│   └── analysis.py             # Analysis utilities
├── frontend/
│   ├── index.html              # Main web interface
│   ├── script.js               # Frontend logic & API communication
│   └── style.css               # Modern dark theme styling
├── speech_model/
│   └── live_speech_evaluator.py  # Whisper-based speech analysis
├── video_model/
│   ├── video_analyzer.py       # MediaPipe-based video analysis
│   ├── blaze_face_short_range.tflite
│   └── face_landmarker.task
├── database/
│   └── schema.sql              # MySQL database schema
├── uploads/                    # Temporary audio/video storage
├── interview_app.py            # CLI entry point
├── requirements.txt            # Python dependencies
├── Dockerfile                  # Container configuration
├── docker-compose.yml          # Full stack deployment
├── nginx.conf                  # Reverse proxy configuration
├── .env.example                # Environment variables template
└── README.md
```

## 🔧 Configuration

### Interview Duration
Edit `INTERVIEW_DURATION` in `backend/interview_service.py`:
```python
INTERVIEW_DURATION = 10  # seconds
```

### Database
Edit credentials in `backend/db.py`:
```python
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "your_password",
    "database": "interview_ai"
}
```

## 🐛 Troubleshooting

### Camera Not Working
- Ensure no other application is using the camera
- Check camera permissions in system settings

### Audio Not Recording
- Check microphone permissions
- Verify microphone is set as default input device

### Module Import Errors
- Ensure virtual environment is activated
- Run `pip install -r requirements.txt` again

### Database Connection Failed
- Verify MySQL is running
- Check credentials in `backend/db.py`
- Run the schema.sql script

## 🚀 Quick Start (Docker)

The fastest way to run the application:

```bash
# Clone the repository
git clone <repo-url>
cd GDG

# Start all services
docker-compose up -d

# Access the application
# Frontend: http://localhost:3000
# API: http://localhost:8000
```

## 📝 License

MIT License

## 👥 Contributors

Built for the GDG "Holistic Interview Intelligence" Challenge (PS4)
