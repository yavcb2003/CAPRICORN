import time

import cv2
import numpy as np

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
print("opened", cap.isOpened())
if cap.isOpened():
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    cap.set(cv2.CAP_PROP_FOURCC, fourcc)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    print("size", cap.get(3), cap.get(4))
    t0 = time.time()
    saved = False
    while time.time() - t0 < 3.5:
        ok, fr = cap.read()
        if not ok or fr is None:
            time.sleep(0.05)
            continue
        gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        mean = float(np.mean(gray))
        black = float(np.mean(gray < 22))
        print("frame", fr.shape, "mean", round(mean, 1), "black", round(black, 2))
        if black < 0.88 and mean > 12:
            cv2.imwrite("data/cam_probe/fullhd.jpg", fr)
            print("SAVED")
            saved = True
            break
    if not saved:
        print("no real frame")
    cap.release()
