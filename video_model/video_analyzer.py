import cv2
import numpy as np
import time
import os
import warnings

# Suppress warnings
warnings.filterwarnings("ignore")

# ================= PATH SETUP =================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# ================= MEDIAPIPE SETUP =================
# Import MediaPipe components with error handling
try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision
    MEDIAPIPE_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ MediaPipe import error: {e}")
    MEDIAPIPE_AVAILABLE = False

# Lazy initialization
_face_detector = None
_landmarker = None
_pose_landmarker = None
_pose_legacy = None


def get_face_detector():
    global _face_detector
    if _face_detector is None and MEDIAPIPE_AVAILABLE:
        try:
            face_detector_options = vision.FaceDetectorOptions(
                base_options=mp_python.BaseOptions(
                    model_asset_path=os.path.join(SCRIPT_DIR, "blaze_face_short_range.tflite")
                ),
                running_mode=vision.RunningMode.IMAGE
            )
            _face_detector = vision.FaceDetector.create_from_options(face_detector_options)
        except Exception as e:
            print(f"⚠️ Face detector init error: {e}")
    return _face_detector


def get_face_landmarker():
    global _landmarker
    if _landmarker is None and MEDIAPIPE_AVAILABLE:
        try:
            landmark_options = vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(
                    model_asset_path=os.path.join(SCRIPT_DIR, "face_landmarker.task")
                ),
                running_mode=vision.RunningMode.IMAGE,
                num_faces=1,
                output_face_blendshapes=True
            )
            _landmarker = vision.FaceLandmarker.create_from_options(landmark_options)
        except Exception as e:
            print(f"⚠️ Face landmarker init error: {e}")
    return _landmarker


def get_pose_detector():
    """Initialize pose detection - try Tasks API first, then legacy."""
    global _pose_landmarker, _pose_legacy
    
    # Try the new Tasks API first
    if _pose_landmarker is None and MEDIAPIPE_AVAILABLE:
        try:
            pose_model_path = os.path.join(SCRIPT_DIR, "pose_landmarker.task")
            if os.path.exists(pose_model_path):
                pose_options = vision.PoseLandmarkerOptions(
                    base_options=mp_python.BaseOptions(model_asset_path=pose_model_path),
                    running_mode=vision.RunningMode.IMAGE
                )
                _pose_landmarker = vision.PoseLandmarker.create_from_options(pose_options)
                return _pose_landmarker
        except Exception as e:
            print(f"⚠️ Pose Tasks API not available: {e}")
    
    # Fall back to legacy solutions API
    if _pose_legacy is None and MEDIAPIPE_AVAILABLE:
        try:
            if hasattr(mp, 'solutions') and hasattr(mp.solutions, 'pose'):
                _pose_legacy = mp.solutions.pose.Pose(
                    static_image_mode=True,
                    model_complexity=1,
                    min_detection_confidence=0.5
                )
                return _pose_legacy
        except Exception as e:
            print(f"⚠️ Pose legacy API not available: {e}")
    
    return _pose_landmarker or _pose_legacy

# ================= HELPERS =================

def eye_aspect_ratio(landmarks, indices):
    """Calculate eye aspect ratio for blink detection."""
    # Top and bottom of eye
    top = landmarks[indices[1]]
    bottom = landmarks[indices[5]]
    # Left and right corners
    left = landmarks[indices[0]]
    right = landmarks[indices[3]]
    
    vertical = abs(top.y - bottom.y)
    horizontal = abs(right.x - left.x)
    
    if horizontal == 0:
        return 0
    return vertical / horizontal


def detect_expression(blendshapes):
    """Detect facial expression from blendshapes."""
    if not blendshapes:
        return "Neutral"
    
    # Extract relevant blendshape scores
    scores = {bs.category_name: bs.score for bs in blendshapes}
    
    # Check for smile (mouth corners up)
    smile_left = scores.get("mouthSmileLeft", 0)
    smile_right = scores.get("mouthSmileRight", 0)
    smile_score = (smile_left + smile_right) / 2
    
    # Check for raised eyebrows (surprise)
    brow_up_left = scores.get("browOuterUpLeft", 0)
    brow_up_right = scores.get("browOuterUpRight", 0)
    surprise_score = (brow_up_left + brow_up_right) / 2
    
    # Check for frown/tension (eyebrows down)
    brow_down_left = scores.get("browDownLeft", 0)
    brow_down_right = scores.get("browDownRight", 0)
    tension_score = (brow_down_left + brow_down_right) / 2
    
    # Determine expression
    if smile_score > 0.3:
        return "Smiling"
    elif surprise_score > 0.3:
        return "Surprised"
    elif tension_score > 0.3:
        return "Tensed"
    else:
        return "Neutral"


def analyze_posture_from_pose(pose_landmarks, frame_height, frame_width):
    """Analyze posture from pose landmarks (if available)."""
    if not pose_landmarks:
        return "Unknown", 50
    
    try:
        landmarks = pose_landmarks.landmark
        
        # Get landmark indices (compatible with different MediaPipe versions)
        LEFT_SHOULDER = 11
        RIGHT_SHOULDER = 12
        LEFT_EAR = 7
        RIGHT_EAR = 8
        
        left_shoulder = landmarks[LEFT_SHOULDER]
        right_shoulder = landmarks[RIGHT_SHOULDER]
        left_ear = landmarks[LEFT_EAR]
        right_ear = landmarks[RIGHT_EAR]
        
        # Calculate shoulder tilt
        shoulder_diff = abs(left_shoulder.y - right_shoulder.y)
        
        # Calculate head tilt
        head_tilt = abs(left_ear.y - right_ear.y)
        
        # Calculate visibility
        shoulder_visibility = (left_shoulder.visibility + right_shoulder.visibility) / 2
        
        # Score posture (0-100)
        posture_score = 100
        
        if shoulder_diff > 0.05:
            posture_score -= min(30, shoulder_diff * 300)
        
        if head_tilt > 0.03:
            posture_score -= min(20, head_tilt * 300)
        
        if shoulder_visibility < 0.7:
            posture_score -= 20
        
        posture_score = max(0, posture_score)
        
        if posture_score >= 80:
            rating = "Excellent"
        elif posture_score >= 60:
            rating = "Good"
        elif posture_score >= 40:
            rating = "Needs Improvement"
        else:
            rating = "Poor"
        
        return rating, posture_score
    except Exception as e:
        return "Unknown", 50


def analyze_posture_from_face(face_landmarks, frame_width, frame_height):
    """
    Estimate posture from face landmarks when pose detection is unavailable.
    Uses face orientation and position to infer posture.
    """
    if not face_landmarks:
        return "Unknown", 50
    
    try:
        # Key facial landmarks
        nose_tip = face_landmarks[1]
        left_eye = face_landmarks[33]
        right_eye = face_landmarks[263]
        chin = face_landmarks[152]
        forehead = face_landmarks[10]
        left_cheek = face_landmarks[234]
        right_cheek = face_landmarks[454]
        
        posture_score = 100
        
        # Check 1: Head tilt (eyes should be level)
        eye_tilt = abs(left_eye.y - right_eye.y)
        if eye_tilt > 0.05:
            posture_score -= min(25, eye_tilt * 300)
        
        # Check 2: Face centered (not turned too much)
        face_center_x = (left_cheek.x + right_cheek.x) / 2
        nose_offset = abs(nose_tip.x - face_center_x)
        if nose_offset > 0.1:
            posture_score -= min(20, nose_offset * 150)
        
        # Check 3: Head not tilted forward/back (check vertical face span)
        face_height = abs(chin.y - forehead.y)
        if face_height < 0.15:  # Face too small = leaning back
            posture_score -= 15
        elif face_height > 0.4:  # Face too large = leaning forward
            posture_score -= 15
        
        # Check 4: Face roughly centered in frame
        face_center_in_frame = (left_eye.x + right_eye.x) / 2
        if face_center_in_frame < 0.3 or face_center_in_frame > 0.7:
            posture_score -= 10
        
        posture_score = max(0, min(100, posture_score))
        
        if posture_score >= 80:
            rating = "Excellent"
        elif posture_score >= 60:
            rating = "Good"
        elif posture_score >= 40:
            rating = "Needs Improvement"
        else:
            rating = "Poor"
        
        return rating, posture_score
    except Exception as e:
        return "Good", 65  # Default to reasonable score


def analyze_posture(pose_landmarks, frame_height, frame_width):
    """Legacy wrapper for backward compatibility."""
    return analyze_posture_from_pose(pose_landmarks, frame_height, frame_width)


# ================= MAIN VIDEO ANALYSIS =================

def run_video_analysis(duration=10):
    """
    Run comprehensive video analysis for interview evaluation.
    
    Analyzes:
    - Eye contact (looking at camera)
    - Facial expressions (smile, neutral, tensed, surprised)
    - Posture (shoulder alignment, head position)
    - Multiple person detection
    - Eyes closed/blink detection
    
    Returns:
        dict: Complete video analysis results
    """
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("❌ Could not open camera")
        return {
            "error": "Camera not available",
            "eye_contact_percentage": 0,
            "eye_contact_rating": "Unknown"
        }
    
    # Get frame dimensions
    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    # Initialize trackers
    start_time = time.time()
    last_frame_time = time.time()
    
    good_eye_contact_time = 0
    total_frames = 0
    multiple_person_count = 0
    eyes_closed_count = 0
    
    expression_counts = {
        "Smiling": 0,
        "Tensed": 0,
        "Surprised": 0,
        "Neutral": 0
    }
    
    posture_scores = []
    
    # Get detectors
    face_detector = get_face_detector()
    landmarker = get_face_landmarker()
    pose = get_pose_detector()
    
    # Eye landmark indices
    LEFT_EYE_INDICES = [33, 160, 158, 133, 153, 144]
    RIGHT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
    EAR_THRESHOLD = 0.2  # Below this = eyes closed
    
    print("\n📹 Video analysis started...")
    
    while time.time() - start_time < duration:
        ret, frame = cap.read()
        if not ret:
            break
        
        total_frames += 1
        current_time = time.time()
        delta_time = current_time - last_frame_time
        last_frame_time = current_time
        
        h, w, _ = frame.shape
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        
        # Face detection
        try:
            face_detection_result = face_detector.detect(mp_image)
            num_faces = len(face_detection_result.detections) if face_detection_result.detections else 0
        except Exception:
            num_faces = 0
        
        # Track multiple persons
        if num_faces > 1:
            multiple_person_count += 1
        
        # Face landmark analysis (only if single face)
        if num_faces == 1:
            try:
                result = landmarker.detect(mp_image)
                
                if result and result.face_landmarks:
                    face = result.face_landmarks[0]
                    
                    # Eye contact detection (nose position relative to center)
                    nose = face[1]  # Nose tip landmark
                    nose_x = int(nose.x * w)
                    center_x = w // 2
                    
                    # Good eye contact if looking within center region
                    if abs(nose_x - center_x) < w * 0.15:  # 15% tolerance
                        good_eye_contact_time += delta_time
                    
                    # Eye aspect ratio for blink detection
                    left_ear = eye_aspect_ratio(face, LEFT_EYE_INDICES)
                    right_ear = eye_aspect_ratio(face, RIGHT_EYE_INDICES)
                    avg_ear = (left_ear + right_ear) / 2
                    
                    if avg_ear < EAR_THRESHOLD:
                        eyes_closed_count += 1
                    
                    # Expression detection using blendshapes
                    if result.face_blendshapes:
                        expression = detect_expression(result.face_blendshapes[0])
                        expression_counts[expression] += 1
                    else:
                        expression_counts["Neutral"] += 1
                        
            except Exception as e:
                pass  # Continue even if landmark detection fails
        
        # Posture analysis
        try:
            pose_result = pose.process(rgb_frame)
            if pose_result.pose_landmarks:
                _, posture_score = analyze_posture(
                    pose_result.pose_landmarks, h, w
                )
                posture_scores.append(posture_score)
        except Exception:
            pass
        
        # Display frame with overlay
        elapsed = int(current_time - start_time)
        remaining = duration - elapsed
        cv2.putText(frame, f"Time: {remaining}s", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.putText(frame, "Look at the camera", (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        cv2.imshow("Interview Cam", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()
    
    # Calculate final metrics
    total_time = time.time() - start_time
    
    # Eye contact percentage
    eye_contact_percentage = int(
        (good_eye_contact_time / total_time) * 100
    ) if total_time > 0 else 0
    
    # Eye contact rating
    if eye_contact_percentage >= 70:
        eye_contact_rating = "Excellent"
    elif eye_contact_percentage >= 50:
        eye_contact_rating = "Good"
    elif eye_contact_percentage >= 30:
        eye_contact_rating = "Needs Improvement"
    else:
        eye_contact_rating = "Poor"
    
    # Most common expression
    most_common_expression = max(expression_counts, key=expression_counts.get)
    
    # Average posture score
    avg_posture_score = np.mean(posture_scores) if posture_scores else 50
    
    if avg_posture_score >= 80:
        posture_rating = "Excellent"
    elif avg_posture_score >= 60:
        posture_rating = "Good"
    elif avg_posture_score >= 40:
        posture_rating = "Needs Improvement"
    else:
        posture_rating = "Poor"
    
    print(f"\n✅ Video analysis complete")
    print(f"   Eye Contact: {eye_contact_percentage}% ({eye_contact_rating})")
    print(f"   Expression: {most_common_expression}")
    print(f"   Posture: {posture_rating}")
    
    return {
        "duration_seconds": int(total_time),
        "eye_contact_percentage": eye_contact_percentage,
        "eye_contact_rating": eye_contact_rating,
        "good_eye_contact_time": int(good_eye_contact_time),
        "most_common_expression": most_common_expression,
        "expression_breakdown": expression_counts,
        "posture_rating": posture_rating,
        "posture_score": int(avg_posture_score),
        "multiple_persons": multiple_person_count,
        "eyes_closed_count": eyes_closed_count,
        "total_frames_analyzed": total_frames
    }


def analyze_video_file(video_path):
    """
    Analyze a video file for interview evaluation.
    This processes an uploaded video file instead of live camera.
    Handles WebM, MP4, and other video formats.
    
    Analyzes:
    - Eye contact (looking at camera)
    - Facial expressions
    - Posture
    - Multiple person detection
    """
    print(f"\n📹 Analyzing video file: {video_path}")
    
    if not os.path.exists(video_path):
        print(f"❌ Video file not found: {video_path}")
        return {
            "error": "Video file not found",
            "eye_contact_percentage": 0,
            "eye_contact_rating": "Unknown",
            "most_common_expression": "Unknown",
            "posture_rating": "N/A",
            "posture_score": 0
        }
    
    file_size = os.path.getsize(video_path)
    print(f"   File size: {file_size / 1024:.1f} KB")
    
    # Try to convert WebM to MP4 if needed for better OpenCV compatibility
    working_video_path = video_path
    temp_video_path = None
    
    if video_path.endswith('.webm'):
        temp_video_path = video_path.rsplit('.', 1)[0] + '_converted.mp4'
        try:
            import subprocess
            print("🔄 Converting video to MP4 format for better analysis...")
            result = subprocess.run(
                ['ffmpeg', '-y', '-i', video_path, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '28', temp_video_path],
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode == 0 and os.path.exists(temp_video_path):
                working_video_path = temp_video_path
                print(f"✅ Converted to MP4: {os.path.getsize(temp_video_path) / 1024:.1f} KB")
            else:
                print(f"⚠️ Video conversion failed, using original WebM")
        except Exception as e:
            print(f"⚠️ Video conversion error: {e}, using original file")
    
    cap = cv2.VideoCapture(working_video_path)
    
    if not cap.isOpened():
        print("❌ Could not open video file")
        # Cleanup temp file
        if temp_video_path and os.path.exists(temp_video_path):
            try:
                os.remove(temp_video_path)
            except:
                pass
        return {
            "error": "Could not open video",
            "eye_contact_percentage": 0,
            "eye_contact_rating": "Unknown",
            "most_common_expression": "Unknown",
            "posture_rating": "N/A",
            "posture_score": 0
        }
    
    # Get video properties
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0 or fps > 120:
        fps = 30.0  # Default fallback
    
    total_frames_in_video = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video_duration = total_frames_in_video / fps if fps > 0 else 0
    
    print(f"   Resolution: {frame_width}x{frame_height}")
    print(f"   FPS: {fps:.1f}, Duration: {video_duration:.1f}s, Frames: {total_frames_in_video}")
    
    # Initialize trackers
    good_eye_contact_frames = 0
    total_analyzed_frames = 0
    faces_detected_frames = 0
    multiple_person_count = 0
    eyes_closed_count = 0
    
    expression_counts = {
        "Smiling": 0,
        "Tensed": 0,
        "Surprised": 0,
        "Neutral": 0
    }
    
    posture_scores = []
    
    # Get detectors
    try:
        face_detector = get_face_detector()
        landmarker = get_face_landmarker()
        pose = get_pose_detector()
    except Exception as e:
        print(f"❌ Failed to initialize detectors: {e}")
        cap.release()
        return {
            "error": f"Detector initialization failed: {e}",
            "eye_contact_percentage": 0,
            "eye_contact_rating": "Unknown",
            "most_common_expression": "Unknown",
            "posture_rating": "N/A",
            "posture_score": 0
        }
    
    # Eye landmark indices for MediaPipe
    LEFT_EYE_INDICES = [33, 160, 158, 133, 153, 144]
    RIGHT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
    EAR_THRESHOLD = 0.18  # Slightly lower threshold for better detection
    
    # Process frames - analyze more frames for accuracy
    frame_skip = max(1, int(fps / 8))  # Analyze ~8 frames per second for better accuracy
    frame_num = 0
    
    print(f"   Analyzing every {frame_skip} frame(s)...")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        frame_num += 1
        
        # Skip frames for efficiency
        if frame_num % frame_skip != 0:
            continue
        
        total_analyzed_frames += 1
        
        h, w = frame.shape[:2]
        
        # Resize frame if too large for faster processing
        if w > 640:
            scale = 640 / w
            frame = cv2.resize(frame, (640, int(h * scale)))
            h, w = frame.shape[:2]
        
        # Convert to RGB for MediaPipe
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Create MediaPipe image if available
        mp_image = None
        if MEDIAPIPE_AVAILABLE:
            try:
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            except Exception as e:
                pass
        
        # Face detection
        num_faces = 0
        if mp_image is not None and face_detector is not None:
            try:
                face_detection_result = face_detector.detect(mp_image)
                num_faces = len(face_detection_result.detections) if face_detection_result.detections else 0
            except Exception as e:
                pass
        
        # Track multiple persons
        if num_faces > 1:
            multiple_person_count += 1
        
        # Face landmark analysis
        if num_faces >= 1 and mp_image is not None and landmarker is not None:
            faces_detected_frames += 1
            try:
                result = landmarker.detect(mp_image)
                
                if result and result.face_landmarks and len(result.face_landmarks) > 0:
                    face = result.face_landmarks[0]
                    
                    # ===== IMPROVED EYE CONTACT DETECTION =====
                    # Use multiple landmarks for more accurate gaze estimation
                    nose_tip = face[1]      # Nose tip
                    nose_bridge = face[6]   # Nose bridge
                    left_eye_inner = face[133]   # Left eye inner corner
                    left_eye_outer = face[33]    # Left eye outer corner
                    right_eye_inner = face[362]  # Right eye inner corner
                    right_eye_outer = face[263]  # Right eye outer corner
                    chin = face[152]        # Chin
                    forehead = face[10]     # Forehead
                    
                    # Calculate face center using eye corners
                    face_center_x = (left_eye_outer.x + right_eye_outer.x) / 2
                    face_center_y = (forehead.y + chin.y) / 2
                    
                    # Check horizontal alignment (nose should be centered)
                    nose_deviation_x = abs(nose_tip.x - face_center_x)
                    
                    # Check vertical alignment (face should be roughly level)
                    eye_level_diff = abs(left_eye_outer.y - right_eye_outer.y)
                    
                    # Check if face is turned too much (using nose bridge position)
                    left_eye_dist = abs(nose_bridge.x - left_eye_inner.x)
                    right_eye_dist = abs(nose_bridge.x - right_eye_inner.x)
                    face_turn_ratio = min(left_eye_dist, right_eye_dist) / max(left_eye_dist, right_eye_dist) if max(left_eye_dist, right_eye_dist) > 0 else 0
                    
                    # Determine eye contact - more lenient thresholds
                    horizontal_ok = nose_deviation_x < 0.12  # 12% tolerance
                    vertical_ok = eye_level_diff < 0.08      # 8% tolerance
                    facing_camera = face_turn_ratio > 0.6    # Not turned more than 40%
                    
                    if horizontal_ok and vertical_ok and facing_camera:
                        good_eye_contact_frames += 1
                    
                    # Eye aspect ratio for blink/closed eyes detection
                    try:
                        left_ear = eye_aspect_ratio(face, LEFT_EYE_INDICES)
                        right_ear = eye_aspect_ratio(face, RIGHT_EYE_INDICES)
                        avg_ear = (left_ear + right_ear) / 2
                        
                        if avg_ear < EAR_THRESHOLD:
                            eyes_closed_count += 1
                    except:
                        pass
                    
                    # Expression detection using blendshapes
                    if result.face_blendshapes and len(result.face_blendshapes) > 0:
                        expression = detect_expression(result.face_blendshapes[0])
                        expression_counts[expression] += 1
                    else:
                        expression_counts["Neutral"] += 1
                    
                    # Posture analysis from FACE LANDMARKS (works without pose detection!)
                    try:
                        _, face_posture_score = analyze_posture_from_face(face, w, h)
                        posture_scores.append(face_posture_score)
                    except:
                        pass
                        
                else:
                    expression_counts["Neutral"] += 1
                        
            except Exception as e:
                expression_counts["Neutral"] += 1
        
        # Try pose detection if available (bonus, not required)
        if pose is not None:
            try:
                pose_result = pose.process(rgb_frame)
                if pose_result and hasattr(pose_result, 'pose_landmarks') and pose_result.pose_landmarks:
                    rating, posture_score = analyze_posture_from_pose(
                        pose_result.pose_landmarks, h, w
                    )
                    # Replace face-based score with more accurate pose-based score
                    if posture_scores:
                        posture_scores[-1] = posture_score
                    else:
                        posture_scores.append(posture_score)
            except Exception as e:
                pass  # Face-based posture already captured above
    
    cap.release()
    
    # Cleanup temp file
    if temp_video_path and os.path.exists(temp_video_path):
        try:
            os.remove(temp_video_path)
        except:
            pass
    
    print(f"   Analyzed {total_analyzed_frames} frames, faces detected in {faces_detected_frames}")
    
    # Calculate final metrics
    # Use faces_detected_frames as denominator for more accurate eye contact %
    if faces_detected_frames > 0:
        eye_contact_percentage = int((good_eye_contact_frames / faces_detected_frames) * 100)
    elif total_analyzed_frames > 0:
        eye_contact_percentage = int((good_eye_contact_frames / total_analyzed_frames) * 100)
    else:
        eye_contact_percentage = 0
    
    # Ensure percentage is within bounds
    eye_contact_percentage = max(0, min(100, eye_contact_percentage))
    
    # Eye contact rating
    if eye_contact_percentage >= 70:
        eye_contact_rating = "Excellent"
    elif eye_contact_percentage >= 50:
        eye_contact_rating = "Good"
    elif eye_contact_percentage >= 30:
        eye_contact_rating = "Needs Improvement"
    else:
        eye_contact_rating = "Poor"
    
    # Most common expression
    total_expressions = sum(expression_counts.values())
    if total_expressions > 0:
        most_common_expression = max(expression_counts, key=expression_counts.get)
    else:
        most_common_expression = "Neutral"
    
    # Average posture score
    if posture_scores:
        avg_posture_score = np.mean(posture_scores)
    else:
        # Default to moderate score if no pose detected
        avg_posture_score = 60
    
    if avg_posture_score >= 80:
        posture_rating = "Excellent"
    elif avg_posture_score >= 60:
        posture_rating = "Good"
    elif avg_posture_score >= 40:
        posture_rating = "Needs Improvement"
    else:
        posture_rating = "Poor"
    
    print(f"✅ Video analysis complete")
    print(f"   Eye Contact: {eye_contact_percentage}% ({eye_contact_rating}) - {good_eye_contact_frames}/{faces_detected_frames} frames")
    print(f"   Expression: {most_common_expression} - breakdown: {expression_counts}")
    print(f"   Posture: {posture_rating} ({int(avg_posture_score)}%) - {len(posture_scores)} measurements")
    
    return {
        "duration_seconds": int(video_duration),
        "eye_contact_percentage": eye_contact_percentage,
        "eye_contact_rating": eye_contact_rating,
        "good_eye_contact_frames": good_eye_contact_frames,
        "faces_detected_frames": faces_detected_frames,
        "most_common_expression": most_common_expression,
        "expression_breakdown": expression_counts,
        "posture_rating": posture_rating,
        "posture_score": int(avg_posture_score),
        "multiple_persons": multiple_person_count,
        "eyes_closed_count": eyes_closed_count,
        "total_frames_analyzed": total_analyzed_frames
    }
