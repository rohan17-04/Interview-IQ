# AI Interview Coach - Startup Script
# Run this script to start the backend server

Write-Host "🎤 AI Interview Coach - Holistic Interview Intelligence" -ForegroundColor Cyan
Write-Host "=" * 50

# Check if virtual environment exists
if (Test-Path "ml_env\Scripts\Activate.ps1") {
    Write-Host "✅ Activating virtual environment..." -ForegroundColor Green
    & .\ml_env\Scripts\Activate.ps1
} else {
    Write-Host "⚠️ Virtual environment not found. Please run:" -ForegroundColor Yellow
    Write-Host "   python -m venv ml_env" -ForegroundColor White
    Write-Host "   .\ml_env\Scripts\Activate.ps1" -ForegroundColor White
    Write-Host "   pip install -r requirements.txt" -ForegroundColor White
    exit 1
}

# Start the server
Write-Host ""
Write-Host "🚀 Starting FastAPI server..." -ForegroundColor Cyan
Write-Host "   API:      http://localhost:8000" -ForegroundColor White
Write-Host "   Docs:     http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "📱 To use the web interface:" -ForegroundColor Cyan
Write-Host "   Open frontend/index.html in your browser" -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Gray
Write-Host ""

uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
