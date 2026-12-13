"use client";

import React, { useState } from "react";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import type { CaseDocumentItem } from "@/types/case";

interface DocumentCentrePanelProps {
  hasCase: boolean;
  isBusy: boolean;
  documents: CaseDocumentItem[];
  onRequestDocument: (documentTitle: string) => Promise<void>;
  onRequestConsentClarification: (message: string) => Promise<void>;
  onUploadFile: (file: File) => Promise<void>;
}

export function DocumentCentrePanel({
  hasCase,
  isBusy,
  documents,
  onRequestDocument,
  onRequestConsentClarification,
  onUploadFile,
}: DocumentCentrePanelProps) {
  const [composerMode, setComposerMode] = useState<
    null | "document" | "clarification"
  >(null);
  const [inputValue, setInputValue] = useState("");
  const [uploadNote, setUploadNote] = useState<string | null>(null);

  const handleSubmitComposer = async () => {
    const trimmed = inputValue.trim();
    if (!trimmed) return;
    if (composerMode === "document") {
      await onRequestDocument(trimmed);
    } else if (composerMode === "clarification") {
      await onRequestConsentClarification(trimmed);
    }
    setInputValue("");
    setComposerMode(null);
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!hasCase) {
      setUploadNote(
        `Selected "${file.name}" — load an active verified case before uploading to backend storage.`
      );
      event.target.value = "";
      return;
    }
    setUploadNote(`Uploading "${file.name}"...`);
    void onUploadFile(file).finally(() => {
      event.target.value = "";
    });
  };

  return (
    <section
      aria-labelledby="document-centre-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-1">
          <h2
            id="document-centre-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Document and clarification centre
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Manage required supporting documents and permission clarifications. Access
            remains scoped per department.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <button
            type="button"
            disabled={!hasCase || isBusy}
            title={
              !hasCase
                ? "Load an active case before requesting a document."
                : undefined
            }
            onClick={() =>
              setComposerMode((prev) => (prev === "document" ? null : "document"))
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            Request document
          </button>
          <button
            type="button"
            disabled={!hasCase || isBusy}
            title={
              !hasCase
                ? "Load an active case before requesting consent clarification."
                : undefined
            }
            onClick={() =>
              setComposerMode((prev) =>
                prev === "clarification" ? null : "clarification"
              )
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            Request consent clarification
          </button>
        </div>
      </header>

      {composerMode ? (
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
          <label
            htmlFor="permissions-doc-composer"
            className="font-label text-label-sm text-on-surface"
          >
            {composerMode === "document"
              ? "Required document title & instructions"
              : "Consent scope clarification message"}
          </label>
          <input
            id="permissions-doc-composer"
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={
              composerMode === "document"
                ? "e.g., Official enrollment verification letter..."
                : "Clarify which departments or data categories the student wishes to authorize..."
            }
            className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
          <div className="flex items-center justify-end gap-gutter-sm">
            <button
              type="button"
              onClick={() => setComposerMode(null)}
              className="px-3.5 py-1.5 rounded-full border border-outline-variant font-label text-label-sm text-on-surface-variant"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={!inputValue.trim() || isBusy}
              onClick={() => void handleSubmitComposer()}
              className="px-4 py-1.5 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover disabled:opacity-50"
            >
              Submit Request
            </button>
          </div>
        </div>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-start">
        <div className="lg:col-span-7 flex flex-col gap-gutter-sm">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <h3 className="font-label text-label-md text-on-surface">
              Required documents
            </h3>
            <span className="font-label text-label-sm text-on-surface-variant">
              States: Not provided · Uploaded · Verification required · Approved ·
              Rejected
            </span>
          </div>

          {documents.length === 0 ? (
            <EmptyStateCard
              icon="folder_open"
              title="No documents required or uploaded"
              description="Required documents and uploaded files will appear here with their file name, file type, verification status, and scoped preview action."
            />
          ) : (
            <div className="flex flex-col gap-gutter-sm">
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-wrap items-center justify-between gap-gutter-sm"
                >
                  <div className="flex flex-col gap-0.5 min-w-0">
                    <span className="font-label text-label-md text-on-surface">
                      {doc.title}
                    </span>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      {doc.fileName
                        ? `${doc.fileName}${doc.fileType ? ` (${doc.fileType})` : ""}`
                        : "Awaiting file upload"}
                    </span>
                  </div>
                  <span className="px-2.5 py-1 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant">
                    {doc.verificationState.replace(/_/g, " ")}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-5 flex flex-col gap-gutter-sm">
          <h3 className="font-label text-label-md text-on-surface">
            Upload supporting document
          </h3>
          <label
            htmlFor="document-file-input"
            className="rounded-lg border border-dashed border-outline bg-surface p-gutter-xl flex flex-col items-center text-center gap-gutter-sm cursor-pointer hover:bg-primary-container/40 transition-colors duration-state-change"
          >
            <div className="w-10 h-10 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center">
              <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                upload_file
              </span>
            </div>
            <span className="font-label text-label-md text-on-surface">
              Select a file to upload
            </span>
            <span className="font-body text-body-sm text-on-surface-variant">
              PDF, DOCX, or image files · Scoped to active case
            </span>
            <input
              id="document-file-input"
              type="file"
              onChange={handleFileChange}
              className="sr-only"
            />
          </label>
          {uploadNote ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              {uploadNote}
            </p>
          ) : null}
        </div>
      </div>
    </section>
  );
}
