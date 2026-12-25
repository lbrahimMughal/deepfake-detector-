# PDF reports

Use **Download PDF report** on any finished image/video analysis, including no-face or insufficient-quality outcomes. The backend generates the document from the stored real results without running a second inference. Pending and failed analyses return HTTP 409 because complete results are unavailable.

`POST /api/v1/analysis/{id}/report` generates or verifies an existing report and returns its SHA-256, generation date and source-record hash. `GET` at the same URL downloads the PDF. Reports live in `REPORT_DIR` (default `data/reports`) and their metadata is associated with the analysis in SQLite. Changed PDF bytes are rejected on download; generating again rebuilds them. Report hashes are integrity checks, not signatures or proof of authenticity.

The PDF contains input filename/type/size/hash, timestamps, application/model/checkpoint identities, preprocessing settings, detector settings, configuration, software versions, coverage, every face/frame score and raw face logit, aggregation statistics, top timestamps and up to three highest-scoring frame thumbnails. Rejected or failed sampled frames are retained. Long result tables paginate. Non-Latin strings use JSON Unicode escape notation so metadata remains reproducible with portable built-in PDF fonts. Download the full JSON alongside the human-readable PDF for machine-readable precision.

All user-controlled text is escaped before ReportLab paragraph rendering. Uploaded text cannot inject PDF markup or image URLs. Artifact paths remain within the analysis directory. The PDF does not establish forensic chain of custody and does not certify authenticity, manipulation, identity or edited pixels.

```powershell
uv run pytest tests/test_reports.py --run-integration -q
```
