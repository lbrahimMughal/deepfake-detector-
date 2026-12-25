# Phase 4 video inference

```text
uv run python scripts/prepare_video_demo.py
uv run python detect_video.py data/demo/portrait_control.mp4
```

The demo is a genuine three-second H.264 MP4 made from the public-domain NASA portrait.
It tests decoding, frame sampling and actual classification; it is **not a labeled
manipulated video** and provides no accuracy estimate.

FFmpeg comes from the `imageio-ffmpeg` package. It validates an actual video stream
and supplies container duration. OpenCV's FFmpeg backend supplies frame metadata and
decodes selected frames. Only MP4 with an initial `ftyp` box is accepted. Duration,
upload bytes, dimensions and planned sample count are bounded by settings.

Sampling selects frame indices `0, step, 2*step, ...`, with
`step = max(1, round(nominal_fps / VIDEO_SAMPLE_FPS))`. Classification is not run on
every frame by default. Default sample rate is approximately one per second; fractional
nominal frame rates and variable frame-rate clips may produce uneven temporal spacing.
Decoder timestamps are retained; if unavailable, an explicitly marked estimate uses
frame index divided by nominal FPS. This is not reliable identity tracking.

Each sampled frame retains its number, timestamp, thumbnail, status and separate
detected/rejected face records with their crops, bounding boxes, logits and scores.
Decode and detector failures remain as unusable frames in the denominator. A model
loading/inference failure stops the analysis, with no fabricated replacement score.
Face IDs reset within each frame; no identity continuity is asserted.

## Explicit aggregation

`inference/aggregation.py` is independently tested. Each usable frame's review score
is the **maximum** analyzed face score in that frame. This selects the strongest model
indication for frame review, not a combined score for one person. Every underlying face
score remains available. Across usable frame maxima, retain median, maximum, P90
(NumPy's linear interpolation), and fraction at or above `REVIEW_THRESHOLD`.

`REVIEW_THRESHOLD=0.5` is an uncalibrated review flag, not a calibrated forensic cutoff.
The top ten scored timestamps are retained with an explicit threshold-exceedance flag.
Usable-frame coverage is usable sampled frames divided by all sampled frames. Null
scores remain null when no usable faces exist. No person-level/video authenticity
probability is produced. Low coverage can make apparently low scores inconclusive.

Configuration: `MAX_VIDEO_MB`, `MAX_VIDEO_SECONDS`, `VIDEO_SAMPLE_FPS`,
`MAX_VIDEO_SAMPLES`, `REVIEW_THRESHOLD`, plus image/frame quality limits.
Asynchronous API jobs and the video interface follow in Phases 5 and 6.
