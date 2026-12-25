import pytest
from app.evaluation import classification_metrics


def test_metrics_confusion_counts_and_auc_with_ties():
    values = classification_metrics([0, 0, 1, 1], [0.1, 0.6, 0.6, 0.9], 0.5)
    assert values["precision"] == pytest.approx(2 / 3)
    assert values["recall"] == 1
    assert values["false_positive_rate"] == 0.5
    assert values["roc_auc"] == 0.875
    assert values["true_positives"] == 2


def test_metrics_undefined_outputs_remain_null():
    assert classification_metrics([], [], 0.5)["roc_auc"] is None
    values = classification_metrics([0, 0], [0.1, 0.2], 0.5)
    assert values["precision"] is None
    assert values["recall"] is None
    assert values["false_positive_rate"] == 0
    assert values["roc_auc"] is None


@pytest.mark.parametrize(
    "labels,scores,threshold",
    [([1], [], 0.5), ([2], [0.1], 0.5), ([1], [float("nan")], 0.5), ([1], [0.1], 2)],
)
def test_metrics_reject_invalid_data(labels, scores, threshold):
    with pytest.raises(ValueError):
        classification_metrics(labels, scores, threshold)


@pytest.mark.integration
def test_evaluation_runs_actual_model_excludes_multiple_faces_and_rejects_duplicates(
    tmp_path, portrait
):
    import importlib.util
    import shutil

    from app.config import ROOT, Settings
    from PIL import Image

    specification = importlib.util.spec_from_file_location("evaluate", ROOT / "scripts/evaluate.py")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    # Labels here only exercise metric plumbing; generated composite is not a benchmark deepfake.
    (tmp_path / "real").mkdir()
    (tmp_path / "fake").mkdir()
    shutil.copyfile(portrait, tmp_path / "real/portrait.png")
    with Image.open(portrait) as image:
        composite = Image.new("RGB", (image.width * 2, image.height))
        composite.paste(image, (0, 0))
        composite.paste(image, (image.width, 0))
        composite.save(tmp_path / "fake/composite.png")
    result = module.evaluate(tmp_path, Settings(), 0.5)
    assert result["metrics"]["coverage"] == 0.5
    assert result["metrics"]["roc_auc"] is None
    assert result["predictions"][1]["status"] == "excluded_multiple_faces"
    assert result["predictions"][0]["raw_logit"] is not None
    shutil.copyfile(portrait, tmp_path / "fake/duplicate.png")
    with pytest.raises(ValueError, match="Duplicate image bytes"):
        module.evaluate(tmp_path, Settings(), 0.5)
