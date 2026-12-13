"use client";

import React from "react";
import Link from "next/link";
import type { ApiError } from "@/services/api/client";

interface CaseStateNoticeProps {
  caseId: string | null;
  isLoading: boolean;
  error: ApiError | null;
  onRetry: () => void;
  onClearCase: () => void;
}

export function CaseStateNotice({
  caseId,
  isLoading,
  error,
  onRetry,
  onClearCase,
}: CaseStateNoticeProps) {
  if (!caseId) return null;

  if (isLoading) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="rounded-lg border border-outline-variant bg-surface-container-lowest p-gutter-md flex items-center gap-gutter-sm"
      >
        <span
          className="material-symbols-outlined text-body-lg text-primary animate-spin"
          aria-hidden="true"
        >
          progress_activity
        </span>
        <p className="font-body text-body-sm text-on-surface-variant">
          Loading case <span className="font-label text-on-surface">{caseId}</span> from backend...
        </p>
      </div>
    );
  }

  if (!error) return null;

  const isEndpointUnavailable = error.kind === "endpoint_unavailable";
  const isNotFound = error.kind === "not_found";

  return (
    <div
      role="alert"
      className="rounded-xl border border-error bg-error-container p-gutter-lg flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md"
    >
      <div className="flex items-start gap-gutter-sm">
        <span
          className="material-symbols-outlined text-body-lg text-error shrink-0 mt-0.5"
          aria-hidden="true"
        >
          {isNotFound ? "search_off" : "cloud_off"}
        </span>
        <div className="flex flex-col gap-1">
          <p className="font-label text-label-md text-on-error-container">
            {isEndpointUnavailable
              ? `Case endpoint unavailable for "${caseId}"`
              : isNotFound
              ? `Case "${caseId}" was not found`
              : `Unable to load case "${caseId}"`}
          </p>
          <p className="font-body text-body-sm text-on-error-container/90 text-pretty">
            {error.message}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-gutter-sm shrink-0">
        <button
          type="button"
          onClick={onRetry}
          className="px-4 py-2 rounded-full bg-surface-container-lowest border border-outline-variant font-label text-label-sm text-on-surface hover:bg-primary-container transition-colors duration-state-change"
        >
          Retry
        </button>
        <button
          type="button"
          onClick={onClearCase}
          className="px-4 py-2 rounded-full bg-surface-container-lowest border border-outline-variant font-label text-label-sm text-on-surface hover:bg-primary-container transition-colors duration-state-change"
        >
          Clear case selection
        </button>
        <Link
          href="/"
          className="px-4 py-2 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover transition-colors duration-state-change"
        >
          Go to Query Inbox
        </Link>
      </div>
    </div>
  );
}
