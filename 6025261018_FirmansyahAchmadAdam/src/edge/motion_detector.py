
# Deteksi gerak sederhana berbasis perbedaan frame
import cv2
import numpy as np

class MotionDetector:
    def __init__(self, threshold=15.0):
        self.prev = None
        self.threshold = threshold

    def changed(self, frame_gray):
        if self.prev is None:
            self.prev = frame_gray
            return True  # kirim frame pertama

        diff = cv2.absdiff(self.prev, frame_gray)
        self.prev = frame_gray
        score = np.mean(diff)
        return score > self.threshold
