## core/face_tracking.py
## Funzioni per estrarre le coordinate degli occhi usando MediaPipe FaceLandmarker (Task API).
## Fornisce:
## - `get_eye_coordinates(hand_landmarks)` per stimare occhi da landmark mano (legacy)
## - `get_face_eye_coordinates(frame)` per rilevare occhi dal volto usando MediaPipe FaceLandmarker

import cv2
import mediapipe as mp
import os
import urllib.request
import ssl

# Inizializza MediaPipe FaceLandmarker (Task API per Python 3.13+)
face_landmarker = None

# Indici dei landmark per gli iridi
LEFT_IRIS_CENTER = 468
RIGHT_IRIS_CENTER = 473

try:
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision as mp_vision

    # Download model if not exists
    model_path = "/tmp/face_landmarker.task"
    if not os.path.exists(model_path):
        print("📥 Downloading face tracking model...")
        url = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
        # Create SSL context that doesn't verify certificates (for model download only)
        ssl_context = ssl._create_unverified_context()
        with urllib.request.urlopen(url, context=ssl_context) as response:
            with open(model_path, 'wb') as out_file:
                out_file.write(response.read())
        print("✅ Face model downloaded successfully")

    base_options = python.BaseOptions(model_asset_path=model_path)
    options = mp_vision.FaceLandmarkerOptions(
        base_options=base_options,
        num_faces=1,
        min_face_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )
    face_landmarker = mp_vision.FaceLandmarker.create_from_options(options)
    print("✅ Face tracking initialized (MediaPipe FaceLandmarker Task API)")
    print("   - Max faces: 1")
    print("   - Detection confidence: 0.5")
    print("   - Model: /tmp/face_landmarker.task")
except Exception as e:
    print(f"⚠️  Face tracking initialization failed: {e}")
    import traceback
    traceback.print_exc()
    print("⚠️  Face tracking disabled - will use fallback center position")
    face_landmarker = None


def get_eye_coordinates(hand_landmarks):
    """
    [LEGACY] Estrae le coordinate degli occhi da una mano (punta indice e medio).
    Questa funzione è mantenuta per compatibilità ma non è più usata.
    """
    if not hand_landmarks:
        return {
            "eye_1_x": 0.0, "eye_1_y": 0.0,
            "eye_2_x": 0.0, "eye_2_y": 0.0,
        }

    # Indice = 8, Medio = 12 (nella hand model di MediaPipe)
    try:
        eye_1 = hand_landmarks.landmark[8]
        eye_2 = hand_landmarks.landmark[12]
    except Exception:
        return {
            "eye_1_x": 0.0, "eye_1_y": 0.0,
            "eye_2_x": 0.0, "eye_2_y": 0.0,
        }

    return {
        "eye_1_x": eye_1.x,
        "eye_1_y": eye_1.y,
        "eye_2_x": eye_2.x,
        "eye_2_y": eye_2.y,
    }


def get_face_eye_coordinates(frame):
    """
    Rileva gli occhi usando MediaPipe FaceLandmarker (Task API) con iris landmarks.
    Ritorna coordinate normalizzate (0-1 range) degli iridi.

    Returns:
        {
            "detected": bool,  # True se almeno un occhio rilevato
            "left": {"x": float, "y": float},  # Left iris position (normalized)
            "right": {"x": float, "y": float}  # Right iris position (normalized)
        }
    """
    # Fallback: posizioni centrate se face landmarker non disponibile
    fallback = {
        "detected": False,
        "left": {"x": 0.5, "y": 0.4},
        "right": {"x": 0.5, "y": 0.4}
    }

    if face_landmarker is None:
        return fallback

    try:
        # MediaPipe Task API richiede RGB e formato Image
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # Detect face landmarks
        results = face_landmarker.detect(mp_image)

        if results.face_landmarks and len(results.face_landmarks) > 0:
            # Prendi il primo volto rilevato
            landmarks = results.face_landmarks[0]

            # Estrai coordinate iridi (già normalizzate 0-1 da MediaPipe)
            try:
                left_iris = landmarks[LEFT_IRIS_CENTER]
                right_iris = landmarks[RIGHT_IRIS_CENTER]

                return {
                    "detected": True,
                    "left": {
                        "x": left_iris.x,
                        "y": left_iris.y
                    },
                    "right": {
                        "x": right_iris.x,
                        "y": right_iris.y
                    }
                }
            except (IndexError, AttributeError) as e:
                print(f"⚠️ Iris landmark access error: {e}")
                pass

    except Exception as e:
        print(f"⚠️ Face detection error: {e}")

    # Fallback se nessun volto rilevato o errore
    return fallback
