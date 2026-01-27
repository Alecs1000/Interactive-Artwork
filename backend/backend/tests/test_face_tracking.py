"""
Test e dimostrazione del rilevamento volto e occhi con MediaPipe.

Questo script testa il rilevamento facciale aprendo la webcam,
rilevando volti e marcando gli occhi (iridi) in tempo reale.
Mostra informazioni sul rilevamento e permette di uscire con Q.

Utilizzo: python test_face_tracking.py

Dipendenze: cv2, mediapipe, numpy
"""

import cv2
import mediapipe as mp
import numpy as np

# --------------------------------------
#   CONFIGURAZIONE FACE TRACKING
# --------------------------------------
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    max_num_faces=1,
    refine_landmarks=True,     # include i landmark dell'iride
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

LEFT_IRIS = 468
RIGHT_IRIS = 473


# --------------------------------------
#   VALIDAZIONE PUNTO VISIBLE
#   Controlla che un punto (x,y) calcolato in pixel sia effettivamente
#   dentro i bordi del frame prima di usarlo come riferimento.
#   Molti calcoli sulle landmarks possono fallire o restituire valori
#   fuori range (ad esempio per errori di tracking parziale), invece verifica
#   la visibilità e evita di disegnare o usare coordinate invalide.
# --------------------------------------
def is_point_visible(pt, w, h):
    """
    Verifica se un punto è visibile entro i bordi del frame.

    Args:
        pt: Tupla (x, y) o None
        w: Larghezza del frame
        h: Altezza del frame

    Returns:
        bool: True se il punto è valido e visibile
    """
    """Ritorna True se il punto è interno ai bordi del frame."""
    if pt is None:
        return False
    x, y = pt
    return 0 < x < w and 0 < y < h

# --------------------------------------
#   TROVA CENTRO OCCHI
#   Estrae i centri degli iridi dalle landmarks e li valida.
#   Usa gli indici dell'iride (refine_landmarks True) perché sono più stabili per stime di gaze rispetto ai soli contorni oculari.
#   Le coordinate normalizzate vengono convertite in pixel moltiplicando per larghezza/altezza del frame.
#   Sono inseriti dentro try/except dato che alcune volte i landmark non sono presenti o il modello può restituire risultati parziali; è più semplice e sicuro tornare `None` in quei casi.
#   Alla `is_point_visible` serve per evitare coordinate fuori schermo.
#    Ritorna due tuple (left, right) con coordinate pixel o None.
# --------------------------------------
def get_eye_centers(landmarks, w, h):
    """
    Estrae e valida le coordinate dei centri degli occhi.

    Args:
        landmarks: Lista di landmark del volto da MediaPipe
        w: Larghezza del frame
        h: Altezza del frame

    Returns:
        tuple: (left_eye_center, right_eye_center) come tuple (x,y) o None
    """
    
    left = None
    right = None

    # Prova a leggere i landmark dell'iride e convertirli in pixel
    try:
        left = (int(landmarks[LEFT_IRIS].x * w), int(landmarks[LEFT_IRIS].y * h))
    except Exception:
        left = None

    try:
        right = (int(landmarks[RIGHT_IRIS].x * w), int(landmarks[RIGHT_IRIS].y * h))
    except Exception:
        right = None

    # Valida che i punti siano effettivamente dentro il frame
    if not is_point_visible(left, w, h):
        left = None
    if not is_point_visible(right, w, h):
        right = None

    return left, right


# --------------------------------------
#   CALCOLO PUNTO TARGET OCCHI
#   Calcola il punto target da seguire in base agli occhi rilevati.
#   Se entrambi gli occhi sono visibili viene scelto il punto medio
#   perché rappresenta una stima semplice e stabile del punto di interesse visivo.
#   Se è visibile un solo occhio viene usata la sua posizione come proxy (sostituto del punto centrale).
#   Se nessun occhio è rilevato viene usato il centro del frame come fallback.
#   La funzione ritorna una tupla contenente il punto target e le informazioni sugli occhi rilevati.
# --------------------------------------
def calculate_target_point(left, right, frame_w, frame_h):
    """
    Calcola il punto target basato sugli occhi rilevati.

    Args:
        left: Tupla (x,y) dell'occhio sinistro o None
        right: Tupla (x,y) dell'occhio destro o None
        frame_w: Larghezza del frame
        frame_h: Altezza del frame

    Returns:
        tuple: (target_point, eyes_detected_count)
    """
    if left and right:
        # centro tra i due occhi
        x = (left[0] + right[0]) // 2
        y = (left[1] + right[1]) // 2
        eyes_detected = 2
    elif left:
        x, y = left
        eyes_detected = 1
    elif right:
        x, y = right
        eyes_detected = 1
    else:
        x = frame_w // 2
        y = frame_h // 2
        eyes_detected = 0

    return (x, y), eyes_detected


# --------------------------------------
#   MAIN
#   Esegue il ciclo principale di cattura del video e visualizzazione dei risultati.
#   Viene usato VideoCapture(0) per semplicità perché nella maggior parte dei casi il dispositivo principale è 0. Se si volesse supportare
#   Il disegno e il debug overlay sono mantenuti semplici con cerchi
#   sugli iridi e un punto target centrale.
# --------------------------------------

def main():
    """
    Funzione principale per test del rilevamento volto.

    Apre la webcam, elabora frame in tempo reale, rileva volti e occhi,
    visualizza overlay e informazioni diagnostiche.
    """
    cap = cv2.VideoCapture(0)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, _ = frame.shape

        results = face_mesh.process(frame_rgb)

        face_detected = False
        left_eye = None
        right_eye = None

        if results.multi_face_landmarks:
            face_detected = True
            landmarks = results.multi_face_landmarks[0].landmark

            # Estrae centri iride (se presenti)
            left_eye, right_eye = get_eye_centers(landmarks, w, h)

            if left_eye:
                cv2.circle(frame, left_eye, 6, (0, 0, 255), -1)
            if right_eye:
                cv2.circle(frame, right_eye, 6, (0, 0, 255), -1)

        # Calcola il target finale e lo disegna
        target, eyes_detected = calculate_target_point(left_eye, right_eye, w, h)
        cv2.circle(frame, target, 9, (0, 0, 255), -1)

        # Info
        info = f"face: {face_detected} | eyes: {eyes_detected} | target: {target}"
        cv2.putText(frame, info, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75,
                    (255, 255, 255), 2)

        # Finestra di visualizzazione
        cv2.imshow("Face Tracking Test (Q to quit)", frame)

        # Quit with Q
        if cv2.waitKey(1) & 0xFF in (ord('q'), ord('Q')):
            break
    # Libera le risorse
    cap.release()
    cv2.destroyAllWindows()


# --------------------------------------
#   ENTRYPOINT
# --------------------------------------
if __name__ == "__main__":
    main()
