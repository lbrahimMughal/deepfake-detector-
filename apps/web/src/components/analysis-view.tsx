"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeftIcon,
  ArrowDownIcon,
  WarningCircleIcon,
} from "@phosphor-icons/react";
import {
  Analysis,
  API,
  Job,
  NOTICE,
  artifact,
  request,
  statusLabel,
} from "@/lib/api";
import { VideoReview } from "@/components/video-review";

export function AnalysisView({ id }: { id: string }) {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(0);
  const [job, setJob] = useState<Job | null>(null);
  const [reportBusy, setReportBusy] = useState(false);
  const [reportError, setReportError] = useState("");
  const [retry, setRetry] = useState(0);

  async function downloadReport() {
    setReportBusy(true);
    setReportError("");
    try {
      await request(`/api/v1/analysis/${encodeURIComponent(id)}/report`, {
        method: "POST",
      });
      const response = await fetch(
        `${API}/api/v1/analysis/${encodeURIComponent(id)}/report`,
      );
      if (!response.ok) throw new Error("Could not download report.");
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `analysis-${id}.pdf`;
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (error) {
      setReportError(
        error instanceof Error ? error.message : "Report export failed.",
      );
    } finally {
      setReportBusy(false);
    }
  }
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const result = await request<Analysis>(
          `/api/v1/analysis/${encodeURIComponent(id)}`,
        );
        if (!active) return;
        setAnalysis(result);
        setError("");
        if (
          result.input.media_type === "video" &&
          ["pending", "processing"].includes(result.status)
        ) {
          const progress = await request<Job>(
            `/api/v1/jobs/${encodeURIComponent(id)}`,
          );
          if (!active) return;
          setJob(progress);
        }
        if (["pending", "processing"].includes(result.status))
          timer = setTimeout(load, 1500);
      } catch (error) {
        if (active) {
          setError(
            error instanceof Error ? error.message : "Could not load analysis.",
          );
          timer = setTimeout(load, 3000);
        }
      }
    }
    void load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id, retry]);
  if (error && !analysis)
    return (
      <div className="panel message-panel">
        <h1>Analysis unavailable</h1>
        <p role="alert">{error}</p>
        <button
          className="button secondary"
          onClick={() => {
            setError("");
            setRetry((value) => value + 1);
          }}
        >
          Retry connection
        </button>
        <Link className="button primary" href="/">
          New analysis
        </Link>
      </div>
    );
  if (!analysis)
    return (
      <p className="loading" role="status">
        Loading saved analysis…
      </p>
    );
  const faces = analysis.faces || [];
  const face = faces[selected];
  const status = statusLabel(analysis.status);
  const coverage = analysis.coverage;
  return (
    <>
      <Link className="back-link" href="/">
        <ArrowLeftIcon /> New analysis
      </Link>
      <div className="result-heading">
        <div>
          <span className="eyebrow">ANALYSIS RECORD</span>
          <h1>{analysis.input.filename}</h1>
          <span
            className={`badge ${analysis.status === "completed" ? "success" : "neutral"}`}
          >
            {status}
          </span>
        </div>
        <div className="result-actions">
          {analysis.faces && (
            <button
              className="button primary"
              disabled={reportBusy}
              onClick={downloadReport}
            >
              <ArrowDownIcon />
              {reportBusy ? "Generating PDF…" : "Download PDF report"}
            </button>
          )}
          <a
            className="button secondary"
            href={artifact(id, analysis.input.original_artifact)}
            download
          >
            <ArrowDownIcon /> Original
          </a>
          {analysis.faces && (
            <a
              className="button secondary"
              href={artifact(id, "analysis.json")}
              download
            >
              <ArrowDownIcon /> Analysis JSON
            </a>
          )}
        </div>
      </div>
      {analysis.error && (
        <div className="error-message" role="alert">
          <WarningCircleIcon />
          {analysis.error.message}
        </div>
      )}
      {reportError && (
        <p role="alert" className="error-message">
          {reportError}
        </p>
      )}
      {error && (
        <p className="error-message" role="alert">
          {error} Retrying connection; showing the last retrieved result.
        </p>
      )}
      {["pending", "processing"].includes(analysis.status) && (
        <div className="panel job-progress" role="status">
          <strong>{job?.stage.replaceAll("_", " ") || status}</strong>
          {job && (
            <>
              <p>
                {job.processed_frames} of {job.total_frames} sampled frames
                processed.
              </p>
              <progress
                value={job.processed_frames}
                max={Math.max(job.total_frames, 1)}
              />
            </>
          )}
        </div>
      )}
      {analysis.input.media_type === "video" ? (
        <VideoReview analysis={analysis} />
      ) : (
        <>
          <section className="metrics" aria-label="Analysis summary">
            <div>
              <span>Faces detected</span>
              <strong>{coverage?.detected_faces ?? "—"}</strong>
            </div>
            <div>
              <span>Faces analyzed</span>
              <strong>{coverage?.analyzed_faces ?? "—"}</strong>
            </div>
            <div>
              <span>Detection coverage</span>
              <strong>
                {coverage
                  ? `${Math.round(coverage.analyzed_face_fraction * 100)}%`
                  : "—"}
              </strong>
            </div>
            <div>
              <span>Processing time</span>
              <strong>
                {analysis.processing_time_ms
                  ? `${(analysis.processing_time_ms / 1000).toFixed(2)} s`
                  : "—"}
              </strong>
            </div>
          </section>
          <section className="result-layout">
            <div className="panel">
              <div className="panel-heading">
                <h2>Original media</h2>
                <span className="muted">Detection box only</span>
              </div>
              <div className="media-stage">
                <div className="image-canvas">
                  <img
                    src={artifact(id, analysis.input.original_artifact)}
                    alt="Original analyzed media"
                  />
                  {face && analysis.input.width && analysis.input.height && (
                    <div
                      aria-label={`Face ${face.face_id} detection bounding box`}
                      className="face-box"
                      style={{
                        left: `${(face.bbox.x1 / analysis.input.width) * 100}%`,
                        top: `${(face.bbox.y1 / analysis.input.height) * 100}%`,
                        width: `${((face.bbox.x2 - face.bbox.x1) / analysis.input.width) * 100}%`,
                        height: `${((face.bbox.y2 - face.bbox.y1) / analysis.input.height) * 100}%`,
                      }}
                    />
                  )}
                </div>
              </div>
              <p className="panel-caption">
                Box locates a detected face. It does not identify manipulated
                pixels.
              </p>
            </div>
            <div className="panel">
              <div className="panel-heading">
                <h2>Face results</h2>
                <span className="mono muted">{faces.length} DETECTED</span>
              </div>
              {!faces.length && (
                <div className="empty-view small">
                  <WarningCircleIcon size={34} />
                  <h3>{status}</h3>
                  <p>
                    No classifier score available. Try a clearer portrait when
                    analysis is inconclusive.
                  </p>
                </div>
              )}
              <div className="face-results">
                {faces.map((item, index) => (
                  <button
                    className={`face-result ${selected === index ? "selected" : ""}`}
                    key={item.face_id}
                    onClick={() => setSelected(index)}
                  >
                    {item.crop_artifact ? (
                      <img
                        src={artifact(id, item.crop_artifact)}
                        alt={`Classifier crop for face ${item.face_id}`}
                      />
                    ) : (
                      <div className="no-crop">No crop</div>
                    )}
                    <div>
                      <span className="face-name">Face {item.face_id}</span>
                      {item.manipulation_score !== null ? (
                        <>
                          <strong className="score">
                            {item.manipulation_score.toFixed(4)}
                          </strong>
                          <small>Manipulation score · uncalibrated</small>
                        </>
                      ) : (
                        <>
                          <strong className="rejection-label">
                            Not analyzed
                          </strong>
                          <small>{item.reason?.replaceAll("_", " ")}</small>
                        </>
                      )}
                    </div>
                  </button>
                ))}
              </div>
              {face && (
                <div className="face-details">
                  <h3>Face {face.face_id} details</h3>
                  <dl>
                    <div>
                      <dt>Detector confidence</dt>
                      <dd>{face.detector_confidence.toFixed(4)}</dd>
                    </div>
                    <div>
                      <dt>Raw logit</dt>
                      <dd>{face.raw_logit?.toFixed(6) ?? "Not analyzed"}</dd>
                    </div>
                    <div>
                      <dt>Face dimensions</dt>
                      <dd>
                        {Math.round(face.quality.width_pixels)} ×{" "}
                        {Math.round(face.quality.height_pixels)} px
                      </dd>
                    </div>
                  </dl>
                </div>
              )}
            </div>
          </section>
        </>
      )}
      <div className="notice">
        <WarningCircleIcon size={22} />
        <p>{analysis.notice || NOTICE}</p>
      </div>
      <details className="technical-details">
        <summary>Technical details and reproducibility</summary>
        <dl>
          <div>
            <dt>Analysis ID</dt>
            <dd>{analysis.id}</dd>
          </div>
          <div>
            <dt>Input SHA-256</dt>
            <dd>{analysis.input.sha256}</dd>
          </div>
          <div>
            <dt>Model</dt>
            <dd>
              {analysis.model?.name ||
                analysis.model?.repository ||
                "Classifier not run"}
            </dd>
          </div>
          <div>
            <dt>Checkpoint SHA-256</dt>
            <dd>
              {analysis.model?.checkpoint_sha256 || "No completed inference"}
            </dd>
          </div>
          <div>
            <dt>Created</dt>
            <dd>{new Date(analysis.created_at).toLocaleString()}</dd>
          </div>
          <div>
            <dt>Preprocessing</dt>
            <dd>
              <pre>{JSON.stringify(analysis.preprocessing, null, 2)}</pre>
            </dd>
          </div>
        </dl>
      </details>
    </>
  );
}
