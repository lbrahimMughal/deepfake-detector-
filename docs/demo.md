# Demonstration assets and procedure

Run `uv run python scripts/prepare_demo.py`. The small demo files are tracked in `data/demo/`. Generated analysis output, uploaded media and the model checkpoint stay gitignored.

## Downloaded portrait

`data/demo/astronaut.png` is the Eileen Collins portrait from scikit-image v0.19.3.
The [scikit-image documentation](https://scikit-image.org/docs/0.24.x/api/skimage.data.html#skimage.data.astronaut)
identifies NASA as its origin and states that the image is in the public domain.
It is a face-inference smoke test, not a forensic ground-truth certification.

- [Pinned image URL](https://raw.githubusercontent.com/scikit-image/scikit-image/v0.19.3/skimage/data/astronaut.png).
- SHA-256: `88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5`.
- Source attribution: NASA, Eileen Collins portrait; distributed through scikit-image.

## Generated test cases

- `multiple_faces.png`: two copies of the public-domain portrait side by side, for
  independent face handling; not a known deepfake or an accuracy test.
- `no_face.png`: a programmatically created solid white image.
- `small_face.png`: the portrait resized to 128 square pixels, for small-face rejection.
- `corrupt.png`: intentionally invalid bytes, for clean error handling.

The script uses no private, copyrighted face dataset and downloads no manipulated media.
Use the commands in README to inspect outcomes, crops and JSON metadata.

## MP4 controls

`uv run python scripts/prepare_video_demo.py` produces `portrait_control.mp4`, a
three-second, 10 FPS H.264 MP4 of the authentic test portrait. It tests decoding,
sampling, timestamps, inference and aggregation. It is not a known manipulated clip.
FFmpeg output bytes may vary by build.

## Known AI-edited fixtures in this workspace

`data/demo/ai_edited_portrait.png` was generated on 2026-10-04 using the built-in
imagegen tool from the public-domain NASA portrait. The requested edit changes facial
identity to an entirely fictional adult woman and adds a visible AI-EDITED DEMO label.
The tool also regenerated surrounding pixels: do not claim an exact face-only mask
or a conventional face-swap benchmark. This is a known AI facial edit by creation
provenance, not by its detector score. SHA-256:
`2e123b5c2c373f5a0a03c0c5af76b989e9827cb1a2003e109a2ef673f722491d`.

The source photograph is public domain; the derivative was generated for this project,
without downloading a third-party private/copyrighted deepfake dataset. Generated
output remains subject to the image tool provider's applicable terms; no separate
dataset license or independent image copyright status is asserted. Demo media are
used only as local test inputs, and uploaded user media is never sent to that image-generation tool.

Generation prompt used with the built-in tool:

> Create one clearly labeled educational test asset for a local facial manipulation detection prototype. Edit target: attached public-domain NASA Eileen Collins portrait. Preserve the astronaut suit, body, hairstyle, background, original camera framing and lighting. Alter only facial identity: replace the face with a plausible entirely fictional adult woman's face, changing eyes, nose and mouth shapes, keeping realistic skin texture and believable seamless blending. This is a known AI facial edit for functional pipeline testing, not a real event. Add small readable text 'AI-EDITED DEMO' in lower-right background, away from the face. Photorealistic square portrait, single clear frontal face, minimum 512x512. No logos or extra people. Save as image asset; no comparison collage.

`ai_edited_static.mp4` is an explicitly static three-second MP4 derived from this image:

```powershell
uv run python scripts/prepare_video_demo.py --image data/demo/ai_edited_portrait.png --output data/demo/ai_edited_static.mp4
uv run python detect_image.py data/demo/ai_edited_portrait.png
uv run python detect_video.py data/demo/ai_edited_static.mp4
```

It tests the video workflow on edited facial pixels, not temporal deepfake detection
accuracy. The edited image and video receive low scores with this checkpoint. That
observed limitation is retained, not hidden by altering scores or selecting only
successful predictions. Related original/edit/static-video examples are not independent
benchmark samples and must not be split across training/validation/test sets.

The optional edited fixtures already exist in this workspace. A clean checkout can
recreate an educational fixture using the documented prompt or use a permission-cleared,
known edited portrait at `data/demo/ai_edited_portrait.png`, then encode the MP4 above.
Record its actual source, permission, editing process and hash. Never infer its label
from the detector. An arbitrary generation does not reproduce the exact listed hash.

## Browser procedure

Start the services as described in [setup](setup.md) and open http://127.0.0.1:3000. Analyze the included
portrait, then the AI-edited demo. Switch to Video and analyze the control or edited
clip. Inspect all sampled frames and click timestamps to seek the player. Review
coverage and each face score. Export PDF and JSON; verify their input/model hashes.
Upload `no_face.png`, `small_face.png` and `corrupt.png` to exercise inconclusive and
error states. Reload/restart the API and inspect History to confirm persistence.
