# Architecture adapted from Honi Arora's MIT-licensed src/model.py.
# Copyright (c) 2025 Honi Arora. See docs/licenses/Honi05-MIT.txt.
from pathlib import Path
from time import perf_counter

import torch
from torch import nn
from torchvision.models import efficientnet_b4

from app.config import MODEL_SHA256
from app.errors import AnalysisError
from app.media import sha256_file


class DeepfakeClassifier(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        # All weights are replaced by a strictly verified deepfake checkpoint.
        # Avoid the upstream constructor's unnecessary ImageNet download.
        base = efficientnet_b4(weights=None)
        self.features = base.features
        self.avgpool = base.avgpool
        self.classifier = nn.Sequential(
            nn.Dropout(0.4),
            nn.Linear(1792, 256),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(256, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(torch.flatten(self.avgpool(self.features(x)), 1))


class ModelRunner:
    def __init__(self, checkpoint: Path, device: str = "cpu") -> None:
        if not checkpoint.is_file():
            raise AnalysisError(
                "Checkpoint missing. Run: python scripts/download_model.py "
                f"(expected {checkpoint})."
            )
        self.checkpoint_sha256 = sha256_file(checkpoint)
        if self.checkpoint_sha256 != MODEL_SHA256:
            raise AnalysisError("Checkpoint SHA-256 mismatch; refusing incompatible weights.")
        if device == "cuda" and not torch.cuda.is_available():
            raise AnalysisError("CUDA requested but unavailable. Set DEVICE=cpu.")
        self.device = torch.device(device)
        try:
            state = torch.load(checkpoint, map_location="cpu", weights_only=True)
            weights = state.get("model_state_dict", state)
            self.model = DeepfakeClassifier()
            self.model.load_state_dict(weights, strict=True)
            self.model.to(self.device).eval()
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            raise AnalysisError(f"Cannot load pretrained checkpoint: {exc}") from exc

    def predict(self, tensor: torch.Tensor) -> tuple[float, float, float]:
        if tuple(tensor.shape) != (1, 3, 224, 224) or not torch.isfinite(tensor).all():
            raise AnalysisError("Invalid classifier input tensor.")
        if self.device.type == "cuda":
            torch.cuda.synchronize()
        started = perf_counter()
        try:
            with torch.inference_mode():
                output = self.model(tensor.to(self.device))
                raw = output.item()
                score = torch.sigmoid(output).item()
        except (RuntimeError, ValueError) as exc:
            raise AnalysisError(f"Classifier inference failed: {exc}") from exc
        if not torch.isfinite(output).all():
            raise AnalysisError("Classifier produced a non-finite output.")
        if self.device.type == "cuda":
            torch.cuda.synchronize()
        return raw, score, (perf_counter() - started) * 1000
