"use client";

import {
  ImageIcon,
  UploadSimpleIcon,
  ArrowRightIcon,
  WarningCircleIcon,
  FileVideoIcon,
} from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  API,
  Analysis,
  Capabilities,
  Job,
  NOTICE,
  megabytes,
  request,
} from "@/lib/api";

export function UploadPanel() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [kind, setKind] = useState<"image" | "video">("image");
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [reload, setReload] = useState(0);
  const disabled = busy || !capabilities;
  const maximum = capabilities?.[kind].max_upload_bytes;
  const editedAvailable =
    capabilities?.demos[kind === "video" ? "edited_video" : "edited_portrait"];

  useEffect(() => {
    let active = true;
    request<Capabilities>("/api/v1/capabilities")
      .then((result) => {
        if (active) setCapabilities(result);
      })
      .catch((error) => {
        if (active)
          setError(
            error instanceof Error
              ? error.message
              : "Could not retrieve upload limits.",
          );
      });
    return () => {
      active = false;
    };
  }, [reload]);

  function switchKind(next: "image" | "video") {
    setKind(next);
    setFile(null);
    setPreview("");
    if (capabilities) setError("");
    if (input.current) input.current.value = "";
  }

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  function choose(next: File | undefined) {
    setError("");
    if (!next) return;
    setFile(null);
    setPreview("");
    if (!maximum) {
      setError("Upload limits are unavailable. Retry loading settings.");
      return;
    }
    if (
      !(
        kind === "video" ? ["video/mp4"] : ["image/jpeg", "image/png"]
      ).includes(next.type)
    ) {
      setError(
        kind === "video"
          ? "Choose an MP4 video."
          : "Choose a JPG, JPEG or PNG image.",
      );
      return;
    }
    if (next.size > maximum) {
      setError(
        `File exceeds the configured ${megabytes(maximum)} MB upload limit.`,
      );
      return;
    }
    setFile(next);
    setPreview(URL.createObjectURL(next));
  }

  async function demo(edited = false) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(
        `${API}/api/v1/demo/${edited ? "edited-" : ""}${kind === "video" ? "video" : "portrait"}`,
      );
      if (!response.ok)
        throw new Error(
          "Demo unavailable. Run the demo preparation scripts in README.",
        );
      choose(
        new File(
          [await response.blob()],
          kind === "video"
            ? edited
              ? "ai_edited_static.mp4"
              : "portrait_control.mp4"
            : edited
              ? "ai_edited_portrait.png"
              : "astronaut.png",
          {
            type: kind === "video" ? "video/mp4" : "image/png",
          },
        ),
      );
    } catch (error) {
      setError(error instanceof Error ? error.message : "Could not load demo.");
    } finally {
      setBusy(false);
    }
  }

  async function analyze() {
    if (!file) return;
    setBusy(true);
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const result = await request<Analysis | Job>(`/api/v1/analyze/${kind}`, {
        method: "POST",
        body: form,
      });
      router.push(
        `/analysis/${"id" in result ? result.id : result.analysis_id}`,
      );
    } catch (error) {
      setError(error instanceof Error ? error.message : "Analysis failed.");
      setBusy(false);
    }
  }

  return (
    <>
      <section className="upload-layout" aria-label="Upload media">
        <div className="panel upload-panel">
          <div className="panel-heading">
            <h2>New analysis</h2>
            <span className="badge neutral">{kind.toUpperCase()}</span>
          </div>
          <div className="media-tabs">
            <button
              className={kind === "image" ? "active" : ""}
              type="button"
              disabled={busy}
              onClick={() => switchKind("image")}
            >
              <ImageIcon weight="bold" /> Image
            </button>
            <button
              type="button"
              disabled={busy}
              className={kind === "video" ? "active" : ""}
              onClick={() => switchKind("video")}
            >
              <FileVideoIcon weight="bold" /> Video
            </button>
          </div>
          <input
            ref={input}
            id="media-file"
            className="sr-only"
            type="file"
            accept={kind === "video" ? ".mp4" : ".jpg,.jpeg,.png"}
            disabled={disabled}
            onChange={(e) => choose(e.target.files?.[0])}
          />
          <button
            type="button"
            className={`drop-zone ${dragging ? "dragging" : ""}`}
            disabled={disabled}
            onClick={() => input.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              if (!disabled) choose(e.dataTransfer.files[0]);
            }}
          >
            <UploadSimpleIcon size={34} weight="bold" />
            <strong>
              {file
                ? "Choose another file"
                : `Drop ${kind === "image" ? "an image" : "a video"} here`}
            </strong>
            <span>or browse files on your computer</span>
            <small>
              {!capabilities
                ? "Loading configured limits…"
                : kind === "video"
                  ? `MP4 · up to ${megabytes(capabilities.video.max_upload_bytes)} MB and ${capabilities.video.max_duration_seconds} s`
                  : `JPG, JPEG, PNG · up to ${megabytes(capabilities.image.max_upload_bytes)} MB`}
            </small>
          </button>
          {file && (
            <div className="selected-file">
              <ImageIcon size={22} />
              <div>
                <strong>{file.name}</strong>
                <small>{(file.size / 1024).toFixed(1)} KB</small>
              </div>
            </div>
          )}
          {error && (
            <p role="alert" className="error-message">
              <WarningCircleIcon weight="bold" />
              {error}
            </p>
          )}
          {!capabilities && error && (
            <button
              className="button secondary full"
              onClick={() => {
                setError("");
                setReload((value) => value + 1);
              }}
            >
              Retry connection
            </button>
          )}
          <button
            className="button primary full"
            type="button"
            disabled={!file || disabled}
            onClick={analyze}
          >
            {busy ? "Working…" : `Analyze ${kind}`}
            <ArrowRightIcon weight="bold" />
          </button>
          <button
            className="button subtle full"
            type="button"
            disabled={
              disabled ||
              !capabilities?.demos[kind === "video" ? "video" : "portrait"]
            }
            onClick={() => demo()}
          >
            {kind === "video"
              ? "No file? Use included control video"
              : "No file? Use included portrait"}
          </button>
          <button
            className="button subtle full"
            type="button"
            disabled={disabled || !editedAvailable}
            onClick={() => demo(true)}
          >
            Use AI-edited demo
          </button>
          {capabilities && !editedAvailable && (
            <p className="panel-caption">
              Optional edited demo is not installed.
            </p>
          )}
        </div>
        <div className="panel preview-panel">
          <div className="panel-heading">
            <h2>Media preview</h2>
            <span className="muted mono">ORIGINAL</span>
          </div>
          <div className="upload-preview">
            {file && preview ? (
              kind === "video" ? (
                <video
                  controls
                  src={preview}
                  aria-label="Selected video preview"
                />
              ) : (
                <img src={preview} alt="Selected image, before analysis" />
              )
            ) : (
              <div className="empty-view">
                <ImageIcon size={48} weight="light" />
                <h3>Ready when you are</h3>
                <p>Choose media to inspect it here.</p>
              </div>
            )}
          </div>
          <div className="preview-note">
            <strong>Review, not a verdict.</strong>
            <p>
              Scores are model indications, not probabilities that media is
              fake. Face crops and detection coverage remain inspectable.
            </p>
          </div>
        </div>
      </section>
      <div className="notice">
        <WarningCircleIcon size={22} />
        <p>{NOTICE}</p>
      </div>
      <div className="scope-strip">
        <span>Facial manipulation only</span>
        <span>Separate results for each face</span>
        <span>Original bytes preserved</span>
      </div>
    </>
  );
}
