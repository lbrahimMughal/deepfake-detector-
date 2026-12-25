import argparse
import subprocess
from pathlib import Path

import imageio_ffmpeg
from app.config import ROOT

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Encode a 3-second static-image MP4 smoke test.")
    parser.add_argument("--image", type=Path, default=ROOT / "data/demo/astronaut.png")
    parser.add_argument("--output", type=Path, default=ROOT / "data/demo/portrait_control.mp4")
    arguments = parser.parse_args()
    image = arguments.image
    if not image.is_file():
        raise SystemExit("Run python scripts/prepare_demo.py first.")
    output = arguments.output
    output.parent.mkdir(parents=True, exist_ok=True)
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
            str(image),
            "-t",
            "3",
            "-r",
            "10",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            str(output),
        ],
        check=True,
        timeout=30,
    )
    print(f"Prepared actual MP4: {output}")
    print("Static-image smoke test. Manipulation provenance must come from the source image.")
