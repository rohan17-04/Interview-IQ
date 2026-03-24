"""
Test script to verify all AI models are working correctly.
Run this to diagnose issues with the interview analysis.
"""

import os
import sys
import numpy as np

print("=" * 60)
print("AI INTERVIEW COACH - MODEL DIAGNOSTICS")
print("=" * 60)

# Test 1: Whisper Speech Recognition
print("\n[1/4] Testing Whisper Speech Recognition...")
try:
    import whisper
    model = whisper.load_model("base")
    print("  ✅ Whisper model loaded")
    
    # Create test audio with actual speech-like patterns
    import soundfile as sf
    duration = 5  # seconds
    sample_rate = 16000
    t = np.linspace(0, duration, int(sample_rate * duration))
    # Generate a simple tone (not speech, but tests the pipeline)
    test_audio = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write("_test_audio.wav", test_audio, sample_rate)
    
    result = model.transcribe("_test_audio.wav", language="en", fp16=False)
    print(f"  ✅ Transcription works (got: '{result['text'][:50]}...' or empty for tone)")
    os.remove("_test_audio.wav")
except Exception as e:
    print(f"  ❌ Whisper error: {e}")

# Test 2: MediaPipe Face Detection
print("\n[2/4] Testing MediaPipe Face Detection...")
try:
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision
    
    # Check if model files exist
    model_path = os.path.join(os.path.dirname(__file__), "video_model", "blaze_face_short_range.tflite")
    landmark_path = os.path.join(os.path.dirname(__file__), "video_model", "face_landmarker.task")
    
    if os.path.exists(model_path):
        print(f"  ✅ Face detector model found: {os.path.getsize(model_path)} bytes")
    else:
        print(f"  ❌ Face detector model NOT found at: {model_path}")
    
    if os.path.exists(landmark_path):
        print(f"  ✅ Face landmarker model found: {os.path.getsize(landmark_path)} bytes")
    else:
        print(f"  ❌ Face landmarker model NOT found at: {landmark_path}")
    
    # Test face detection
    face_detector_options = vision.FaceDetectorOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.IMAGE
    )
    detector = vision.FaceDetector.create_from_options(face_detector_options)
    print("  ✅ Face detector initialized")
    
    # Test with a blank image
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=test_image)
    result = detector.detect(mp_image)
    print(f"  ✅ Face detection works (found {len(result.detections) if result.detections else 0} faces in blank image)")
    
except Exception as e:
    print(f"  ❌ MediaPipe error: {e}")
    import traceback
    traceback.print_exc()

# Test 3: MediaPipe Pose Detection
print("\n[3/4] Testing MediaPipe Pose Detection...")
try:
    pose = mp.solutions.pose.Pose(
        static_image_mode=True,
        model_complexity=1,
        min_detection_confidence=0.5
    )
    print("  ✅ Pose detector initialized")
    
    # Test with blank image
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    result = pose.process(test_image)
    print(f"  ✅ Pose detection works (landmarks: {result.pose_landmarks is not None})")
    
except Exception as e:
    print(f"  ❌ Pose detection error: {e}")

# Test 4: FFmpeg
print("\n[4/4] Testing FFmpeg...")
try:
    import subprocess
    result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
    if result.returncode == 0:
        version_line = result.stdout.split('\n')[0]
        print(f"  ✅ FFmpeg found: {version_line}")
    else:
        print("  ❌ FFmpeg not working properly")
except FileNotFoundError:
    print("  ❌ FFmpeg NOT FOUND - Please install FFmpeg!")
except Exception as e:
    print(f"  ❌ FFmpeg error: {e}")

# Test 5: Check uploads directory
print("\n[5/5] Checking file system...")
uploads_dir = os.path.join(os.path.dirname(__file__), "uploads")
if not os.path.exists(uploads_dir):
    os.makedirs(uploads_dir)
    print(f"  ✅ Created uploads directory: {uploads_dir}")
else:
    print(f"  ✅ Uploads directory exists: {uploads_dir}")

print("\n" + "=" * 60)
print("DIAGNOSTICS COMPLETE")
print("=" * 60)
print("\nIf all tests pass but analysis still fails, the issue is likely:")
print("1. Browser WebM recording format not being processed correctly")
print("2. Audio/video files being empty or corrupted")
print("3. Network issues between frontend and backend")
print("\nNext step: Check the backend console output when you record.")
