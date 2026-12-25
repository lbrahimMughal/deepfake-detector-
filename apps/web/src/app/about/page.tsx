import { NOTICE } from "@/lib/api";

export default function AboutPage() {
  return (
    <article className="about-content">
      <span className="eyebrow">METHOD AND LIMITS</span>
      <h1>
        A review assistant.
        <br />
        Not a forensic verdict.
      </h1>
      <p className="lead">{NOTICE}</p>
      <section>
        <h2>What the model does</h2>
        <p>
          A pretrained EfficientNet-B4 classifier evaluates detected facial
          crops. It was published by Honi Arora with reported Celeb-DF v2
          training provenance. Each detected face is analyzed independently;
          results retain raw neural-network outputs and uncalibrated sigmoid
          scores.
        </p>
        <a
          href="https://huggingface.co/honi05/deepfake-detection"
          target="_blank"
          rel="noreferrer"
        >
          View checkpoint provenance
        </a>
      </section>
      <section>
        <h2>How to interpret results</h2>
        <p>
          Higher scores indicate a stronger model response to its learned
          manipulation class. They do not establish that an image is fake. Lower
          scores do not establish authenticity. No accuracy statistics or
          calibrated probabilities are claimed for this prototype.
        </p>
      </section>
      <section>
        <h2>What can go wrong</h2>
        <p>
          Compression, small faces, occlusion, blur, unseen manipulation
          techniques and dataset differences can affect detection and
          classification. A face box is a detection region, not proof of edited
          pixels. No-face and insufficient-quality outcomes remain inconclusive.
        </p>
      </section>
      <section>
        <h2>Privacy and scope</h2>
        <p>
          Uploaded originals, face crops and analysis records remain on the
          local computer until removed. They may contain sensitive personal
          information. There is no account authentication or automatic retention
          policy. Initial scope is facial visual manipulation; audio and general
          generated-image detection are unsupported.
        </p>
      </section>
    </article>
  );
}
