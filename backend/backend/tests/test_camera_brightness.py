"""
Test e dimostrazione del calcolo della luminosità della camera.

Questo script testa la funzione di calcolo luminosità aprendo la webcam,
catturando frame in tempo reale e calcolando la luminosità media.
Mostra il valore sia in console che visivamente sul frame.

Utilizzo: python test_camera_brightness.py
Premere Q per uscire.

Dipendenze: cv2, numpy
"""

import cv2
import numpy as np

# --------------------------------------
#   CALCOLO LUMINOSITÀ
#   Converte il frame in scala di grigi e calcola la luminosità media normalizzata da 0 a 100.
#   Gestisce tre intervalli per fornire un valore coerente anche in condizioni estreme di luce molto bassa o molto alta.
# --------------------------------------
def get_brightness(frame):
    """
    Calcola la luminosità del frame con mappatura non lineare.

    Converte il frame in scala di grigi e applica una mappatura non lineare
    per gestire meglio le condizioni estreme di luminosità:
    - 0-30: mappato a 0
    - 31-100: mappato linearmente a 0-50
    - 101-170: mappato linearmente a 51-100
    - 171+: mappato a 100

    Args:
        frame: Frame BGR da analizzare

    Returns:
        int: Luminosità normalizzata (0-100)
    """
    # Converti in scala di grigi
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Calcola la luminosità media
    m = float(gray.mean())
    if m <= 30:
        return 0
    if m >= 170:
        return 100
    if m <= 100:
        # m in [30,100] -> [0,50]
        val = (m - 30) / (100 - 30) * 50
    else:
        # m in (100,170] -> (50,100]
        val = 50 + (m - 100) / (170 - 100) * 50
    return int(round(val))


# --------------------------------------
#   MAIN
#   Apre la webcam, legge i frame in tempo reale, calcola la luminosità
#   e la mostra sia sul terminale sia sulla finestra con un indicatore
#   visivo semplice. Permette di uscire premendo Q.
# --------------------------------------
def main():
    """
    Funzione principale per test interattivo della luminosità.

    Apre la webcam, cattura frame in tempo reale, calcola e visualizza
    la luminosità sia numericamente che con overlay sul video.
    """
    # Apertura webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ ERRORE: impossibile aprire la webcam.")
        return

    print("✅ Webcam aperta. Premi Q per uscire.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌ Frame non letto.")
            break

        # Calcolo luminosità
        brightness = get_brightness(frame)

        print(f"Luminosità: {brightness:.2f}", end="\r")

        # Copia frame per visualizzazione
        disp = frame.copy()

        # Disegna indicatore luminosità
        cv2.putText(
            disp,
            f"Brightness: {brightness:.2f}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0) if brightness > 50 else (0, 0, 255),
            2
        )

        # Finestra di visualizzazione
        cv2.imshow("Test Camera (Q to quit)", disp)

        # Premi Q per uscire
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    # Libera le risorse
    cap.release()
    cv2.destroyAllWindows()


# --------------------------------------
#   ENTRYPOINT
# --------------------------------------
if __name__ == "__main__":
    main()
