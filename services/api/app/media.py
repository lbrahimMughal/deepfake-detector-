import hashlib
import io
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings
from app.errors import AnalysisError


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_image(path: Path, settings: Settings) -> tuple[Image.Image, bytes]:
    if path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise AnalysisError("Unsupported input. Use JPG, JPEG or PNG.")
    if not path.is_file():
        raise AnalysisError(f"Image file does not exist: {path}")
    limit = int(settings.max_image_mb * 1024 * 1024)
    try:
        with path.open("rb") as source:
            original = source.read(limit + 1)
        if len(original) > limit:
            raise AnalysisError(f"Image exceeds {settings.max_image_mb:g} MB limit.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(original)) as image:
                expected = "PNG" if path.suffix.lower() == ".png" else "JPEG"
                if image.format != expected:
                    raise AnalysisError("File contents do not match the image extension.")
                if getattr(image, "n_frames", 1) != 1:
                    raise AnalysisError(
                        "Animated images are unsupported. Use a single-frame image."
                    )
                width, height = image.size
                if max(width, height) > settings.max_image_dimension:
                    raise AnalysisError("Image exceeds configured dimension limit.")
                if width * height > settings.max_image_pixels:
                    raise AnalysisError("Image exceeds configured pixel limit.")
                image.load()
                # EXIF changes decoded coordinates only; original bytes remain untouched.
                return ImageOps.exif_transpose(image).convert("RGB"), original
    except AnalysisError:
        raise
    except (
        OSError,
        UnidentifiedImageError,
        ValueError,
        Image.DecompressionBombWarning,
        Image.DecompressionBombError,
    ) as exc:
        raise AnalysisError(f"Cannot decode image: {exc}") from exc
