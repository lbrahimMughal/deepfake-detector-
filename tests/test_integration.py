import hashlib
import json

import pytest
import torch
from app.config import MODEL_SHA256
from app.inference.analyzer import Analyzer
from PIL import Image

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def analyzer(tmp_path_factory):
    from app.config import Settings

    return Analyzer(Settings(output_dir=tmp_path_factory.mktemp("actual-inference")))


def test_real_checkpoint_face_inference_and_artifacts(analyzer, portrait):
    original = portrait.read_bytes()
    result = analyzer.analyze_image(portrait)
    assert result.status == "completed"
    assert result.coverage["analyzed_faces"] >= 1
    assert result.model["checkpoint_sha256"] == MODEL_SHA256
    assert result.input["sha256"] == hashlib.sha256(original).hexdigest()
    face = next(face for face in result.faces if face.status == "completed")
    assert 0 <= face.manipulation_score <= 1
    assert torch.isfinite(torch.tensor(face.raw_logit))
    assert face.manipulation_score == pytest.approx(
        torch.sigmoid(torch.tensor(face.raw_logit)).item(), abs=1e-7
    )
    directory = analyzer.settings.output_dir / result.id
    assert (directory / "original.png").read_bytes() == original == portrait.read_bytes()
    assert (directory / face.crop_artifact).is_file()
    persisted = json.loads((directory / "analysis.json").read_text(encoding="utf-8"))
    assert persisted["model"]["checkpoint_sha256"] == MODEL_SHA256
    assert persisted["faces"][0]["raw_logit"] == face.raw_logit
    repeated = analyzer.analyze_image(portrait, save=False)
    assert repeated.faces[0].raw_logit == pytest.approx(face.raw_logit, abs=1e-6)


def test_no_face_never_calls_classifier(tmp_path):
    from app.config import Settings

    path = tmp_path / "blank.png"
    Image.new("RGB", (256, 256), "white").save(path)
    analyzer = Analyzer(Settings(model_path=tmp_path / "missing.pt", output_dir=tmp_path / "jobs"))
    result = analyzer.analyze_image(path)
    assert result.status == "no_face"
    assert result.faces == []
    assert result.model is None
    assert analyzer._runner is None


def test_multiple_faces_have_independent_results(analyzer, portrait, tmp_path):
    path = tmp_path / "multiple.png"
    with Image.open(portrait) as image:
        canvas = Image.new("RGB", (image.width * 2, image.height))
        canvas.paste(image, (0, 0))
        canvas.paste(image, (image.width, 0))
        canvas.save(path)
    result = analyzer.analyze_image(path, save=False)
    completed = [face for face in result.faces if face.status == "completed"]
    assert len(completed) == 2
    assert len({face.face_id for face in completed}) == 2
    assert completed[0].bbox != completed[1].bbox
    assert all(face.raw_logit is not None for face in completed)


def test_insufficient_quality_keeps_rejected_faces(portrait, tmp_path):
    from app.config import Settings

    analyzer = Analyzer(Settings(min_face_pixels=512, model_path=tmp_path / "missing.pt"))
    result = analyzer.analyze_image(portrait, save=False)
    assert result.status == "insufficient_quality"
    assert result.coverage["detected_faces"] >= 1
    assert result.coverage["analyzed_faces"] == 0
    assert all(face.reason == "face_too_small" for face in result.faces)
    assert all(face.manipulation_score is None for face in result.faces)


def test_face_limit_keeps_unanalyzed_detections(portrait, tmp_path):
    from app.config import Settings

    path = tmp_path / "two.png"
    with Image.open(portrait) as image:
        canvas = Image.new("RGB", (1024, 512))
        canvas.paste(image, (0, 0))
        canvas.paste(image, (512, 0))
        canvas.save(path)
    result = Analyzer(Settings(max_faces=1)).analyze_image(path, save=False)
    assert result.coverage["detected_faces"] == 2
    assert result.coverage["analyzed_faces"] == 1
    rejected = [face for face in result.faces if face.status == "rejected"]
    assert rejected[0].reason == "max_faces_limit"
    assert rejected[0].manipulation_score is None
