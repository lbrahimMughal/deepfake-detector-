# Limitations and responsible interpretation

- Scope is facial visual manipulation. Audio and general generated landscape/object detection are unsupported.
- Uncalibrated sigmoid scores are model indications, not probabilities or proof. High or low scores cannot establish authenticity, manipulation, identity, intent or edited pixels.
- No representative labeled-dataset accuracy evaluation has been performed. The included known AI edit receives a low score, illustrating an observed limitation. Tiny controls and software pass counts are not performance claims.
- Small, blurred, occluded, profile or compressed faces can be missed or rejected. No-face/insufficient-quality outcomes remain inconclusive. Detector confidence concerns a face proposal, not deepfake certainty.
- Coverage counts analyzed detections or usable sampled frames; it does not measure every visible face, every source video frame or edited pixels. Rejected detections and failed samples remain visible.
- Model crops include margins; boxes locate detected faces. Landmarks are retained without geometric alignment. Reliable identity tracking is not implemented; video face IDs are frame-local.
- Video statistics operate over explicitly documented per-frame maximum face scores, preserving every person's independent result. This aggregation is an engineering review strategy, not a calibrated forensic test.
- Sampling uses rounded nominal FPS intervals. Variable-frame-rate sampling may be uneven; decoder timestamps are preferred and estimates are marked. Compression, video metadata inaccuracies and decoder behavior can affect sampling.
- The publisher's Celeb-DF v2 training provenance/performance has not been independently audited. Domain shift, unseen manipulation families and demographic differences can degrade results.
- The exact upstream uint8 reconstruction and JPEG round-trip are reproduced for checkpoint compatibility, not endorsed as optimal preprocessing.
- Only CPU inference has been exercised here. CUDA and cross-platform bitwise determinism are unverified.
- Redis/RQ is real. The Windows SimpleWorker workaround lacks per-job process isolation and periodic execution heartbeat. Hard interruption/timeouts may require polling reconciliation and re-upload. Restart the worker after code changes; see jobs.md.
- Run one API process. Image inference is serialized and synchronous; video work uses a separate worker. This is not a public multi-user service.
- Media, crops and reports persist until manually removed. No authentication, encryption, automatic retention, signed reports or forensic chain-of-custody guarantee exists. Temporary upload staging is cleaned.
- Hashes establish byte integrity relative to stored records, not authenticity. PDF export summarizes stored model results without upgrading their evidential strength.

