import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, LongTable, Paragraph, SimpleDocTemplate, Spacer

from app.config import Settings
from app.database import Database
from app.media import sha256_file
from app.schemas import AnalysisResult
from app.services.analysis_service import ServiceError

LIMITATIONS = (
    "This report contains the output of a machine-learning detection model. Model scores "
    "should not be interpreted as proof that media is authentic or manipulated. Performance "
    "may vary with compression, image quality, unseen manipulation techniques, face detection "
    "quality and other conditions. Sigmoid scores are uncalibrated. Detection boxes locate "
    "faces, not edited pixels. Audio is not analyzed. Face IDs are frame-local; identity "
    "tracking is not implemented. High frame scores are review priorities, not findings."
)


def build_report(record: AnalysisResult, target: Path, artifact_directory: Path) -> None:
    """Build a paginated report from stored real outputs; never re-run or invent inference."""
    styles = getSampleStyleSheet()
    text_style = ParagraphStyle(
        "Record", parent=styles["BodyText"], fontSize=8, leading=11, wordWrap="CJK", spaceAfter=4
    )
    story = []

    def paragraph(value):
        # ASCII JSON escapes preserve non-Latin filenames using portable PDF fonts.
        text = (
            value
            if isinstance(value, str) and value.isascii()
            else json.dumps(value, ensure_ascii=True)
        )
        return Paragraph(escape(text), text_style)

    def section(title, values):
        story.append(Paragraph(title, styles["Heading2"]))
        rows = [
            [paragraph(str(key)), paragraph(json.dumps(value, ensure_ascii=True))]
            for key, value in values.items()
        ]
        table = LongTable(rows, colWidths=[43 * mm, 127 * mm], hAlign="LEFT")
        table.setStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#eaeaea")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
        story.append(table)

    story.append(Paragraph("Deepfake Media Analysis Report", styles["Title"]))
    story.append(paragraph(record.notice))
    section(
        "Analysis identity",
        {
            "Analysis ID": record.id,
            "Status": record.status,
            "Created UTC": record.created_at,
            "Completed UTC": record.completed_at,
            "Application version": record.application_version,
            "Processing time ms": record.processing_time_ms,
        },
    )
    section("Input media", record.input)
    section("Model / checkpoint", record.model or {"Inference": "Classifier was not run."})
    section("Coverage", record.coverage)
    if record.aggregation:
        section("Video aggregation", record.aggregation)
        section(
            "Highest-scoring timestamps",
            {str(item["frame_id"]): item for item in record.highest_scoring_frames},
        )

    story.append(Paragraph("Per-face and per-frame results", styles["Heading2"]))
    columns = [
        "Frame / time ms",
        "Face / state",
        "Score",
        "Raw logit",
        "Detection / bbox / quality",
    ]
    rows = [[paragraph(value) for value in columns]]

    def face_row(label, face):
        return [
            paragraph(label),
            paragraph(f"{face.face_id}: {face.status} {face.reason or ''}"),
            paragraph(str(face.manipulation_score)),
            paragraph(str(face.raw_logit)),
            paragraph(
                json.dumps(
                    {
                        "confidence": face.detector_confidence,
                        "bbox": face.bbox,
                        "quality": face.quality,
                        "crop": face.crop_artifact,
                        "inference_time_ms": face.inference_time_ms,
                    },
                    ensure_ascii=True,
                )
            ),
        ]

    for face in record.faces:
        rows.append(face_row("Image", face))
    for frame in record.frames:
        clock = "estimated" if frame.timestamp_estimated else "decoder"
        label = f"{frame.frame_number} / {frame.timestamp_ms:.3f} {clock}"
        rows.append(
            [
                paragraph(label),
                paragraph(frame.status),
                paragraph(str(frame.frame_score)),
                paragraph("Frame maximum"),
                paragraph(frame.error or "No identity tracking"),
            ]
        )
        rows.extend(face_row(label, face) for face in frame.faces)
    if len(rows) == 1:
        story.append(paragraph("No analyzable faces; no classifier score available."))
    else:
        table = LongTable(
            rows, colWidths=[30 * mm, 27 * mm, 23 * mm, 23 * mm, 67 * mm], repeatRows=1
        )
        table.setStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f7f6f3")),
                ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ]
        )
        story.append(table)

    if record.frames:
        story.append(Paragraph("Selected highest-scoring frames", styles["Heading2"]))
        for priority in record.highest_scoring_frames[:3]:
            frame = next(item for item in record.frames if item.frame_id == priority["frame_id"])
            if not frame.image_artifact:
                continue
            path = (artifact_directory / frame.image_artifact).resolve()
            if not path.is_relative_to(artifact_directory.resolve()) or not path.is_file():
                continue
            story.append(
                paragraph(
                    f"Frame {frame.frame_number}; timestamp {frame.timestamp_ms:.3f} ms; "
                    f"score {frame.frame_score}"
                )
            )
            picture = Image(str(path))
            scale = min(150 * mm / picture.imageWidth, 65 * mm / picture.imageHeight)
            picture.drawWidth, picture.drawHeight = (
                picture.imageWidth * scale,
                picture.imageHeight * scale,
            )
            story.extend([picture, Spacer(1, 4 * mm)])

    for title, values in [
        ("Face detector", record.detector),
        ("Preprocessing", record.preprocessing),
        ("Analysis configuration", record.configuration),
        ("Software versions", record.software),
    ]:
        section(title, values)
    story.append(Paragraph("Limitations", styles["Heading2"]))
    story.append(paragraph(LIMITATIONS))

    def footer(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(20 * mm, 12 * mm, "Model output for human review - not forensic proof")
        canvas.drawRightString(190 * mm, 12 * mm, f"Page {document.page}")

    SimpleDocTemplate(
        str(target),
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title="Deepfake Media Analysis Report",
        author="Deepfake Media Analyzer",
    ).build(story, onFirstPage=footer, onLaterPages=footer)


class ReportService:
    def __init__(self, settings: Settings, database: Database):
        self.settings, self.database = settings, database
        self.lock = Lock()

    def path(self, identifier: str) -> Path:
        root = self.settings.report_dir.resolve()
        target = (root / f"{identifier}.pdf").resolve()
        if not target.is_relative_to(root):
            raise ServiceError(404, "report_not_found", "Report does not exist.")
        return target

    def generate(self, identifier: str) -> dict:
        with self.lock:
            record = self.database.get(identifier)
            if record is None:
                raise ServiceError(404, "analysis_not_found", "Analysis does not exist.")
            if not isinstance(record, AnalysisResult):
                raise ServiceError(
                    409, "report_unavailable", "Reports require a finished analysis."
                )
            target = self.path(identifier)
            digest = hashlib.sha256(record.model_dump_json().encode()).hexdigest()
            metadata = self.database.get_report(identifier)
            if (
                metadata
                and metadata["analysis_sha256"] == digest
                and target.is_file()
                and sha256_file(target) == metadata["sha256"]
            ):
                return metadata
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.parent / f"{identifier}-{uuid4().hex}.tmp"
            try:
                build_report(record, temporary, self.settings.output_dir / identifier)
                temporary.replace(target)
                self.database.save_report(
                    identifier, datetime.now(UTC).isoformat(), sha256_file(target), digest
                )
            finally:
                temporary.unlink(missing_ok=True)
            return self.database.get_report(identifier)

    def download(self, identifier: str) -> Path:
        metadata = self.database.get_report(identifier)
        path = self.path(identifier)
        if not metadata or not path.is_file():
            raise ServiceError(404, "report_not_found", "Generate the report first.")
        if sha256_file(path) != metadata["sha256"]:
            raise ServiceError(409, "report_changed", "Stored report changed. Generate it again.")
        return path
