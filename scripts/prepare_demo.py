"""Download a documented public-domain portrait and create deterministic test cases."""

import urllib.request

from app.config import ROOT
from app.media import sha256_file
from PIL import Image

DEMO_URL = (
    "https://raw.githubusercontent.com/scikit-image/scikit-image/v0.19.3/skimage/data/astronaut.png"
)
DEMO_SHA256 = "88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5"


def main() -> None:
    directory = ROOT / "data" / "demo"
    directory.mkdir(parents=True, exist_ok=True)
    portrait = directory / "astronaut.png"
    if not portrait.is_file() or sha256_file(portrait) != DEMO_SHA256:
        temporary = directory / "astronaut.download"
        try:
            with urllib.request.urlopen(DEMO_URL, timeout=60) as source:
                temporary.write_bytes(source.read())
            if sha256_file(temporary) != DEMO_SHA256:
                raise ValueError("Demo image SHA-256 mismatch.")
            temporary.replace(portrait)
        finally:
            temporary.unlink(missing_ok=True)
    Image.new("RGB", (256, 256), "white").save(directory / "no_face.png")
    with Image.open(portrait) as image:
        multiple = Image.new("RGB", (1024, 512), "white")
        multiple.paste(image, (0, 0))
        multiple.paste(image, (512, 0))
        multiple.save(directory / "multiple_faces.png")
        image.resize((128, 128), Image.Resampling.BILINEAR).save(directory / "small_face.png")
    (directory / "corrupt.png").write_bytes(b"invalid PNG data")
    print(f"Prepared: {directory}")
    print("Derived images test detection and errors; they are not labeled deepfake examples.")


if __name__ == "__main__":
    main()
