import hashlib
from pathlib import Path

import pytest
from app.config import ROOT, Settings
from app.errors import AnalysisError
from app.media import read_image, sha256_file
from PIL import Image


def test_repository_root_and_defaults():
    assert (ROOT / "pyproject.toml").is_file()
    assert Settings().model_path == ROOT / "models" / "best_model.pt"


@pytest.mark.parametrize("extension,mode", [("png", "RGB"), ("jpg", "RGB"), ("png", "L")])
def test_decode_preserves_input_and_rgb(tmp_path, settings, extension, mode):
    path = tmp_path / f"image.{extension}"
    Image.new(mode, (48, 64)).save(path)
    original = path.read_bytes()
    image, returned = read_image(path, settings)
    assert image.mode == "RGB"
    assert image.size == (48, 64)
    assert returned == original == path.read_bytes()
    assert sha256_file(path) == hashlib.sha256(original).hexdigest()


def test_hash_known_bytes(tmp_path):
    path = tmp_path / "bytes"
    path.write_bytes(b"abc")
    assert sha256_file(path) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.parametrize("filename", ["input.mp4", "input.gif", "input.exe"])
def test_unsupported_input(filename, settings):
    with pytest.raises(AnalysisError, match="Unsupported"):
        read_image(Path(filename), settings)


def test_missing_input(settings):
    with pytest.raises(AnalysisError, match="does not exist"):
        read_image(Path("nonexistent.png"), settings)


def test_corrupt_input(tmp_path, settings):
    path = tmp_path / "broken.png"
    path.write_bytes(b"not an image")
    with pytest.raises(AnalysisError, match="Cannot decode"):
        read_image(path, settings)


def test_extension_mismatch(tmp_path, settings):
    path = tmp_path / "mismatch.png"
    Image.new("RGB", (64, 64)).save(path, format="JPEG")
    with pytest.raises(AnalysisError, match="do not match"):
        read_image(path, settings)


def test_size_limit(tmp_path, settings):
    path = tmp_path / "large.png"
    path.write_bytes(b"x" * 2048)
    settings.max_image_mb = 0.001
    with pytest.raises(AnalysisError, match="MB limit"):
        read_image(path, settings)


@pytest.mark.parametrize("limit", ["max_image_dimension", "max_image_pixels"])
def test_dimension_and_pixel_limits(tmp_path, settings, limit):
    path = tmp_path / "large.png"
    Image.new("RGB", (128, 128)).save(path)
    setattr(settings, limit, 64 if limit == "max_image_dimension" else 4096)
    with pytest.raises(AnalysisError, match="limit"):
        read_image(path, settings)


def test_exif_orientation(tmp_path, settings):
    path = tmp_path / "rotated.jpg"
    image = Image.new("RGB", (48, 64))
    exif = image.getexif()
    exif[274] = 6
    image.save(path, exif=exif)
    decoded, original = read_image(path, settings)
    assert decoded.size == (64, 48)
    assert original == path.read_bytes()


def test_animated_png_rejected(tmp_path, settings):
    path = tmp_path / "animation.png"
    Image.new("RGB", (64, 64), "red").save(
        path, save_all=True, append_images=[Image.new("RGB", (64, 64), "blue")], duration=100
    )
    with pytest.raises(AnalysisError, match="Animated"):
        read_image(path, settings)
