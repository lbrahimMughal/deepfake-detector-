# Selected pretrained model

## Provenance and license

- Publisher: Honi Arora (`honi05`).
- Model: EfficientNet-B4 with a binary facial-manipulation classification head.
- [Published model/checkpoint](https://huggingface.co/honi05/deepfake-detection).
- [Architecture and training source](https://github.com/Honi05/DeepFakeDetector).
- Published training dataset: Celeb-DF v2, a facial deepfake video dataset. This is
  publisher-reported provenance; training data and split integrity were not audited.
- Model/checkpoint license: MIT as declared in the model card; no separate checkpoint
  license is supplied. The code repository also carries MIT, copyright Honi Arora.
  The source notice is retained in [licenses/Honi05-MIT.txt](licenses/Honi05-MIT.txt).
  Dataset licenses/permissions are separate from the code and checkpoint declaration.

Chosen because it has an accessible checkpoint, published compatible architecture,
facial-deepfake training provenance, modest local storage, and demonstrated CPU inference.
No published accuracy statistic is adopted as this prototype's performance.

## Pinned identities

```text
Repository: honi05/deepfake-detection
Model revision: a64cf6f9e166fb166db322b6729a6b5788ec80b2
Filename: best_model.pt
Size: 72,790,421 bytes
SHA-256: c5ee7e80ee76709c5553171dd70d2b6ca74f31abf42f862532fbf37fead3f700
Source commit: d3d1585073033042da21c4b9cbb23a2a3bee9f60
Preprocessing: celebdf-upstream-jpeg-v1
```

[Exact checkpoint download](https://huggingface.co/honi05/deepfake-detection/resolve/a64cf6f9e166fb166db322b6729a6b5788ec80b2/best_model.pt).
Published identity is taken from the Hugging Face repository file metadata and checked
against the downloaded bytes. The loader refuses every other hash, uses
`torch.load(..., weights_only=True)` and strictly loads every state-dictionary key.
The architecture is initially constructed without ImageNet weights, then fully replaced
by the verified checkpoint. There is no inference path using random initialization.

## Classifier and output

The architecture mirrors the pinned [source model](https://github.com/Honi05/DeepFakeDetector/blob/d3d1585073033042da21c4b9cbb23a2a3bee9f60/src/model.py):
EfficientNet-B4 features, global pooling, dropout 0.4, a 1792-to-256 linear layer,
ReLU, dropout 0.2, and a 256-to-1 linear layer. Evaluation mode disables dropout.
It produces one raw logit; sigmoid maps it to a score in [0, 1]. Higher scores
correspond to the publisher's manipulated class. No probability calibration is
demonstrated, so the application calls this a **manipulation score**, not a probability.
No classification thresholds or authenticity labels are applied in Phase 1.

## Exact preprocessing

The model-card quick example omits details present in the pinned
[training crop pipeline](https://github.com/Honi05/DeepFakeDetector/blob/d3d1585073033042da21c4b9cbb23a2a3bee9f60/src/data_pipeline.py)
and [dataset normalization](https://github.com/Honi05/DeepFakeDetector/blob/d3d1585073033042da21c4b9cbb23a2a3bee9f60/src/dataset.py).
This implementation deliberately follows that training path:

1. Decode and convert to RGB; apply EXIF orientation to the decoded image only.
2. MTCNN detects bounding boxes; extract each face with output size 224 and margin 20.
   The margin uses MTCNN's proportional formula, not a literal 20 source-image pixels.
   Extraction uses MTCNN/PIL bilinear resizing. There is no landmark-based rotation.
3. MTCNN standardizes crops with `(pixels - 127.5) / 128`.
4. Upstream reconstructs with `(crop + 1) / 2 * 255`, clips and casts to uint8.
   This differs slightly from the exact inverse; reproduce it instead of silently fixing it.
5. Round-trip through Pillow JPEG with default quality 75 and default subsampling,
   matching the upstream training crop files; decode back to RGB.
6. Convert to float32 CHW, divide by 255, then normalize with mean
   `[0.485, 0.456, 0.406]` and standard deviation `[0.229, 0.224, 0.225]`.
7. Add batch dimension: `[1, 3, 224, 224]`; perform inference in evaluation mode.

Saved PNG crops contain the pixels actually supplied to the normalization step.
The runtime skips a second lossy JPEG write. EXIF handling, per-face quality gates and
multiple-face analysis are explicit prototype additions. RGB is required, never BGR.

## Face detector

[facenet-pytorch](https://github.com/timesler/facenet-pytorch) 2.5.3 provides pretrained
MTCNN PNet/RNet/ONet weights inside its package. MIT license; no distinct weight license
is identified. Each result records the hashes of those three weight files. No facial
recognition/identity embedding model is used. Detected landmarks are retained but are
not interpreted as manipulated-pixel localization.

## Limits

The dataset family is narrower than arbitrary modern manipulations. False positives,
missed faces, compression effects and demographic/domain shifts are possible. Training
crop provenance, publisher-reported performance and arbitrary-media accuracy have not
been independently verified. See [limitations.md](limitations.md).
