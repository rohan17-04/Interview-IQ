import sounddevice as sd
import soundfile as sf
import librosa
import numpy as np
import whisper
import re
import time
import os
import warnings

# Suppress warnings
warnings.filterwarnings("ignore")

# ================= CONFIG =================
# Get the project root directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_FILE = os.path.join(PROJECT_ROOT, "live_input.wav")

RECORD_SECONDS = 30  # Default, can be overridden
RATE = 16000
WHISPER_MODEL_SIZE = "small"  # Options: tiny, base, small, medium (small is more accurate)

# Global variable for duration sync
_recording_duration = 30

# Cached whisper model
_whisper_model = None

def get_whisper_model():
    """Get or load the whisper model (cached)."""
    global _whisper_model
    if _whisper_model is None:
        print("🔄 Loading speech recognition model...")
        _whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)
        print("✅ Model loaded")
    return _whisper_model

def set_recording_duration(seconds):
    """Set the recording duration."""
    global _recording_duration, RECORD_SECONDS
    _recording_duration = seconds
    RECORD_SECONDS = seconds

# ================= FILLER WORD SET =================
# Comprehensive list of filler words and phrases
FILLER_WORDS = [
    # Hesitation sounds
    "um", "uh", "umm", "uhh", "ummm", "uhhh",
    "hmm", "hm", "hmmm", "mmm", "mm",
    "ah", "aah", "ahh", "aaah",
    "er", "eh", "err", "erm",
    "uh huh", "mm hmm", "mhm",
    
    # Common filler words
    "like",
    "actually",
    "basically",
    "literally",
    "honestly",
    "obviously",
    
    # Filler phrases
    "you know",
    "i mean",
    "kind of",
    "sort of",
    "you see",
    "i guess",
    "i think",
    "in a way",
    
    # Transitional fillers
    "so", "well", "anyway", "anyways",
    "right", "okay", "ok",
    "just"
]

# Patterns that indicate filler usage in context
FILLER_PATTERNS = [
    r"\bum+\b",
    r"\buh+\b", 
    r"\bahh*\b",
    r"\bhmm+\b",
    r"\berr*\b",
    r"\blike\b",
    r"\byou know\b",
    r"\bi mean\b",
    r"\bbasically\b",
    r"\bactually\b",
    r"\bliterally\b",
    r"\bhonestly\b",
    r"\bkind of\b",
    r"\bsort of\b",
]

# ================= AUDIO DEVICE CHECK =================
def check_audio_device():
    """Check if audio input device is available."""
    try:
        devices = sd.query_devices()
        input_devices = [d for d in devices if d['max_input_channels'] > 0]
        if not input_devices:
            return False, "No microphone found"
        
        # Get default input device
        default_input = sd.query_devices(kind='input')
        return True, default_input['name']
    except Exception as e:
        return False, str(e)

# ================= AUDIO RECORDING (sounddevice) =================
def record_audio(duration=None):
    """Record audio from microphone."""
    global _recording_duration
    
    if duration is not None:
        rec_duration = duration
    else:
        rec_duration = _recording_duration
    
    # Check device first
    device_ok, device_info = check_audio_device()
    if not device_ok:
        print(f"❌ Audio device error: {device_info}")
        return False
    
    print(f"\n🎙️ Recording started ({rec_duration} seconds)...")
    print(f"   Using: {device_info}")
    
    try:
        # Record with higher quality settings
        audio = sd.rec(
            int(rec_duration * RATE),
            samplerate=RATE,
            channels=1,
            dtype="float32",
            blocking=True  # Block until recording is complete
        )
        
        # Normalize audio
        if np.max(np.abs(audio)) > 0:
            audio = audio / np.max(np.abs(audio)) * 0.9
        
        # Save audio file
        sf.write(AUDIO_FILE, audio, RATE)
        
        # Verify file was created
        if os.path.exists(AUDIO_FILE):
            file_size = os.path.getsize(AUDIO_FILE)
            print(f"✅ Recording saved ({file_size / 1024:.1f} KB)")
            return True
        else:
            print("❌ Failed to save audio file")
            return False
            
    except Exception as e:
        print(f"❌ Recording error: {e}")
        return False

# ================= SPEECH TO TEXT =================
def transcribe_audio(model=None):
    """Transcribe audio file using Whisper with improved settings."""
    if not os.path.exists(AUDIO_FILE):
        print(f"❌ Audio file not found: {AUDIO_FILE}")
        return ""
    
    print("🧠 Transcribing speech...")
    
    if model is None:
        model = get_whisper_model()
    
    try:
        # Use improved transcription settings
        result = model.transcribe(
            AUDIO_FILE,
            language="en",
            fp16=False,
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt="This is an interview response. The speaker is answering a question clearly.",
            verbose=False
        )
        
        text = result["text"].strip()
        
        if text:
            print(f"✅ Transcription complete ({len(text.split())} words)")
        else:
            print("⚠️ No speech detected in audio")
            
        return text
        
    except Exception as e:
        print(f"❌ Transcription error: {e}")
        return ""

# ================= FEATURE EXTRACTION =================
def extract_audio_features():
    """Extract audio features for analysis."""
    if not os.path.exists(AUDIO_FILE):
        return 0, 0, 0, 0
    
    try:
        y, sr = librosa.load(AUDIO_FILE, sr=RATE)
        total_duration = librosa.get_duration(y=y, sr=sr)
        
        # RMS Energy for volume analysis
        energy = librosa.feature.rms(y=y)[0]
        volume_variation = np.std(energy) if len(energy) > 0 else 0
        mean_volume = np.mean(energy) if len(energy) > 0 else 0

        if len(energy) == 0:
            voiced_duration = total_duration
            pause_ratio = 0.0
        else:
            # Improved voice activity detection
            threshold = np.mean(energy) * 0.3  # Slightly higher threshold
            voiced_frames = energy > threshold

            frame_duration = total_duration / len(energy)
            voiced_duration = np.sum(voiced_frames) * frame_duration

            # Minimum voiced duration check
            if voiced_duration < 0.5:
                voiced_duration = total_duration * 0.8  # Assume 80% is speech

            pause_ratio = np.sum(~voiced_frames) / len(voiced_frames)

        # Pitch analysis for tone evaluation
        pitch, voiced_flag, voiced_probs = librosa.pyin(
            y,
            fmin=librosa.note_to_hz("C2"),
            fmax=librosa.note_to_hz("C7"),
            sr=sr
        )
        
        # Calculate pitch variation (ignoring NaN values)
        valid_pitch = pitch[~np.isnan(pitch)]
        if len(valid_pitch) > 0:
            pitch_variation = np.std(valid_pitch)
            mean_pitch = np.mean(valid_pitch)
        else:
            pitch_variation = 0
            mean_pitch = 0

        return voiced_duration, pause_ratio, pitch_variation, volume_variation
        
    except Exception as e:
        print(f"⚠️ Feature extraction error: {e}")
        return 0, 0, 0, 0

# ================= FILLER WORD DETECTION =================
def detect_filler_words(text, voiced_duration):
    """
    Detect filler words in transcribed text.
    Uses both exact matching and pattern matching for comprehensive detection.
    """
    if not text:
        return 0, 0.0, "N/A", {}
    
    # Clean text - keep apostrophes for contractions
    text_lower = text.lower()
    text_clean = re.sub(r"[^\w\s']", " ", text_lower)
    text_clean = re.sub(r"\s+", " ", text_clean).strip()
    
    print(f"   Analyzing text for fillers: '{text_clean[:100]}...'" if len(text_clean) > 100 else f"   Analyzing text for fillers: '{text_clean}'")

    filler_counts = {}
    total_fillers = 0
    
    # Method 1: Pattern-based detection for hesitation sounds
    hesitation_patterns = [
        (r"\bu+[hm]+\b", "um/uh"),      # um, uh, umm, uhh, etc.
        (r"\bh+m+\b", "hmm"),            # hmm, hm, hmmm
        (r"\ba+h+\b", "ah"),             # ah, ahh, aah
        (r"\be+r+\b", "er"),             # er, err, errr
        (r"\be+h+\b", "eh"),             # eh, ehh
        (r"\bm+h*m+\b", "mmm"),          # mm, mmm, mhm
    ]
    
    for pattern, name in hesitation_patterns:
        matches = re.findall(pattern, text_clean)
        if matches:
            filler_counts[name] = filler_counts.get(name, 0) + len(matches)
            total_fillers += len(matches)
    
    # Method 2: Exact word matching for common fillers
    common_fillers = [
        "like", "actually", "basically", "literally", "honestly",
        "obviously", "anyway", "anyways", "whatever"
    ]
    
    words = text_clean.split()
    for filler in common_fillers:
        count = words.count(filler)
        if count > 0:
            filler_counts[filler] = count
            total_fillers += count
    
    # Method 3: Phrase matching
    filler_phrases = [
        "you know", "i mean", "kind of", "sort of",
        "you see", "i guess", "in a way", "at the end of the day"
    ]
    
    for phrase in filler_phrases:
        count = text_clean.count(phrase)
        if count > 0:
            filler_counts[phrase] = count
            total_fillers += count
    
    # Calculate filler rate per minute
    duration_minutes = voiced_duration / 60 if voiced_duration > 0 else 0.5
    filler_rate = total_fillers / duration_minutes
    
    # Determine filler level
    if total_fillers == 0:
        filler_level = "Excellent"
    elif filler_rate <= 3:
        filler_level = "Good"
    elif filler_rate <= 6:
        filler_level = "Acceptable"
    elif filler_rate <= 10:
        filler_level = "High"
    else:
        filler_level = "Excessive"
    
    print(f"   Filler detection result: {total_fillers} fillers, {filler_rate:.1f}/min = {filler_level}")
    print(f"   Breakdown: {filler_counts}")

    return total_fillers, filler_rate, filler_level, filler_counts

# ================= EVALUATION LOGIC =================
def evaluate_speech(text, voiced_duration, pause_ratio, pitch_variation, volume_variation):
    words = text.split()
    wpm = (len(words) / voiced_duration) * 60 if voiced_duration > 0 else 0

    if wpm < 90:
        clarity = "Too Slow"
    elif wpm < 120:
        clarity = "Slow"
    elif wpm < 145:
        clarity = "Good"
    elif wpm <= 165:
        clarity = "Excellent"
    elif wpm <= 185:
        clarity = "Fast"
    else:
        clarity = "Too Fast"

    if pause_ratio < 0.15:
        fluency = "Excellent"
    elif pause_ratio < 0.25:
        fluency = "Good"
    elif pause_ratio < 0.35:
        fluency = "Ok"
    elif pause_ratio < 0.50:
        fluency = "Poor"
    else:
        fluency = "Very Poor"

    if pitch_variation < 15:
        tone = "Very Monotone"
    elif pitch_variation < 25:
        tone = "Monotone"
    elif pitch_variation < 40:
        tone = "Good"
    else:
        tone = "Very Expressive"

    if tone in ["Very Monotone", "Monotone"] or volume_variation < 0.01:
        confidence = "Low"
    elif fluency in ["Poor", "Very Poor"] or volume_variation < 0.025:
        confidence = "Medium"
    else:
        confidence = "High"

    return wpm, clarity, fluency, tone, confidence

# ================= FEEDBACK =================
def generate_feedback(clarity, fluency, tone, confidence,
                      filler_level, filler_rate):

    feedback = []

    if clarity in ["Too Slow", "Slow"]:
        feedback.append("Increase your speaking pace slightly.")
    elif clarity in ["Fast", "Too Fast"]:
        feedback.append("Slow down for better clarity.")
    elif clarity == "Excellent":
        feedback.append("Excellent speaking pace.")

    if fluency in ["Poor", "Very Poor"]:
        feedback.append("Frequent pauses detected. Work on smoother delivery.")
    elif fluency == "Excellent":
        feedback.append("Excellent fluency with minimal pauses.")

    if tone in ["Very Monotone", "Monotone"]:
        feedback.append("Try varying your pitch more.")
    elif tone == "Very Expressive":
        feedback.append("Great tone variation, very engaging.")

    if filler_level in ["High", "Excessive"]:
        feedback.append(f"Reduce filler words ({int(filler_rate)} per minute).")

    if confidence == "High":
        feedback.append("You sounded confident and professional.")

    return feedback

# ================= BACKEND ENTRY =================

def record_audio_only(duration=None):
    """Record audio only (used by interview service)."""
    return record_audio(duration=duration)


def analyze_audio_only():
    """Analyze the recorded audio file."""
    print("\n🔍 Starting audio analysis...")
    
    # Check if audio file exists
    if not os.path.exists(AUDIO_FILE):
        print(f"❌ Audio file not found: {AUDIO_FILE}")
        return {
            "error": "No audio recording found",
            "transcript": "",
            "wpm": 0,
            "clarity": "N/A",
            "fluency": "N/A",
            "tone": "N/A",
            "confidence": "Low",
            "fillers": 0,
            "filler_level": "N/A",
            "feedback": ["No audio was recorded. Please check your microphone."]
        }
    
    # Get or load model (cached)
    model = get_whisper_model()
    
    # Transcribe
    text = transcribe_audio(model)

    if not text.strip():
        return {
            "error": "No speech detected",
            "transcript": "",
            "wpm": 0,
            "clarity": "N/A",
            "fluency": "N/A",
            "tone": "N/A",
            "confidence": "Low",
            "fillers": 0,
            "filler_level": "N/A",
            "feedback": ["No speech was detected. Please speak louder and clearer."]
        }

    # Extract features
    voiced_duration, pause_ratio, pitch_variation, volume_variation = extract_audio_features()
    
    # Ensure we have valid duration
    if voiced_duration <= 0:
        voiced_duration = 5.0  # Default to 5 seconds

    # Detect filler words
    total_fillers, filler_rate, filler_level, filler_details = detect_filler_words(
        text, voiced_duration
    )

    # Evaluate speech
    wpm, clarity, fluency, tone, confidence = evaluate_speech(
        text, voiced_duration, pause_ratio, pitch_variation, volume_variation
    )

    # Generate feedback
    feedback = generate_feedback(
        clarity, fluency, tone, confidence, filler_level, filler_rate
    )
    
    print("✅ Audio analysis complete")

    return {
        "transcript": text,
        "wpm": int(wpm),
        "clarity": clarity,
        "fluency": fluency,
        "tone": tone,
        "confidence": confidence,
        "fillers": total_fillers,
        "filler_level": filler_level,
        "filler_details": filler_details,
        "feedback": feedback,
        "voiced_duration": round(voiced_duration, 1),
        "pause_ratio": round(pause_ratio, 2)
    }


def preload_model():
    """Preload the whisper model (call at startup)."""
    get_whisper_model()


def analyze_audio_file(audio_file_path):
    """
    Analyze an audio file (from uploaded recording).
    This is the main entry point for file-based analysis.
    Handles WebM, WAV, and other audio formats.
    """
    print(f"\n🔍 Analyzing audio file: {audio_file_path}")
    
    if not os.path.exists(audio_file_path):
        print(f"❌ Audio file not found: {audio_file_path}")
        return {
            "error": "Audio file not found",
            "transcript": "",
            "wpm": 0,
            "clarity": "N/A",
            "fluency": "N/A",
            "tone": "N/A",
            "confidence": "Low",
            "fillers": 0,
            "filler_level": "N/A"
        }
    
    # Get file size
    file_size = os.path.getsize(audio_file_path)
    print(f"   File size: {file_size / 1024:.1f} KB")
    
    if file_size < 500:  # Less than 500 bytes
        print("⚠️ Audio file too small")
        return {
            "error": "Audio file too small",
            "transcript": "",
            "wpm": 0,
            "clarity": "N/A",
            "fluency": "N/A",
            "tone": "N/A",
            "confidence": "Low",
            "fillers": 0,
            "filler_level": "N/A"
        }
    
    # Convert to WAV if needed for better compatibility
    working_audio_path = audio_file_path
    temp_wav_path = None
    
    if audio_file_path.endswith('.webm') or audio_file_path.endswith('.ogg'):
        temp_wav_path = audio_file_path.rsplit('.', 1)[0] + '_converted.wav'
        try:
            import subprocess
            print("🔄 Converting audio to WAV format...")
            result = subprocess.run(
                ['ffmpeg', '-y', '-i', audio_file_path, '-ar', '16000', '-ac', '1', '-acodec', 'pcm_s16le', temp_wav_path],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0 and os.path.exists(temp_wav_path):
                working_audio_path = temp_wav_path
                print(f"✅ Converted to WAV: {os.path.getsize(temp_wav_path) / 1024:.1f} KB")
            else:
                print(f"⚠️ FFmpeg conversion warning: {result.stderr[:200] if result.stderr else 'Unknown error'}")
        except Exception as e:
            print(f"⚠️ Audio conversion error: {e}, using original file")
    
    # Load and transcribe with Whisper
    model = get_whisper_model()
    text = ""
    
    try:
        print("🧠 Transcribing speech with Whisper...")
        result = model.transcribe(
            working_audio_path,
            language="en",
            fp16=False,
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt="Interview response with filler words like um, uh, like, actually, basically, you know.",
            verbose=False
        )
        
        text = result["text"].strip()
        
        if text:
            print(f"✅ Transcription ({len(text.split())} words): {text[:150]}{'...' if len(text) > 150 else ''}")
        else:
            print("⚠️ No speech detected in transcription")
        
    except Exception as e:
        print(f"❌ Transcription error: {e}")
        import traceback
        traceback.print_exc()
    
    # Cleanup temp file
    if temp_wav_path and os.path.exists(temp_wav_path):
        try:
            os.remove(temp_wav_path)
        except:
            pass
    
    if not text.strip():
        return {
            "error": "No speech detected",
            "transcript": "",
            "wpm": 0,
            "clarity": "N/A",
            "fluency": "N/A",
            "tone": "N/A",
            "confidence": "Low",
            "fillers": 0,
            "filler_level": "N/A",
            "feedback": ["No speech was detected. Please speak louder and closer to the microphone."]
        }
    
    # Extract audio features - use the converted WAV or original
    voiced_duration = 10.0
    pause_ratio = 0.2
    pitch_variation = 25
    volume_variation = 0.03
    total_duration = 30.0
    
    try:
        # Try loading with librosa
        y, sr = librosa.load(working_audio_path if os.path.exists(working_audio_path) else audio_file_path, sr=RATE, mono=True)
        total_duration = librosa.get_duration(y=y, sr=sr)
        print(f"   Audio duration: {total_duration:.1f}s")
        
        if total_duration < 0.5:
            total_duration = 30.0  # Default fallback
        
        # RMS Energy for volume analysis
        energy = librosa.feature.rms(y=y)[0]
        if len(energy) > 0:
            volume_variation = float(np.std(energy))
            mean_volume = float(np.mean(energy))
            
            # Voice activity detection with adaptive threshold
            threshold = mean_volume * 0.25
            voiced_frames = energy > threshold
            
            frame_duration = total_duration / len(energy)
            voiced_duration = float(np.sum(voiced_frames) * frame_duration)
            
            # Ensure reasonable voiced duration
            if voiced_duration < 1.0:
                voiced_duration = total_duration * 0.7
            
            pause_ratio = float(np.sum(~voiced_frames) / len(voiced_frames))
        else:
            voiced_duration = total_duration * 0.8
            pause_ratio = 0.2
        
        # Pitch analysis for tone evaluation
        try:
            pitch, voiced_flag, voiced_probs = librosa.pyin(
                y,
                fmin=librosa.note_to_hz("C2"),
                fmax=librosa.note_to_hz("C7"),
                sr=sr
            )
            
            valid_pitch = pitch[~np.isnan(pitch)]
            if len(valid_pitch) > 0:
                pitch_variation = float(np.std(valid_pitch))
            else:
                pitch_variation = 25.0
        except:
            pitch_variation = 25.0
            
    except Exception as e:
        print(f"⚠️ Feature extraction error: {e}")
        # Use word count to estimate duration
        word_count = len(text.split())
        voiced_duration = max(5.0, word_count / 2.5)  # Assume ~150 WPM
    
    print(f"   Voiced duration: {voiced_duration:.1f}s, Pause ratio: {pause_ratio:.2f}")
    
    # Detect filler words with improved detection
    total_fillers, filler_rate, filler_level, filler_details = detect_filler_words(
        text, voiced_duration
    )
    print(f"   Filler words detected: {total_fillers} ({filler_level}) - {filler_details}")
    
    # Evaluate speech metrics
    wpm, clarity, fluency, tone, confidence = evaluate_speech(
        text, voiced_duration, pause_ratio, pitch_variation, volume_variation
    )
    print(f"   WPM: {wpm}, Clarity: {clarity}, Fluency: {fluency}, Confidence: {confidence}")
    
    # Generate actionable feedback
    feedback = generate_feedback(
        clarity, fluency, tone, confidence, filler_level, filler_rate
    )
    
    return {
        "transcript": text,
        "wpm": int(wpm),
        "clarity": clarity,
        "fluency": fluency,
        "tone": tone,
        "confidence": confidence,
        "fillers": total_fillers,
        "filler_level": filler_level,
        "filler_details": filler_details,
        "feedback": feedback,
        "voiced_duration": round(voiced_duration, 1),
        "pause_ratio": round(pause_ratio, 2)
    }
