/**
 * InterviewAI - Smart Interview Coach
 * Main Frontend JavaScript
 * 
 * Handles:
 * - Interview session management
 * - WebRTC video/audio streaming
 * - API communication with backend
 * - UI state management
 * - Results display and report download
 */

// ================= CONFIGURATION =================
const API_BASE_URL = 'http://localhost:8000';
const PREP_TIME = 10; // seconds for preparation

// ================= STATE MANAGEMENT =================
let state = {
    sessionId: null,
    currentQuestion: null,
    questionNumber: 0,
    answerDuration: 30,
    allResults: [],
    mediaStream: null,
    mediaRecorder: null,
    audioRecorder: null,
    videoChunks: [],
    audioChunks: [],
    isRecording: false,
    prepTimer: null,
    recordTimer: null
};

// ================= DOM ELEMENTS =================
const elements = {
    // Sections
    heroSection: document.getElementById('heroSection'),
    questionSection: document.getElementById('questionSection'),
    recordSection: document.getElementById('recordSection'),
    answerCompleteSection: document.getElementById('answerCompleteSection'),
    analyzingSection: document.getElementById('analyzingSection'),
    resultsSection: document.getElementById('resultsSection'),
    
    // Buttons
    startBtn: document.getElementById('startBtn'),
    skipPrepBtn: document.getElementById('skipPrepBtn'),
    endEarlyBtn: document.getElementById('endEarlyBtn'),
    nextQuestionBtn: document.getElementById('nextQuestionBtn'),
    endInterviewBtn: document.getElementById('endInterviewBtn'),
    downloadBtn: document.getElementById('downloadBtn'),
    newSessionBtn: document.getElementById('newSessionBtn'),
    
    // Display elements
    questionText: document.getElementById('questionText'),
    questionNumber: document.getElementById('questionNumber'),
    prepTimer: document.getElementById('prepTimer'),
    recordTimer: document.getElementById('recordTimer'),
    recordQuestionNum: document.getElementById('recordQuestionNum'),
    recordingQuestion: document.getElementById('recordingQuestion'),
    completedQuestionNum: document.getElementById('completedQuestionNum'),
    totalAnswered: document.getElementById('totalAnswered'),
    videoPreview: document.getElementById('videoPreview'),
    quickStats: document.getElementById('quickStats'),
    
    // Results elements
    totalQuestions: document.getElementById('totalQuestions'),
    totalDuration: document.getElementById('totalDuration'),
    overallScore: document.getElementById('overallScore'),
    scoreValue: document.getElementById('scoreValue'),
    scoreCircle: document.getElementById('scoreCircle'),
    scoreMessage: document.getElementById('scoreMessage'),
    mainScoreRing: document.getElementById('mainScoreRing'),
    
    // Metrics
    avgWpm: document.getElementById('avgWpm'),
    dominantConfidence: document.getElementById('dominantConfidence'),
    totalFillers: document.getElementById('totalFillers'),
    avgEyeContact: document.getElementById('avgEyeContact'),
    eyeRating: document.getElementById('eyeRating'),
    commonExpression: document.getElementById('commonExpression'),
    avgPosture: document.getElementById('avgPosture'),
    postureRating: document.getElementById('postureRating'),
    
    // Containers
    questionsContainer: document.getElementById('questionsContainer'),
    feedbackContainer: document.getElementById('feedbackContainer'),
    durationOptions: document.getElementById('durationOptions'),
    analyzingTitle: document.getElementById('analyzingTitle'),
    analyzingSubtitle: document.getElementById('analyzingSubtitle')
};

// ================= INITIALIZATION =================
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    checkApiHealth();
    loadInterviewHistory();
});

function initializeEventListeners() {
    // Duration selection
    elements.durationOptions?.querySelectorAll('.duration-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            elements.durationOptions.querySelectorAll('.duration-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.answerDuration = parseInt(btn.dataset.duration);
        });
    });
    
    // Main buttons
    elements.startBtn?.addEventListener('click', startInterview);
    elements.skipPrepBtn?.addEventListener('click', skipPreparation);
    elements.endEarlyBtn?.addEventListener('click', endAnswerEarly);
    elements.nextQuestionBtn?.addEventListener('click', nextQuestion);
    elements.endInterviewBtn?.addEventListener('click', endInterview);
    elements.downloadBtn?.addEventListener('click', downloadReport);
    elements.newSessionBtn?.addEventListener('click', startNewSession);
}

// ================= API FUNCTIONS =================
async function checkApiHealth() {
    try {
        const response = await fetch(`${API_BASE_URL}/health`);
        if (!response.ok) throw new Error('API not responding');
        console.log('✅ API connection successful');
    } catch (error) {
        console.error('❌ API connection failed:', error);
        showNotification('Cannot connect to server. Please ensure the backend is running.', 'error');
    }
}

async function createSession() {
    try {
        const response = await fetch(`${API_BASE_URL}/session/start`, {
            method: 'POST'
        });
        const data = await response.json();
        state.sessionId = data.session_id;
        console.log('Session created:', state.sessionId);
        return data;
    } catch (error) {
        console.error('Failed to create session:', error);
        throw error;
    }
}

async function fetchQuestion() {
    try {
        const response = await fetch(`${API_BASE_URL}/get-question`);
        const data = await response.json();
        return data.question;
    } catch (error) {
        console.error('Failed to fetch question:', error);
        throw error;
    }
}

async function submitAnswer(question) {
    try {
        const response = await fetch(`${API_BASE_URL}/session/answer`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: state.sessionId,
                question: question,
                duration: state.answerDuration
            })
        });
        return await response.json();
    } catch (error) {
        console.error('Failed to submit answer:', error);
        throw error;
    }
}

async function uploadAndAnalyze(question, videoBlob, audioBlob) {
    try {
        const formData = new FormData();
        formData.append('session_id', state.sessionId);
        formData.append('question', question);
        formData.append('duration', state.answerDuration);
        formData.append('video', videoBlob, 'recording.webm');
        formData.append('audio', audioBlob, 'recording_audio.webm');
        
        const response = await fetch(`${API_BASE_URL}/analyze-recording`, {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Analysis failed');
        }
        
        return await response.json();
    } catch (error) {
        console.error('Failed to upload and analyze:', error);
        throw error;
    }
}

async function endSession() {
    try {
        const response = await fetch(`${API_BASE_URL}/session/end/${state.sessionId}`, {
            method: 'POST'
        });
        return await response.json();
    } catch (error) {
        console.error('Failed to end session:', error);
        throw error;
    }
}

// ================= MEDIA FUNCTIONS =================
async function startMediaStream() {
    try {
        state.mediaStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: 640, height: 480, frameRate: 15 },
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                sampleRate: 16000
            }
        });
        
        if (elements.videoPreview) {
            elements.videoPreview.srcObject = state.mediaStream;
        }
        
        return true;
    } catch (error) {
        console.error('Media access denied:', error);
        showNotification('Please allow camera and microphone access to continue.', 'error');
        return false;
    }
}

function startRecordingMedia() {
    state.videoChunks = [];
    state.audioChunks = [];
    
    // Record video stream (video + audio)
    const videoMimeType = MediaRecorder.isTypeSupported('video/webm;codecs=vp9') 
        ? 'video/webm;codecs=vp9' 
        : 'video/webm';
    
    state.mediaRecorder = new MediaRecorder(state.mediaStream, {
        mimeType: videoMimeType,
        videoBitsPerSecond: 1000000
    });
    
    state.mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
            state.videoChunks.push(event.data);
        }
    };
    
    // Record audio separately for better quality analysis
    const audioStream = new MediaStream(state.mediaStream.getAudioTracks());
    const audioMimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : 'audio/webm';
    
    state.audioRecorder = new MediaRecorder(audioStream, {
        mimeType: audioMimeType,
        audioBitsPerSecond: 128000
    });
    
    state.audioRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
            state.audioChunks.push(event.data);
        }
    };
    
    // Start both recorders
    state.mediaRecorder.start(1000); // Collect data every second
    state.audioRecorder.start(1000);
    
    console.log('Recording started - video:', videoMimeType, 'audio:', audioMimeType);
}

function stopRecordingMedia() {
    return new Promise((resolve) => {
        let stoppedCount = 0;
        const checkDone = () => {
            stoppedCount++;
            if (stoppedCount === 2) {
                resolve({
                    videoBlob: new Blob(state.videoChunks, { type: 'video/webm' }),
                    audioBlob: new Blob(state.audioChunks, { type: 'audio/webm' })
                });
            }
        };
        
        if (state.mediaRecorder && state.mediaRecorder.state !== 'inactive') {
            state.mediaRecorder.onstop = checkDone;
            state.mediaRecorder.stop();
        } else {
            checkDone();
        }
        
        if (state.audioRecorder && state.audioRecorder.state !== 'inactive') {
            state.audioRecorder.onstop = checkDone;
            state.audioRecorder.stop();
        } else {
            checkDone();
        }
    });
}

function stopMediaStream() {
    if (state.mediaStream) {
        state.mediaStream.getTracks().forEach(track => track.stop());
        state.mediaStream = null;
    }
    if (elements.videoPreview) {
        elements.videoPreview.srcObject = null;
    }
    state.mediaRecorder = null;
    state.audioRecorder = null;
}

// ================= INTERVIEW FLOW =================
async function startInterview() {
    try {
        showNotification('Starting interview session...', 'info');
        
        // Create session
        await createSession();
        
        // Get first question
        state.currentQuestion = await fetchQuestion();
        state.questionNumber = 1;
        
        // Show question section
        showSection('question');
        displayQuestion();
        startPrepTimer();
        
    } catch (error) {
        showNotification('Failed to start interview. Please try again.', 'error');
    }
}

function displayQuestion() {
    elements.questionText.textContent = state.currentQuestion;
    elements.questionNumber.textContent = `#${state.questionNumber}`;
}

function startPrepTimer() {
    let timeLeft = PREP_TIME;
    elements.prepTimer.textContent = timeLeft;
    
    state.prepTimer = setInterval(() => {
        timeLeft--;
        elements.prepTimer.textContent = timeLeft;
        
        if (timeLeft <= 0) {
            clearInterval(state.prepTimer);
            startRecording();
        }
    }, 1000);
}

function skipPreparation() {
    if (state.prepTimer) {
        clearInterval(state.prepTimer);
    }
    startRecording();
}

async function startRecording() {
    // Start media stream first
    const mediaReady = await startMediaStream();
    if (!mediaReady) return;
    
    // Update UI
    showSection('record');
    elements.recordQuestionNum.textContent = `#${state.questionNumber}`;
    elements.recordingQuestion.textContent = state.currentQuestion;
    
    state.isRecording = true;
    
    // Start actual media recording
    startRecordingMedia();
    
    // Start recording timer
    let timeLeft = state.answerDuration;
    elements.recordTimer.textContent = timeLeft;
    
    state.recordTimer = setInterval(() => {
        timeLeft--;
        elements.recordTimer.textContent = timeLeft;
        
        if (timeLeft <= 0) {
            clearInterval(state.recordTimer);
            finishRecording();
        }
    }, 1000);
}

function endAnswerEarly() {
    if (state.recordTimer) {
        clearInterval(state.recordTimer);
    }
    finishRecording();
}

async function finishRecording() {
    state.isRecording = false;
    
    // Show analyzing section immediately
    showSection('analyzing');
    elements.analyzingTitle.textContent = 'Analyzing Your Answer...';
    elements.analyzingSubtitle.textContent = 'Processing speech and body language';
    
    try {
        // Stop recording and get blobs
        const { videoBlob, audioBlob } = await stopRecordingMedia();
        
        console.log('Recording stopped - Video size:', videoBlob.size, 'Audio size:', audioBlob.size);
        
        // Stop media stream
        stopMediaStream();
        
        // Upload and analyze
        const result = await uploadAndAnalyze(state.currentQuestion, videoBlob, audioBlob);
        
        // Store result
        state.allResults.push({
            question: state.currentQuestion,
            questionNumber: state.questionNumber,
            ...result
        });
        
        // Show answer complete section
        showAnswerComplete(result);
        
    } catch (error) {
        console.error('Analysis failed:', error);
        showNotification('Analysis failed. Please try again.', 'error');
        stopMediaStream();
        showSection('hero');
    }
}

function showAnswerComplete(result) {
    showSection('answerComplete');
    
    elements.completedQuestionNum.textContent = `#${state.questionNumber}`;
    elements.totalAnswered.textContent = state.questionNumber;
    
    // Display quick stats
    const audio = result.audio || {};
    const video = result.video || {};
    
    elements.quickStats.innerHTML = `
        <div class="stat-item">
            <span class="stat-icon"><i class="fas fa-tachometer-alt"></i></span>
            <span class="stat-label">Speed</span>
            <span class="stat-value">${audio.wpm || 0} WPM</span>
        </div>
        <div class="stat-item">
            <span class="stat-icon"><i class="fas fa-chart-line"></i></span>
            <span class="stat-label">Confidence</span>
            <span class="stat-value">${audio.confidence || 'N/A'}</span>
        </div>
        <div class="stat-item">
            <span class="stat-icon"><i class="fas fa-eye"></i></span>
            <span class="stat-label">Eye Contact</span>
            <span class="stat-value">${video.eye_contact_percentage || 0}%</span>
        </div>
    `;
}

async function nextQuestion() {
    try {
        // Get next question
        state.currentQuestion = await fetchQuestion();
        state.questionNumber++;
        
        // Show question section
        showSection('question');
        displayQuestion();
        startPrepTimer();
        
    } catch (error) {
        showNotification('Failed to get next question.', 'error');
    }
}

async function endInterview() {
    showSection('analyzing');
    elements.analyzingTitle.textContent = 'Generating Your Report...';
    elements.analyzingSubtitle.textContent = 'Calculating aggregate scores and feedback';
    
    try {
        const finalResults = await endSession();
        displayFinalResults(finalResults);
    } catch (error) {
        showNotification('Failed to generate report.', 'error');
        showSection('hero');
    }
}

// ================= RESULTS DISPLAY =================
function displayFinalResults(results) {
    showSection('results');
    
    // Session summary
    elements.totalQuestions.textContent = results.total_questions || 0;
    elements.totalDuration.textContent = Math.round((results.total_duration || 0) / 60);
    elements.overallScore.textContent = `${results.overall_score || 0}%`;
    
    // Animate score ring
    const score = results.overall_score || 0;
    animateScoreRing(score);
    
    // Set score message
    if (score >= 80) {
        elements.scoreMessage.textContent = 'Excellent Performance!';
        elements.mainScoreRing.className = 'score-ring good';
    } else if (score >= 60) {
        elements.scoreMessage.textContent = 'Good Job! Keep Practicing';
        elements.mainScoreRing.className = 'score-ring medium';
    } else {
        elements.scoreMessage.textContent = 'Needs Improvement';
        elements.mainScoreRing.className = 'score-ring poor';
    }
    
    // Speech metrics
    const speech = results.summary?.speech || {};
    elements.avgWpm.textContent = `${speech.average_wpm || 0} WPM`;
    elements.dominantConfidence.textContent = speech.dominant_confidence || 'N/A';
    elements.totalFillers.textContent = speech.total_fillers || 0;
    
    // Video metrics
    const video = results.summary?.video || {};
    elements.avgEyeContact.textContent = `${video.average_eye_contact || 0}%`;
    elements.eyeRating.textContent = video.eye_contact_rating || 'N/A';
    elements.eyeRating.className = `metric-rating ${getRatingClass(video.eye_contact_rating)}`;
    elements.commonExpression.textContent = video.most_common_expression || 'N/A';
    elements.avgPosture.textContent = `${video.average_posture_score || 0}%`;
    elements.postureRating.textContent = video.posture_rating || 'N/A';
    elements.postureRating.className = `metric-rating ${getRatingClass(video.posture_rating)}`;
    
    // Question-by-question breakdown
    displayQuestionsBreakdown(results.individual_results || []);
    
    // Feedback
    displayFeedback(results.feedback || []);
    
    // Save to local storage for history
    saveToHistory(results);
}

function animateScoreRing(score) {
    const circumference = 2 * Math.PI * 45;
    const offset = circumference - (score / 100) * circumference;
    
    elements.scoreValue.textContent = '0';
    elements.scoreCircle.style.strokeDashoffset = circumference;
    
    // Animate after a brief delay
    setTimeout(() => {
        elements.scoreCircle.style.strokeDashoffset = offset;
        
        // Animate number
        let current = 0;
        const increment = score / 50;
        const timer = setInterval(() => {
            current += increment;
            if (current >= score) {
                current = score;
                clearInterval(timer);
            }
            elements.scoreValue.textContent = Math.round(current);
        }, 30);
    }, 300);
}

function displayQuestionsBreakdown(questions) {
    elements.questionsContainer.innerHTML = questions.map((q, i) => `
        <div class="question-result-card">
            <div class="question-result-header">
                <span class="question-num">Q${q.question_number || i + 1}</span>
                <span class="question-text-small">${q.question || ''}</span>
            </div>
            <div class="question-metrics">
                <div class="mini-metric">
                    <span class="mini-label">WPM</span>
                    <span class="mini-value">${q.audio?.wpm || 0}</span>
                </div>
                <div class="mini-metric">
                    <span class="mini-label">Confidence</span>
                    <span class="mini-value ${getConfidenceClass(q.audio?.confidence)}">${q.audio?.confidence || 'N/A'}</span>
                </div>
                <div class="mini-metric">
                    <span class="mini-label">Eye Contact</span>
                    <span class="mini-value">${q.video?.eye_contact_percentage || 0}%</span>
                </div>
                <div class="mini-metric">
                    <span class="mini-label">Posture</span>
                    <span class="mini-value">${q.video?.posture_rating || 'N/A'}</span>
                </div>
            </div>
        </div>
    `).join('');
}

function displayFeedback(feedback) {
    elements.feedbackContainer.innerHTML = feedback.map(fb => `
        <div class="feedback-item ${fb.type === 'positive' ? 'positive' : ''}">
            <span class="feedback-icon">${fb.type === 'positive' ? '✅' : '💡'}</span>
            <div class="feedback-content">
                <div class="feedback-category">${fb.category || 'General'}</div>
                <div class="feedback-message">${fb.message || ''}</div>
                <div class="feedback-tip"><strong>Tip:</strong> ${fb.tip || ''}</div>
            </div>
        </div>
    `).join('');
}

// ================= REPORT DOWNLOAD =================
async function downloadReport(format = 'pdf') {
    try {
        showNotification('Generating report...', 'info');
        
        // Fetch report from backend (try PDF first)
        const response = await fetch(`${API_BASE_URL}/session/download/${state.sessionId}?format=${format}`);
        
        if (!response.ok) throw new Error('Failed to download report');
        
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `interview_report_${state.sessionId.substring(0, 8)}.${format}`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        
        showNotification('Report downloaded successfully!', 'success');
        
    } catch (error) {
        console.error('Download failed:', error);
        // Fallback: Generate client-side report
        if (format === 'pdf') {
            // Try text format if PDF fails
            downloadReport('txt');
        } else {
            downloadClientSideReport();
        }
    }
}

function downloadClientSideReport() {
    const lastResult = state.allResults[state.allResults.length - 1];
    if (!lastResult) {
        showNotification('No results to download', 'error');
        return;
    }
    
    let report = `
================================================================================
                    AI INTERVIEW COACH - PERFORMANCE REPORT
================================================================================

Session ID: ${state.sessionId}
Date: ${new Date().toLocaleDateString()}
Total Questions: ${state.questionNumber}

================================================================================
                              QUESTION-BY-QUESTION RESULTS
================================================================================
`;

    state.allResults.forEach((r, i) => {
        report += `
Question ${i + 1}: ${r.question}
Speech: ${r.audio?.wpm || 0} WPM | Confidence: ${r.audio?.confidence || 'N/A'}
Eye Contact: ${r.video?.eye_contact_percentage || 0}% | Posture: ${r.video?.posture_rating || 'N/A'}
--------------------------------------------------------------------------------
`;
    });

    report += `
================================================================================
                Generated by AI Interview Coach - InterviewAI
================================================================================
`;

    const blob = new Blob([report], { type: 'text/plain' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `interview_report_${Date.now()}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
}

// ================= UTILITY FUNCTIONS =================
function showSection(sectionName) {
    // Hide all sections
    const sections = ['hero', 'question', 'record', 'answerComplete', 'analyzing', 'results'];
    sections.forEach(s => {
        const el = document.getElementById(`${s}Section`);
        if (el) el.classList.add('hidden');
    });
    
    // Show requested section
    const targetSection = document.getElementById(`${sectionName}Section`);
    if (targetSection) {
        targetSection.classList.remove('hidden');
    }
}

function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    notification.innerHTML = `
        <span class="notification-icon">
            ${type === 'success' ? '✅' : type === 'error' ? '❌' : 'ℹ️'}
        </span>
        <span class="notification-message">${message}</span>
    `;
    
    // Add to DOM
    document.body.appendChild(notification);
    
    // Animate in
    setTimeout(() => notification.classList.add('show'), 10);
    
    // Remove after delay
    setTimeout(() => {
        notification.classList.remove('show');
        setTimeout(() => notification.remove(), 300);
    }, 4000);
}

function getRatingClass(rating) {
    if (!rating) return '';
    const r = rating.toLowerCase();
    if (r.includes('excellent') || r.includes('good')) return 'good';
    if (r.includes('improvement') || r.includes('poor')) return 'poor';
    return 'medium';
}

function getConfidenceClass(confidence) {
    if (!confidence) return '';
    const c = confidence.toLowerCase();
    if (c === 'high') return 'confidence-high';
    if (c === 'low') return 'confidence-low';
    return 'confidence-medium';
}

function saveToHistory(results) {
    try {
        const history = JSON.parse(localStorage.getItem('interviewHistory') || '[]');
        history.unshift({
            id: state.sessionId,
            date: new Date().toISOString(),
            score: results.overall_score,
            questions: results.total_questions
        });
        // Keep only last 20 sessions
        localStorage.setItem('interviewHistory', JSON.stringify(history.slice(0, 20)));
    } catch (e) {
        console.error('Failed to save history:', e);
    }
}

function loadInterviewHistory() {
    try {
        const history = JSON.parse(localStorage.getItem('interviewHistory') || '[]');
        const historySection = document.getElementById('historySection');
        const historyContainer = document.getElementById('historyContainer');
        
        if (!historySection || !historyContainer) return;
        
        if (history.length === 0) {
            historySection.classList.add('hidden');
            return;
        }
        
        historySection.classList.remove('hidden');
        historyContainer.innerHTML = history.slice(0, 5).map(item => {
            const date = new Date(item.date);
            const dateStr = date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
            return `
                <div class="history-item">
                    <div class="history-score">${item.score}%</div>
                    <div class="history-questions">${item.questions} Q</div>
                    <div class="history-date">${dateStr}</div>
                </div>
            `;
        }).join('');
        
    } catch (e) {
        console.error('Failed to load history:', e);
    }
}

function startNewSession() {
    // Reset state
    state = {
        sessionId: null,
        currentQuestion: null,
        questionNumber: 0,
        answerDuration: state.answerDuration, // Keep duration preference
        allResults: [],
        mediaStream: null,
        isRecording: false,
        prepTimer: null,
        recordTimer: null
    };
    
    // Show hero section
    showSection('hero');
}

// ================= KEYBOARD SHORTCUTS =================
document.addEventListener('keydown', (e) => {
    // Space to skip prep / end answer
    if (e.code === 'Space' && !e.target.matches('input, textarea')) {
        e.preventDefault();
        if (!elements.questionSection.classList.contains('hidden')) {
            skipPreparation();
        } else if (!elements.recordSection.classList.contains('hidden')) {
            endAnswerEarly();
        }
    }
    
    // Enter to proceed
    if (e.code === 'Enter' && !e.target.matches('input, textarea')) {
        if (!elements.answerCompleteSection.classList.contains('hidden')) {
            nextQuestion();
        }
    }
    
    // Escape to end interview
    if (e.code === 'Escape') {
        if (!elements.answerCompleteSection.classList.contains('hidden')) {
            endInterview();
        }
    }
});
