import io

import numpy as np
import pytest
import torch
from app.config import Settings
from app.errors import AnalysisError
from app.inference.face_detector import FaceDetector
from app.inference.model import ModelRunner
from app.inference.preprocessing import MEAN, STD, preprocess_face, training_crop_to_image
from PIL import Image
from pydantic import ValidationError


def test_normalization_and_channel_order():
    image = Image.new("RGB", (224, 224), (255, 128, 0))
    tensor = preprocess_face(image)
    expected = torch.tensor(
        [(v / 255 - m) / s for v, m, s in zip((255, 128, 0), MEAN, STD, strict=True)]
    )
    assert tuple(tensor.shape) == (1, 3, 224, 224)
    assert tensor.dtype == torch.float32
    torch.testing.assert_close(tensor[0, :, 0, 0], expected)


def test_crop_encoding_matches_upstream_and_jpeg():
    pixels = np.zeros((224, 224, 3), dtype=np.float32)
    pixels[:, :112] = [16, 80, 255]
    standardized = torch.from_numpy((pixels - 127.5) / 128).permute(2, 0, 1)
    reconstructed = (standardized.permute(1, 2, 0).numpy() + 1) / 2 * 255
    expected_image = Image.fromarray(reconstructed.clip(0, 255).astype(np.uint8))
    buffer = io.BytesIO()
    expected_image.save(buffer, format="JPEG")
    buffer.seek(0)
    with Image.open(buffer) as expected:
        np.testing.assert_array_equal(
            np.asarray(training_crop_to_image(standardized)), np.asarray(expected.convert("RGB"))
        )


@pytest.mark.parametrize("mode,size", [("L", (224, 224)), ("RGB", (64, 64))])
def test_bad_classifier_image(mode, size):
    with pytest.raises(AnalysisError, match="224 x 224 RGB"):
        preprocess_face(Image.new(mode, size))


def test_invalid_crop():
    with pytest.raises(AnalysisError, match="Invalid MTCNN"):
        training_crop_to_image(torch.zeros(3, 24, 24))
    with pytest.raises(AnalysisError, match="Invalid MTCNN"):
        training_crop_to_image(torch.full((3, 224, 224), float("nan")))


def test_missing_checkpoint(tmp_path):
    with pytest.raises(AnalysisError, match="Checkpoint missing"):
        ModelRunner(tmp_path / "missing.pt")


def test_corrupt_checkpoint_rejected_before_deserialization(tmp_path):
    path = tmp_path / "bad.pt"
    path.write_bytes(b"not pretrained weights")
    with pytest.raises(AnalysisError, match="SHA-256 mismatch"):
        ModelRunner(path)


def test_detector_failure_is_explicit(monkeypatch, settings):
    detector = FaceDetector(settings)

    def fail(*args, **kwargs):
        raise RuntimeError("detector failure")

    monkeypatch.setattr(detector.detector, "detect", fail)
    with pytest.raises(AnalysisError, match="Face detection failed: detector failure"):
        detector.detect(Image.new("RGB", (128, 128)))


@pytest.mark.parametrize(
    "field,value",
    [("max_faces", 0), ("min_face_confidence", 2), ("device", "mps"), ("max_image_mb", -1)],
)
def test_invalid_configuration(field, value):
    with pytest.raises(ValidationError):
        Settings(**{field: value})
