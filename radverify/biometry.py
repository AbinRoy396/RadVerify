"""Measure annotated anatomy in original image coordinates."""
from math import hypot, isfinite, pi, sqrt

import cv2
import numpy as np


PARAMETERS = ("BPD", "HC", "AC", "FL")


class BiometryExtractor:
    def measure(self, image, pixel_to_mm=None, *, masks=None, landmarks=None):
        """Use explicit isotropic or (x, y) spacing and anatomically identified evidence."""
        spacing = np.asarray(pixel_to_mm, dtype=float)
        if spacing.ndim == 0:
            spacing = np.repeat(spacing, 2)
        calibrated = spacing.shape == (2,) and np.isfinite(spacing).all() and (spacing > 0).all()
        measurements = {
            parameter: {
                "value": None,
                "unit": "mm",
                "status": "unverifiable",
                "reason": "missing_calibration" if not calibrated else "missing_anatomical_evidence",
                "confidence": None,
            }
            for parameter in PARAMETERS
        }
        if not calibrated:
            return measurements

        for parameter, structure in (("HC", "head"), ("AC", "abdomen")):
            mask = (masks or {}).get(structure)
            if mask is None or mask.shape != image.shape[:2]:
                continue
            contours, _ = cv2.findContours(
                (mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
            )
            if len(contours) != 1 or len(contours[0]) < 5:
                continue
            contour = contours[0].reshape(-1, 2)
            height, width = mask.shape
            if ((contour <= 0) | (contour >= [width - 1, height - 1])).any():
                continue
            _, diameters, _ = cv2.fitEllipse((contour * spacing).astype(np.float32))
            a, b = (diameter / 2 for diameter in diameters)
            if min(a, b) <= 0 or not all(map(isfinite, (a, b))):
                continue
            h = ((a - b) / (a + b)) ** 2
            circumference = pi * (a + b) * (1 + 3 * h / (10 + sqrt(4 - 3 * h)))
            measurements[parameter] = self._result(circumference, "mask_ellipse")

        for parameter in ("BPD", "FL"):
            points = np.asarray((landmarks or {}).get(parameter), dtype=float)
            height, width = image.shape[:2]
            if points.shape != (2, 2) or not np.isfinite(points).all():
                continue
            if ((points < 0) | (points >= [width, height])).any():
                continue
            length = hypot(*((points[1] - points[0]) * spacing))
            if isfinite(length) and length > 0:
                measurements[parameter] = self._result(length, "landmark_distance")
        return measurements

    @staticmethod
    def _result(value, method):
        return {"value": round(value, 2), "unit": "mm", "status": "measured",
                "confidence": None, "method": method}


def get_biometry_extractor():
    return BiometryExtractor()
