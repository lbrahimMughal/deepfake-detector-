import importlib.metadata
from pathlib import Path
from typing import Any

import cv2
import facenet_pytorch
import numpy as np
import torch
from facenet_pytorch import MTCNN
from PIL import Image

from app.config import Settings
from app.errors import AnalysisError
from app.inference.preprocessing import training_crop_to_image
from app.media import sha256_file


class FaceDetector:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.detector = MTCNN(
            image_size=224,
            margin=20,
            keep_all=True,
            post_process=True,
            device=settings.device,
        )

    def metadata(self) -> dict[str, Any]:
        package_dir = Path(facenet_pytorch.__file__).parent
        return {
            "name": "MTCNN",
            "package": "facenet-pytorch",
            "version": importlib.metadata.version("facenet-pytorch"),
            "weights_sha256": {
                name: sha256_file(package_dir / "data" / f"{name}.pt")
                for name in ("pnet", "rnet", "onet")
            },
            "image_size": 224,
            "margin": 20,
            "min_face_size": 20,
            "thresholds": [0.6, 0.7, 0.7],
            "factor": 0.709,
            "post_process": True,
            "alignment": "none; bounding-box crop only",
        }

    def detect(self, image: Image.Image) -> list[dict[str, Any]]:
        try:
            with torch.inference_mode():
                boxes, probabilities, landmarks = self.detector.detect(image, landmarks=True)
        except (RuntimeError, ValueError, IndexError) as exc:
            raise AnalysisError(f"Face detection failed: {exc}") from exc
        if boxes is None:
            return []
        results = []
        # Deterministic descending confidence, then position; IDs are local to this image.
        order = sorted(range(len(boxes)), key=lambda i: (-float(probabilities[i]), *boxes[i]))
        accepted = 0
        for face_id, index in enumerate(order, start=1):
            box = np.asarray(boxes[index], dtype=float)
            confidence = float(probabilities[index])
            if not np.isfinite(box).all() or not np.isfinite(confidence):
                raise AnalysisError("Face detector returned non-finite coordinates or confidence.")
            x1, y1, x2, y2 = box.tolist()
            clipped = [max(0.0, x1), max(0.0, y1), min(image.width, x2), min(image.height, y2)]
            width, height = clipped[2] - clipped[0], clipped[3] - clipped[1]
            face: dict[str, Any] = {
                "face_id": face_id,
                "bbox": dict(zip(("x1", "y1", "x2", "y2"), clipped, strict=True)),
                "detector_bbox": box.tolist(),
                "detector_confidence": confidence,
                "landmarks": np.asarray(landmarks[index], dtype=float).tolist(),
                "status": "rejected",
                "reason": None,
                "crop": None,
                "quality": {"width_pixels": width, "height_pixels": height},
            }
            if width <= 0 or height <= 0:
                face["reason"] = "invalid_crop"
            elif confidence < self.settings.min_face_confidence:
                face["reason"] = "low_detector_confidence"
            elif min(width, height) < self.settings.min_face_pixels:
                face["reason"] = "face_too_small"
            elif accepted >= self.settings.max_faces:
                face["reason"] = "max_faces_limit"
            else:
                try:
                    with torch.inference_mode():
                        tensor = self.detector.extract(image, np.asarray([box]), save_path=None)
                    crop = training_crop_to_image(tensor[0])
                    region = image.crop(tuple(clipped)).convert("L")
                    blur = float(cv2.Laplacian(np.asarray(region), cv2.CV_64F).var())
                    face["quality"]["blur_variance"] = blur
                    if blur < self.settings.min_blur_variance:
                        face["reason"] = "blur_below_configured_limit"
                    else:
                        face.update(status="usable", crop=crop)
                        accepted += 1
                except (ValueError, RuntimeError, IndexError, AnalysisError) as exc:
                    face["reason"] = f"crop_failed: {exc}"
            results.append(face)
        return results
