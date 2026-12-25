import hashlib
import math
import subprocess

import imageio_ffmpeg
import pytest
from app.config import Settings
from app.errors import AnalysisError
from app.inference.aggregation import aggregate_scores
from app.inference.analyzer import Analyzer
from app.video import video_metadata


@pytest.fixture(scope="session")
def control_video(tmp_path_factory, portrait):
    output = tmp_path_factory.mktemp("mp4") / "control.mp4"
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-y",
            "-nostdin",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-i",
            str(portrait),
            "-t",
            "3",
            "-r",
            "10",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(output),
        ],
        check=True,
        timeout=30,
    )
    return output


def test_aggregation_coverage_percentile_and_threshold():
    result = aggregate_scores([0.1, None, 0.5, 0.9], threshold=0.5)
    assert result["sampled_frames"] == 4
    assert result["usable_frames"] == 3
    assert result["usable_frame_fraction"] == 0.75
    assert result["median"] == 0.5
    assert result["maximum"] == 0.9
    assert result["p90"] == pytest.approx(0.82)
    assert result["fraction_exceeding_threshold"] == pytest.approx(2 / 3)


@pytest.mark.parametrize("scores", [[], [None, None]])
def test_aggregation_no_scores_remains_inconclusive(scores):
    result = aggregate_scores(scores)
    assert result["median"] is None
    assert result["p90"] is None
    assert result["fraction_exceeding_threshold"] is None
    assert result["usable_frame_fraction"] == 0


@pytest.mark.parametrize("score", [math.nan, math.inf, -0.1, 1.1])
def test_aggregation_rejects_invalid_values(score):
    with pytest.raises(ValueError):
        aggregate_scores([score])


def test_bad_video_container(tmp_path, settings):
    path = tmp_path / "invalid.mp4"
    path.write_bytes(b"not MP4")
    with pytest.raises(AnalysisError, match="signature"):
        video_metadata(path, settings)


def test_video_upload_size_limit(tmp_path, settings):
    path = tmp_path / "oversized.mp4"
    path.write_bytes(b"x" * 4096)
    settings.max_video_mb = 0.001
    with pytest.raises(AnalysisError, match="size limit"):
        video_metadata(path, settings)


@pytest.mark.integration
def test_real_video_sampling_timestamps_face_scores_and_artifacts(control_video, settings):
    result = Analyzer(settings).analyze_video(control_video)
    assert result.status == "completed"
    assert len(result.frames) == 3
    assert [frame.frame_number for frame in result.frames] == [0, 10, 20]
    assert [frame.timestamp_ms for frame in result.frames] == pytest.approx([0, 1000, 2000])
    assert all(frame.usable for frame in result.frames)
    assert all(face.raw_logit is not None for frame in result.frames for face in frame.faces)
    assert result.coverage["sampled_frames"] == 3
    assert result.aggregation["usable_frames"] == 3
    assert result.input["sha256"] == hashlib.sha256(control_video.read_bytes()).hexdigest()
    directory = settings.output_dir / result.id
    assert (directory / "original.mp4").read_bytes() == control_video.read_bytes()
    assert all((directory / frame.image_artifact).is_file() for frame in result.frames)
    assert all(
        (directory / face.crop_artifact).is_file()
        for frame in result.frames
        for face in frame.faces
    )
    assert result.highest_scoring_frames
    assert "not implemented" in result.preprocessing["identity_tracking"]


@pytest.mark.integration
def test_video_quality_rejections_are_retained(control_video, settings):
    settings.min_face_pixels = 512
    settings.model_path = settings.output_dir / "missing.pt"
    result = Analyzer(settings).analyze_video(control_video, save=False)
    assert result.status == "insufficient_quality"
    assert len(result.frames) == 3
    assert all(frame.faces for frame in result.frames)
    assert all(frame.frame_score is None for frame in result.frames)
    assert result.aggregation["usable_frames"] == 0
    assert result.model is None


@pytest.mark.integration
def test_video_duration_and_sampling_limits(control_video):
    with pytest.raises(AnalysisError, match="duration"):
        video_metadata(control_video, Settings(max_video_seconds=1))
    with pytest.raises(AnalysisError, match="MAX_VIDEO_SAMPLES"):
        video_metadata(control_video, Settings(max_video_samples=1))
