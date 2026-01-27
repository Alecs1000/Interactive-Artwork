"""
Test completo e dimostrazione del rilevamento gesti delle mani.

Questo script testa tutte le funzionalità di rilevamento gesti aprendo la webcam,
rilevando mani in tempo reale, calcolando gesti (fist, open hand, waving, clapping),
applicando smoothing temporale e visualizzando risultati con overlay.

Utilizzo: python test_hand_tracking.py
Premere Q per uscire.

Dipendenze: cv2, mediapipe, math, collections
"""

import cv2
import mediapipe as mp
import math
from collections import deque

# --------------------------------------
#   CONFIGURAZIONE HAND TRACKING
# --------------------------------------

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

# --------------------------------------
#   CONFIGURAZIONE SMOOTHING GESTURE
# --------------------------------------

SMOOTHING_FRAMES = 15      # quanti frame considerare per "stabilizzare" un gesto (~0.5 sec a 30fps)
SMOOTHING_THRESHOLD = 0.7  # % minima di frame TRUE per confermare un gesto

# Dizionari che tengono gli ultimi valori di ogni gesto
smooth_buffers = {
    "left_open": deque(maxlen=SMOOTHING_FRAMES),
    "right_open": deque(maxlen=SMOOTHING_FRAMES),
    "left_fist": deque(maxlen=SMOOTHING_FRAMES),
    "right_fist": deque(maxlen=SMOOTHING_FRAMES),
    "clap": deque(maxlen=SMOOTHING_FRAMES),
}

# History buffers per-wrist per-frame (normalized coords) usati per rilevare movimento
WRIST_HISTORY_LEN = SMOOTHING_FRAMES
wrist_history = {
    "left": deque(maxlen=WRIST_HISTORY_LEN),
    "right": deque(maxlen=WRIST_HISTORY_LEN),
}

# movimento minimo medio (in coordinate normalizzate) per considerare le mani in movimento
MOVE_THRESHOLD = 0.01  # Ignora tremolii naturali; richiede movimento evidente

# ------------------------------------
#   SMOOTHING TEMPORALE GESTI
#   Accumula i valori raw (True/False) degli ultimi N frame in un buffer.
#   Se la percentuale di True supera la soglia (70%), il gesto viene confermato.
#   Questo riduce i falsi positivi dovuti a jitter o transizioni rapide.
# ------------------------------------
def smoothed(buffer_name, new_value):
    """
    Applica smoothing temporale a un gesto booleano.

    Args:
        buffer_name: Nome del buffer nel dizionario smooth_buffers
        new_value: Nuovo valore booleano del gesto

    Returns:
        bool: True se il gesto è confermato dallo smoothing
    """
    smooth_buffers[buffer_name].append(new_value)
    values = smooth_buffers[buffer_name]

    # calcola percentuale di True
    if len(values) == 0:
        return False

    true_ratio = sum(values) / len(values)
    return true_ratio >= SMOOTHING_THRESHOLD


# --------------------------------------
#   UTILS
# --------------------------------------

# ------------------------------------
#   DISTANZA EUCLIDEA
#   Calcola la distanza 2D tra due landmark (punti) di MediaPipe.
#   Usata per tutte le comparazioni geometriche: dito esteso, mani vicine, movimento.
# ------------------------------------
def dist(a, b):
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)


# ------------------------------------
#   RILEVAMENTO DITO ESTESO
#   Confronta la distanza del tip (punta) vs pip (articolazione) dal palmo.
#   Se tip è più distante dal palmo del pip (+epsilon), il dito è esteso.
#   Metodo robusto: non dipende da soglia fissa ma dalla geometria relativa.
# ------------------------------------
def finger_is_extended(hand, tip_idx, pip_idx, epsilon=0.01):
        try:
                palm = hand.landmark[0]
                tip = hand.landmark[tip_idx]
                pip = hand.landmark[pip_idx]
        except Exception:
                return False

        return dist(tip, palm) > dist(pip, palm) + epsilon


# ------------------------------------
#   RILEVAMENTO PUGNO
#   Controlla se almeno 4 dita sono piegate (tip più vicino al palmo del pip).
#   Usa la funzione finger_is_extended per ogni dito (thumb, index, middle, ring, pinky).
#   Ritorna True solo se ≥4 dita sono piegate, indicando un pugno vero.
# ------------------------------------
def is_fist(hand):
    # Indici: thumb(4,2), index(8,6), middle(12,10), ring(16,14), pinky(20,18)
    finger_pairs = [(4, 2), (8, 6), (12, 10), (16, 14), (20, 18)]

    folded = 0
    for tip_idx, pip_idx in finger_pairs:
        # se il tip è più vicino al palmo del pip => finger piegato
        try:
            palm = hand.landmark[0]
            tip = hand.landmark[tip_idx]
            pip = hand.landmark[pip_idx]
        except Exception:
            continue

        if dist(tip, palm) < dist(pip, palm):
            folded += 1

    return folded >= 4


# ------------------------------------
#   RILEVAMENTO MANO APERTA
#   Controlla se almeno 4 dita sono estese (tip più distante dal palmo del pip).
#   Usa finger_is_extended per ogni dito della mano.
#   Ritorna True solo se ≥4 dita sono estese, indicando mano aperta (saluto).
# ------------------------------------
def is_open_hand(hand):
    finger_pairs = [(4, 2), (8, 6), (12, 10), (16, 14), (20, 18)]

    extended = 0
    for tip_idx, pip_idx in finger_pairs:
        if finger_is_extended(hand, tip_idx, pip_idx):
            extended += 1

    return extended >= 4


# ------------------------------------
#   RILEVAMENTO APPLAUSO
#   Controlla se i polsi (wrist) delle due mani sono a distanza < 0.25.
#   Usa i polsi anziché le dita per una stima robusta della vicinanza.
#   Soglia 0.25 realistica per applauso naturale su webcam (niente compressione).
# ------------------------------------
def are_hands_clapping(hand_left, hand_right):
    wrist_left = hand_left.landmark[0]
    wrist_right = hand_right.landmark[0]

    # Usa polsi come centro delle mani: più stabile per l'applauso
    return dist(wrist_left, wrist_right) < 0.25


# ------------------------------------
#   AGGIORNAMENTO HISTORY POLSI
#   Registra la posizione (x, y) normalizzata del polso di ogni mano ogni frame.
#   Inserisce None se la mano non è rilevata, mantenendo allineamento temporale.
#   Necessario per calcolare il movimento medio in avg_movement().
# ------------------------------------
def update_wrist_history(left, right):
    if left is not None:
        lw = (left.landmark[0].x, left.landmark[0].y)
    else:
        lw = None

    if right is not None:
        rw = (right.landmark[0].x, right.landmark[0].y)
    else:
        rw = None

    wrist_history["left"].append(lw)
    wrist_history["right"].append(rw)


# ------------------------------------
#   CALCOLO MOVIMENTO MEDIO
#   Itera il buffer di posizioni storiche e calcola la distanza euclidea frame-to-frame.
#   Ignora None (frame senza rilevamento) e ritorna media su tutti i delta validi.
# ------------------------------------
def avg_movement(buffer):
    vals = list(buffer)
    if len(vals) < 2:
        return 0.0

    total = 0.0
    count = 0
    prev = None
    for v in vals:
        if prev is None:
            prev = v
            continue
        if prev is None or v is None:
            prev = v
            continue
        dx = v[0] - prev[0]
        dy = v[1] - prev[1]
        total += math.hypot(dx, dy)
        count += 1
        prev = v

    return (total / count) if count > 0 else 0.0


# ------------------------------------
#   RILEVAMENTO MOVIMENTO MANO
#   Valuta il movimento medio della mano vs MOVE_THRESHOLD (0.01).
#   Ritorna True solo se il movimento è evidente (esclude tremori naturali).
#   Usato per distinguere 'waving' da 'idle' (mano ferma aperta).
# ------------------------------------
def hand_is_moving(hand_buffer):
    return avg_movement(hand_buffer) >= MOVE_THRESHOLD


# --------------------------------------
#   TEST CAMERA INDEX
# --------------------------------------
def test_camera_index(index):
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        return False

    ret, frame = cap.read()
    cap.release()
    return bool(ret and frame is not None)


# ------------------------------------
#   RICERCA CAMERA MIGLIORE
#   Scannerizza indici videocamera da max_indices-1 a 0 (ordine decrescente).
#   Su Mac: DeskView (iPhone) preferibilmente 1-2, webcam nativa 0.
#   Prova ogni indice con test_camera_index() e ritorna il primo che funziona.
# ------------------------------------
def find_best_camera_index(max_indices=3):
    print("🔎 Scanning available cameras...")

    for i in reversed(range(max_indices)):  # 2,1,0...
        if test_camera_index(i):
            print(f"✅ Camera found at index {i}")
            return i
        else:
            print(f"❌ Camera {i} does not work")

    print("❌ No working camera found!")
    return -1


# --------------------------------------
#   MAIN
# --------------------------------------
def main():
    camera_index = find_best_camera_index(3)
    if camera_index == -1:
        return

    cap = cv2.VideoCapture(camera_index)
    print(f"\n🎥 Using camera index: {camera_index}\n")

    hands = mp_hands.Hands(
        max_num_hands=2,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6
    )

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌ Error reading frame.")
            break

        # Alcune webcam (es. MacBook) mostrano il video specchiato.
        # Con cv2.flip il video viene specchiato così la mano che vedi a destra
        # è effettivamente la mano destra anche per MediaPipe.
        frame = cv2.flip(frame, 1)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)

        h, w, _ = frame.shape

        left_present = False
        right_present = False

        hand_left_data = None
        hand_right_data = None

        # -------------------------
        #    RILEVAMENTO MANI
        # -------------------------
        if results.multi_hand_landmarks:
            for hand_landmarks, handedness in zip(
                results.multi_hand_landmarks,
                results.multi_handedness
            ):
                label = handedness.classification[0].label

                if label == "Left":
                    left_present = True
                    hand_left_data = hand_landmarks
                else:
                    right_present = True
                    hand_right_data = hand_landmarks

                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS
                )

        # --------------------------------
        #      RICONOSCIMENTO GESTURE
        # --------------------------------
        # Calcolo raw state per ogni mano (False se mano assente)
        left_fist_raw = is_fist(hand_left_data) if hand_left_data else False
        left_open_raw = is_open_hand(hand_left_data) if hand_left_data else False
        left_moving = hand_is_moving(wrist_history["left"]) if hand_left_data else False

        right_fist_raw = is_fist(hand_right_data) if hand_right_data else False
        right_open_raw = is_open_hand(hand_right_data) if hand_right_data else False
        right_moving = hand_is_moving(wrist_history["right"]) if hand_right_data else False

        # Aggiorna la history dei polsi (necessario per valutare il movimento)
        update_wrist_history(hand_left_data, hand_right_data)

        # Calcolo raw clap solo se entrambe le mani sono visibili e vicine
        clap_raw = are_hands_clapping(hand_left_data, hand_right_data) if (hand_left_data and hand_right_data) else False

        # Applica smoothing: ogni buffer viene aggiornato una volta per frame
        # Nota: waving richiede mano aperta + movimento
        left_fist_sm = smoothed("left_fist", left_fist_raw)
        left_open_sm = smoothed("left_open", left_open_raw and left_moving)
        right_fist_sm = smoothed("right_fist", right_fist_raw)
        right_open_sm = smoothed("right_open", right_open_raw and right_moving)
        clap_sm = smoothed("clap", clap_raw)

        # Determina lo stato finale per ciascuna mano (priorità: fist > open > idle)
        left_state = None
        right_state = None

        if hand_left_data:
            if left_fist_sm:
                left_state = "✊ Left fist!"
            elif left_open_sm:
                left_state = "👋 Left is waving!"
            else:
                left_state = "🤐 Left idle"

        if hand_right_data:
            if right_fist_sm:
                right_state = "✊ Right fist!"
            elif right_open_sm:
                right_state = "👋 Right is waving!"
            else:
                right_state = "🤐 Right idle"

        # Se applauso confermato, mostro solo l'applauso (deve essere simultaneo)
        if clap_sm:
            cv2.putText(frame, "👏 Applause detected!", (10, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        else:
            # Altrimenti mostro i due stati separati (se presenti)
            lines = []
            if left_state is not None:
                lines.append(left_state)
            if right_state is not None:
                lines.append(right_state)

            for i, gesture_text in enumerate(lines):
                cv2.putText(frame, gesture_text, (10, 70 + i * 30),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.75, (0, 255, 0), 2)

        # Stato delle mani
        status = f"Left: {left_present} | Right: {right_present}"
        cv2.putText(frame, status, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (255, 255, 255), 2)

        # Debug: mostra movimento e distanza polsi
        if hand_left_data and hand_right_data:
            wrist_dist = dist(hand_left_data.landmark[0], hand_right_data.landmark[0])
            left_move = avg_movement(wrist_history["left"])
            right_move = avg_movement(wrist_history["right"])
            avg_move = (left_move + right_move) / 2.0
            debug_str = f"dist:{wrist_dist:.3f} move:{avg_move:.5f} clap_raw:{clap_raw}"
            cv2.putText(frame, debug_str, (10, h - 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, (100, 100, 255), 1)

        cv2.imshow("Hand Tracking + Gestures + Smoothing (Q to quit)", frame)

        if cv2.waitKey(1) & 0xFF in (ord('q'), ord('Q')):
            break

    cap.release()
    cv2.destroyAllWindows()


# --------------------------------------
#   ENTRYPOINT
# --------------------------------------
if __name__ == "__main__":
    main()
