import threading
import time

import cv2
import numpy as np

targets = [
    ("MSMF", 0, cv2.CAP_MSMF),
    ("ANY+1400", 1400, cv2.CAP_ANY),
]


def open_timed(index, backend, timeout=8.0):
    holder = {}

    def _open():
        holder["cap"] = cv2.VideoCapture(index, backend)

    t = threading.Thread(target=_open, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        print("  open timed out")
        return None
    return holder.get("cap")


for label, index, backend in targets:
    print("TRY", label)
    cap = open_timed(index, backend)
    if cap is None or not cap.isOpened():
        print("  not opened")
        if cap is not None:
            cap.release()
        continue
    print("  opened", cap.get(3), cap.get(4))
    frame = None
    t0 = time.time()
    while time.time() - t0 < 3.0:
        ok, fr = cap.read()
        if ok and fr is not None:
            gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
            mean = float(np.mean(gray))
            black = float(np.mean(gray < 22))
            print("  frame", fr.shape, "mean", round(mean, 1), "black", round(black, 2))
            if black < 0.88 and mean > 12:
                frame = fr
                break
        time.sleep(0.05)
    cap.release()
    if frame is not None:
        cv2.imwrite("data/cam_probe/fullhd.jpg", frame)
        print("  SAVED")
        break
    print("  no real frame")
