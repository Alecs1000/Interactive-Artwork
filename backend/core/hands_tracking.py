"""
core/hands_tracking.py

Modulo utility per il rilevamento e l'analisi dei gesti delle mani.
Importabile da altri moduli (main.py, test_hand_tracking.py, ecc).

Contiene le funzioni core di MediaPipe per:
- Distanza euclidea tra landmark
- Rilevamento dito esteso/piegato
- Rilevamento pugno, mano aperta, applauso
- Calcolo movimento medio
"""

import math


# ------------------------------------
#   DISTANZA EUCLIDEA
#   Calcola la distanza 2D tra due landmark (punti) di MediaPipe.
#   Usata per tutte le comparazioni geometriche: dito esteso, mani vicine, movimento.
# ------------------------------------
def dist(a, b):
    """Distanza euclidea tra due punti landmark."""
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)


# ------------------------------------
#   RILEVAMENTO DITO ESTESO
#   Confronta la distanza del tip (punta) vs pip (articolazione) dal palmo.
#   Se tip è più distante dal palmo del pip (+epsilon), il dito è esteso.
#   Metodo robusto: non dipende da soglia fissa ma dalla geometria relativa.
# ------------------------------------
def finger_is_extended(hand, tip_idx, pip_idx, epsilon=0.01):
    """Stima se un dito è esteso confrontando distanze landmark."""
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
    """Rileva se una mano è chiusa (pugno)."""
    if hand is None:
        return False

    # Indici: thumb(4,2), index(8,6), middle(12,10), ring(16,14), pinky(20,18)
    finger_pairs = [(4, 2), (8, 6), (12, 10), (16, 14), (20, 18)]

    folded = 0
    for tip_idx, pip_idx in finger_pairs:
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
    """Rileva se una mano è aperta (saluto)."""
    if hand is None:
        return False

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
    """Rileva applauso (mani molto vicine)."""
    if hand_left is None or hand_right is None:
        return False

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
def update_wrist_history(left, right, left_history, right_history):
    """Aggiorna la history dei polsi (coordinate normalizzate) ogni frame."""
    if left is not None:
        lw = (left.landmark[0].x, left.landmark[0].y)
    else:
        lw = None

    if right is not None:
        rw = (right.landmark[0].x, right.landmark[0].y)
    else:
        rw = None

    left_history.append(lw)
    right_history.append(rw)


# ------------------------------------
#   CALCOLO MOVIMENTO MEDIO
#   Itera il buffer di posizioni storiche e calcola la distanza euclidea frame-to-frame.
#   Ignora None (frame senza rilevamento) e ritorna media su tutti i delta validi.
# ------------------------------------
def avg_movement(buffer):
    """Calcola la distanza media tra posizioni consecutive nel buffer (ignora None)."""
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
def hand_is_moving(hand_buffer, move_threshold=0.01):
    """Controlla se una singola mano mostra movimento."""
    return avg_movement(hand_buffer) >= move_threshold
