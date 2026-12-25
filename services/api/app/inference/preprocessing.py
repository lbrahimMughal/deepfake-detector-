import io

import numpy as np
import torch
from PIL import Image
from torchvision import transforms

from app.errors import AnalysisError

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
NORMALIZE = transforms.Compose([transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


def training_crop_to_image(crop: torch.Tensor) -> Image.Image:
    """Reproduce upstream data_pipeline.py encoding and JPEG training storage.

    MTCNN standardizes with (pixel - 127.5) / 128. Upstream reconstructs with
    (crop + 1) * 127.5, NOT the exact inverse. Preserve that transform deliberately.
    Upstream then writes JPEG with Pillow defaults (quality 75, default subsampling).
    """
    if tuple(crop.shape) != (3, INPUT_SIZE, INPUT_SIZE) or not torch.isfinite(crop).all():
        raise AnalysisError("Invalid MTCNN face crop.")
    pixels = (crop.detach().cpu().permute(1, 2, 0).numpy() + 1) / 2 * 255
    pixels = pixels.clip(0, 255).astype(np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels, "RGB").save(buffer, format="JPEG", quality=75)
    buffer.seek(0)
    with Image.open(buffer) as decoded:
        return decoded.convert("RGB")


def preprocess_face(image: Image.Image) -> torch.Tensor:
    if image.mode != "RGB" or image.size != (INPUT_SIZE, INPUT_SIZE):
        raise AnalysisError("Classifier requires a 224 x 224 RGB training-compatible crop.")
    return NORMALIZE(image).unsqueeze(0)
