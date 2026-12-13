"use client";

import React, { useState } from "react";
import { FeedbackBanner } from "@/components/shared/FeedbackBanner";

interface OriginalQueryPanelProps {
  hasCase: boolean;
  originalQuery: string;
  workingQuery: string;
  onWorkingQueryChange: (next: string) => void;
  isAnalyzing: boolean;
  errorMessage: string | null;
  onDismissError: () => void;
  onRunAnalysis: () => void;
  onRevertToOriginal: () => void;
}

export function OriginalQueryPanel({
  hasCase,
  originalQuery,
  workingQuery,
  onWorkingQueryChange,
  isAnalyzing,
  errorMessage,
  onDismissError,
  onRunAnalysis,
  onRevertToOriginal,
}: OriginalQueryPanelProps) {
  const [activeTab, setActiveTab] = useState<"edited" | "original">("edited");

  const hasText = workingQuery.trim().length > 0;
  const isModified = hasCase ? workingQuery !== originalQuery : false;

  return (
    <section
      aria-labelledby="original-query-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex items-start justify-between gap-gutter-sm">
        <div className="flex flex-col gap-1">
          <h2
            id="original-query-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Student&apos;s original concern
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Preserves the original submission alongside any coordinator clarifications.
          </p>
        </div>
        {isModified ? (
          <span className="px-2.5 py-1 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-sm shrink-0">
            Amended
          </span>
        ) : null}
      </header>

      <div className="flex items-center gap-gutter-xs border-b border-outline-variant pb-gutter-sm">
        <button
          type="button"
          aria-pressed={activeTab === "edited"}
          onClick={() => setActiveTab("edited")}
          className={`px-3 py-1.5 rounded-full font-label text-label-sm transition-colors duration-state-change ${
            activeTab === "edited"
              ? "bg-primary-container text-on-primary-container"
              : "text-on-surface-variant hover:bg-surface-container-low"
          }`}
        >
          Working text
        </button>
        <button
          type="button"
          aria-pressed={activeTab === "original"}
          onClick={() => setActiveTab("original")}
          className={`px-3 py-1.5 rounded-full font-label text-label-sm transition-colors duration-state-change ${
            activeTab === "original"
              ? "bg-primary-container text-on-primary-container"
              : "text-on-surface-variant hover:bg-surface-container-low"
          }`}
        >
          Original submitted
        </button>
      </div>

      {activeTab === "edited" ? (
        <div className="flex flex-col gap-gutter-sm">
          <label htmlFor="coordinator-query-input" className="sr-only">
            Student concern text
          </label>
          <textarea
            id="coordinator-query-input"
            rows={7}
            value={workingQuery}
            onChange={(event) => onWorkingQueryChange(event.target.value)}
            placeholder="Enter or paste the student's natural-language concern to initiate analysis, or await handoff from the public Query Inbox..."
            className="w-full rounded-md border border-outline-variant bg-surface px-gutter-md py-3 font-body text-body-md text-on-surface placeholder:text-on-surface-variant focus:bg-surface-container-lowest focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 resize-y min-h-[168px]"
          />
          <div className="flex items-center justify-between gap-gutter-sm">
            <span className="font-label text-label-sm text-on-surface-variant tabular-nums">
              {workingQuery.length.toLocaleString()} characters
            </span>
            {hasText && isModified ? (
              <span className="font-label text-label-sm text-on-tertiary-container">
                Text changed — re-run analysis to update case
              </span>
            ) : null}
          </div>
        </div>
      ) : (
        <div className="rounded-md bg-surface border border-outline-variant p-gutter-md min-h-[168px] flex flex-col justify-between gap-gutter-sm">
          <p
            className={`font-body text-body-sm whitespace-pre-wrap ${
              originalQuery ? "text-on-surface" : "text-on-surface-variant italic"
            }`}
          >
            {originalQuery ||
              "No original query has been submitted for this session yet."}
          </p>
          <span className="font-label text-label-sm text-outline">
            Immutable original record
          </span>
        </div>
      )}

      {errorMessage ? (
        <FeedbackBanner
          tone="error"
          message={errorMessage}
          onDismiss={onDismissError}
          onRetry={hasText ? onRunAnalysis : undefined}
        />
      ) : null}

      <footer className="flex flex-wrap items-center justify-between gap-gutter-sm pt-gutter-sm border-t border-outline-variant">
        <button
          type="button"
          disabled={!hasText || isAnalyzing}
          onClick={onRunAnalysis}
          title={
            !hasText
              ? "Enter student concern text to run case analysis."
              : undefined
          }
          className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md transition-colors duration-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none"
        >
          <span
            className={`material-symbols-outlined text-body-md ${
              isAnalyzing ? "animate-spin" : ""
            }`}
            aria-hidden="true"
          >
            {isAnalyzing ? "progress_activity" : "refresh"}
          </span>
          <span>
            {isAnalyzing
              ? "Analyzing..."
              : hasCase
              ? "Re-run case analysis"
              : "Initiate case analysis"}
          </span>
        </button>

        <button
          type="button"
          disabled={!isModified || !originalQuery || isAnalyzing}
          onClick={onRevertToOriginal}
          className="font-label text-label-sm text-on-surface-variant hover:text-on-surface disabled:opacity-40 disabled:pointer-events-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-sm"
        >
          Revert edits
        </button>
      </footer>
    </section>
  );
}
