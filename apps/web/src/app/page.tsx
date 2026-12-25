import { UploadPanel } from "@/components/upload-panel";

export default function Home() {
  return (
    <>
      <div className="page-heading">
        <span className="eyebrow">ANALYSIS WORKSPACE</span>
        <h1>
          Inspect the media.
          <br />
          <span className="muted">Review the evidence.</span>
        </h1>
        <p>
          Analyze possible facial manipulation with a pretrained detection
          model. Every face gets its own result.
        </p>
      </div>
      <UploadPanel />
    </>
  );
}
