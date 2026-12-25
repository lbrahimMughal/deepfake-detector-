"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRightIcon, FolderOpenIcon } from "@phosphor-icons/react";
import { Summary, request, statusLabel } from "@/lib/api";

export default function HistoryPage() {
  const [records, setRecords] = useState<Summary[] | null>(null);
  const [error, setError] = useState("");
  const [offset, setOffset] = useState(0);
  useEffect(() => {
    let active = true;
    request<Summary[]>(`/api/v1/analysis?limit=20&offset=${offset}`)
      .then((result) => {
        if (active) setRecords(result);
      })
      .catch((error) => {
        if (active) setError(error.message);
      });
    return () => {
      active = false;
    };
  }, [offset]);
  return (
    <>
      <div className="page-heading compact">
        <span className="eyebrow">SAVED RECORDS</span>
        <h1>Analysis history</h1>
        <p>
          Previous analyses retained locally, including inconclusive and failed
          outcomes.
        </p>
      </div>
      {error && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}
      {!records && !error && <p role="status">Loading history…</p>}
      {records?.length === 0 && (
        <div className="panel empty-view">
          <FolderOpenIcon size={42} />
          <h2>No saved analyses</h2>
          <Link href="/" className="button primary">
            Analyze media
          </Link>
        </div>
      )}
      {records && records.length > 0 && (
        <div className="panel history-list">
          {records.map((record) => (
            <Link
              href={`/analysis/${record.id}`}
              key={record.id}
              className="history-row"
            >
              <div>
                <strong>{record.filename}</strong>
                <small className="mono">
                  SHA-256 {record.sha256.slice(0, 20)}…
                </small>
              </div>
              <span className="badge neutral">
                {statusLabel(record.status)}
              </span>
              <time>{new Date(record.created_at).toLocaleString()}</time>
              <ArrowRightIcon />
            </Link>
          ))}
        </div>
      )}
      <div className="pagination">
        <button
          className="button secondary"
          disabled={offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 20))}
        >
          Previous
        </button>
        <span>Page {offset / 20 + 1}</span>
        <button
          className="button secondary"
          disabled={!records || records.length < 20}
          onClick={() => setOffset(offset + 20)}
        >
          Next
        </button>
      </div>
    </>
  );
}
