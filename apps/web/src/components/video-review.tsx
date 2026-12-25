"use client";

import { useRef, useState } from "react";
import { Analysis, Frame, artifact, timestamp } from "@/lib/api";

export function VideoReview({ analysis }: { analysis: Analysis }) {
  const player = useRef<HTMLVideoElement>(null);
  const [frameIndex, setFrameIndex] = useState(0);
  const [faceIndex, setFaceIndex] = useState(0);
  const frames = analysis.frames || [];
  const frame = frames[frameIndex];
  const face = frame?.faces[faceIndex];
  const coverage = analysis.coverage;
  const aggregation = analysis.aggregation;

  function select(next: Frame) {
    setFrameIndex(
      frames.findIndex((frame) => frame.frame_id === next.frame_id),
    );
    setFaceIndex(0);
    if (player.current) player.current.currentTime = next.timestamp_ms / 1000;
  }

  return (
    <>
      <section className="metrics" aria-label="Video coverage">
        <div>
          <span>Sampled frames</span>
          <strong>{coverage?.sampled_frames ?? "—"}</strong>
        </div>
        <div>
          <span>Usable frames</span>
          <strong>{coverage?.usable_frames ?? "—"}</strong>
        </div>
        <div>
          <span>Frame coverage</span>
          <strong>
            {coverage
              ? `${Math.round((coverage.usable_frame_fraction || 0) * 100)}%`
              : "—"}
          </strong>
        </div>
        <div>
          <span>Faces analyzed</span>
          <strong>{coverage?.analyzed_faces ?? "—"}</strong>
        </div>
      </section>
      <section className="panel video-panel">
        <div className="panel-heading">
          <h2>Original video</h2>
          <span className="muted">Audio is not analyzed</span>
        </div>
        <video
          ref={player}
          controls
          preload="metadata"
          src={artifact(analysis.id, analysis.input.original_artifact)}
          aria-label="Original analyzed video"
        />
      </section>
      {aggregation && (
        <>
          <section className="metrics" aria-label="Score statistics">
            <div>
              <span>Median frame score</span>
              <strong>{aggregation.median?.toFixed(4) ?? "Unavailable"}</strong>
            </div>
            <div>
              <span>90th percentile</span>
              <strong>{aggregation.p90?.toFixed(4) ?? "Unavailable"}</strong>
            </div>
            <div>
              <span>Maximum frame score</span>
              <strong>
                {aggregation.maximum?.toFixed(4) ?? "Unavailable"}
              </strong>
            </div>
            <div>
              <span>Usable frames ≥ {aggregation.threshold}</span>
              <strong>
                {aggregation.fraction_exceeding_threshold === null
                  ? "Unavailable"
                  : `${(aggregation.fraction_exceeding_threshold * 100).toFixed(1)}%`}
              </strong>
            </div>
          </section>
          <p className="panel-caption">
            {aggregation.strategy}. Scores are uncalibrated. Face IDs are local
            to each frame; identity tracking is not implemented.
          </p>
        </>
      )}
      {frames.length > 0 && (
        <>
          <section className="panel timeline-panel">
            <div className="panel-heading">
              <h2>Sampled frame timeline</h2>
              <span className="muted">Every sampled frame retained</span>
            </div>
            <div className="frame-timeline" aria-label="Sampled frames">
              {frames.map((item) => (
                <button
                  key={item.frame_id}
                  onClick={() => select(item)}
                  aria-pressed={frame?.frame_id === item.frame_id}
                  className={`timeline-entry ${item.frame_score !== null && item.frame_score >= (aggregation?.threshold ?? 0.5) ? "elevated" : ""}`}
                >
                  {item.image_artifact && (
                    <img
                      src={artifact(analysis.id, item.image_artifact)}
                      alt={`Sampled frame ${item.frame_id}`}
                      loading="lazy"
                    />
                  )}
                  <strong>{timestamp(item.timestamp_ms)}</strong>
                  <span>
                    {item.frame_score?.toFixed(4) ??
                      item.status.replaceAll("_", " ")}
                  </span>
                </button>
              ))}
            </div>
          </section>
          <section className="panel top-frames">
            <div className="panel-heading">
              <h2>Highest-scoring timestamps</h2>
              <span className="muted">Review priorities, not proof</span>
            </div>
            <div className="timestamp-list">
              {(analysis.highest_scoring_frames || []).map((item) => (
                <button
                  className="button secondary"
                  key={item.frame_id}
                  onClick={() => {
                    const target = frames.find(
                      (frame) => frame.frame_id === item.frame_id,
                    );
                    if (target) select(target);
                  }}
                >
                  {timestamp(item.timestamp_ms)} · {item.score.toFixed(4)}{" "}
                  {item.exceeds_threshold ? "· above threshold" : ""}
                </button>
              ))}
              {!analysis.highest_scoring_frames?.length && (
                <p>No usable frame scores available.</p>
              )}
            </div>
          </section>
        </>
      )}
      {frame && (
        <section className="result-layout">
          <div className="panel">
            <div className="panel-heading">
              <h2>
                Frame {frame.frame_id} · {timestamp(frame.timestamp_ms)}
              </h2>
              <span className="muted">
                {frame.timestamp_estimated
                  ? "Estimated timestamp"
                  : "Decoder timestamp"}
              </span>
            </div>
            <div className="media-stage">
              <div className="image-canvas">
                {frame.image_artifact ? (
                  <img
                    src={artifact(analysis.id, frame.image_artifact)}
                    alt={`Original sampled frame ${frame.frame_id}`}
                  />
                ) : (
                  <p>Frame could not be decoded.</p>
                )}
                {face && analysis.input.width && analysis.input.height && (
                  <div
                    className="face-box"
                    aria-label={`Face ${face.face_id} detection bounding box`}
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
              Source frame {frame.frame_number}. Detection box locates a face;
              it does not identify manipulated pixels. {frame.error}
            </p>
          </div>
          <div className="panel">
            <div className="panel-heading">
              <h2>Faces in selected frame</h2>
              <span className="muted">{frame.faces.length} detected</span>
            </div>
            <div className="face-results">
              {frame.faces.map((item, index) => (
                <button
                  key={item.face_id}
                  className={`face-result ${index === faceIndex ? "selected" : ""}`}
                  onClick={() => setFaceIndex(index)}
                >
                  {item.crop_artifact ? (
                    <img
                      src={artifact(analysis.id, item.crop_artifact)}
                      alt={`Frame ${frame.frame_id} face ${item.face_id} classifier crop`}
                    />
                  ) : (
                    <div className="no-crop">No crop</div>
                  )}
                  <div>
                    <span className="face-name">Face {item.face_id}</span>
                    <strong className="score">
                      {item.manipulation_score?.toFixed(4) ?? "Not analyzed"}
                    </strong>
                    <small>
                      {item.reason?.replaceAll("_", " ") ||
                        "Manipulation score · uncalibrated"}
                    </small>
                  </div>
                </button>
              ))}
              {!frame.faces.length && (
                <p className="panel-caption">
                  No face score: {frame.status.replaceAll("_", " ")}.
                </p>
              )}
            </div>
            {face && (
              <div className="face-details">
                <h3>Face {face.face_id} details</h3>
                <dl>
                  <div>
                    <dt>Raw logit</dt>
                    <dd>{face.raw_logit?.toFixed(6) ?? "Not analyzed"}</dd>
                  </div>
                  <div>
                    <dt>Detector confidence</dt>
                    <dd>{face.detector_confidence.toFixed(4)}</dd>
                  </div>
                </dl>
              </div>
            )}
          </div>
        </section>
      )}
    </>
  );
}
