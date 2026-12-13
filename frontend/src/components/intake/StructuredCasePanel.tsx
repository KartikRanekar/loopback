"use client";

import React from "react";

export type EditableIntakeField =
  | "problemSummary"
  | "supportRequirements"
  | "confirmedFacts"
  | "relevantDeadlines";

export interface StructuredDraftValues {
  problemSummary: string;
  supportRequirements: string;
  confirmedFacts: string;
  relevantDeadlines: string;
}

interface StructuredCasePanelProps {
  hasCase: boolean;
  isLoading: boolean;
  draftValues: StructuredDraftValues;
  editingField: EditableIntakeField | null;
  onToggleEditField: (field: EditableIntakeField | null) => void;
  onChangeField: (field: EditableIntakeField, value: string) => void;
  problemSummaryOrigin?: "ai_interpretation" | "coordinator_verified";
  supportRequirementsOrigin?: "ai_interpretation" | "coordinator_verified";
  confirmedFactsOrigin?: "student_stated" | "coordinator_verified";
  missingInformationSummary?: string;
  verificationRequiredSummary?: string;
}

export function StructuredCasePanel({
  hasCase,
  isLoading,
  draftValues,
  editingField,
  onToggleEditField,
  onChangeField,
  problemSummaryOrigin = "ai_interpretation",
  supportRequirementsOrigin = "ai_interpretation",
  confirmedFactsOrigin = "student_stated",
  missingInformationSummary,
  verificationRequiredSummary,
}: StructuredCasePanelProps) {
  const renderOriginBadge = (
    origin: "student_stated" | "ai_interpretation" | "coordinator_verified"
  ) => {
    if (origin === "student_stated") {
      return (
        <span className="px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
          Stated by student
        </span>
      );
    }
    if (origin === "coordinator_verified") {
      return (
        <span className="px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
          Coordinator verified
        </span>
      );
    }
    return (
      <span className="px-2 py-0.5 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-sm">
        AI interpretation
      </span>
    );
  };

  return (
    <section
      aria-labelledby="structured-case-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-1">
          <h2
            id="structured-case-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Structured case overview
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Select any field to edit or verify. Student-stated facts are separated
            from AI interpretations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
            Stated by student
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-sm">
            AI interpretation
          </span>
        </div>
      </header>

      {isLoading ? (
        <div aria-live="polite" className="flex flex-col gap-gutter-md">
          <div className="p-gutter-md rounded-lg border border-outline-variant bg-surface flex flex-col gap-2 animate-pulse">
            <div className="h-4 w-36 rounded bg-outline-variant" />
            <div className="h-3 w-full rounded bg-outline-variant" />
            <div className="h-3 w-4/5 rounded bg-outline-variant" />
          </div>
          <div className="p-gutter-md rounded-lg border border-outline-variant bg-surface flex flex-col gap-2 animate-pulse">
            <div className="h-4 w-48 rounded bg-outline-variant" />
            <div className="h-3 w-full rounded bg-outline-variant" />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-gutter-md">
          {/* 1. Problem Summary */}
          <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
            <div className="flex items-center justify-between gap-gutter-sm">
              <div className="flex items-center gap-gutter-sm flex-wrap">
                <h3 className="font-headline text-headline-sm text-on-surface">
                  Problem Summary
                </h3>
                {renderOriginBadge(problemSummaryOrigin)}
              </div>
              <button
                type="button"
                disabled={!hasCase}
                onClick={() =>
                  onToggleEditField(
                    editingField === "problemSummary" ? null : "problemSummary"
                  )
                }
                title={
                  !hasCase ? "Load or create an active case before editing." : undefined
                }
                className="font-label text-label-sm text-primary hover:underline disabled:opacity-40 disabled:pointer-events-none"
              >
                {editingField === "problemSummary" ? "Done" : "Edit"}
              </button>
            </div>
            {editingField === "problemSummary" ? (
              <textarea
                aria-label="Problem Summary"
                rows={3}
                value={draftValues.problemSummary}
                onChange={(e) => onChangeField("problemSummary", e.target.value)}
                className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
            ) : (
              <p
                className={`font-body text-body-sm whitespace-pre-wrap ${
                  draftValues.problemSummary
                    ? "text-on-surface"
                    : "text-on-surface-variant"
                }`}
              >
                {draftValues.problemSummary ||
                  "No case summary generated yet. Submit a concern or run case analysis to populate."}
              </p>
            )}
          </div>

          {/* 2. Identified Support Requirements */}
          <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
            <div className="flex items-center justify-between gap-gutter-sm">
              <div className="flex items-center gap-gutter-sm flex-wrap">
                <h3 className="font-headline text-headline-sm text-on-surface">
                  Identified Support Requirements
                </h3>
                {renderOriginBadge(supportRequirementsOrigin)}
              </div>
              <button
                type="button"
                disabled={!hasCase}
                onClick={() =>
                  onToggleEditField(
                    editingField === "supportRequirements"
                      ? null
                      : "supportRequirements"
                  )
                }
                title={
                  !hasCase ? "Load or create an active case before editing." : undefined
                }
                className="font-label text-label-sm text-primary hover:underline disabled:opacity-40 disabled:pointer-events-none"
              >
                {editingField === "supportRequirements" ? "Done" : "Edit"}
              </button>
            </div>
            {editingField === "supportRequirements" ? (
              <textarea
                aria-label="Identified Support Requirements"
                rows={3}
                value={draftValues.supportRequirements}
                onChange={(e) =>
                  onChangeField("supportRequirements", e.target.value)
                }
                className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
            ) : (
              <p
                className={`font-body text-body-sm whitespace-pre-wrap ${
                  draftValues.supportRequirements
                    ? "text-on-surface"
                    : "text-on-surface-variant"
                }`}
              >
                {draftValues.supportRequirements ||
                  "Awaiting extraction of potential support needs (for coordinator review only)."}
              </p>
            )}
          </div>

          {/* 3. Confirmed Facts & 4. Relevant Deadlines */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
            <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between gap-gutter-sm">
                <div className="flex items-center gap-gutter-sm flex-wrap">
                  <h3 className="font-headline text-headline-sm text-on-surface">
                    Confirmed Facts
                  </h3>
                  {renderOriginBadge(confirmedFactsOrigin)}
                </div>
                <button
                  type="button"
                  disabled={!hasCase}
                  onClick={() =>
                    onToggleEditField(
                      editingField === "confirmedFacts" ? null : "confirmedFacts"
                    )
                  }
                  title={
                    !hasCase ? "Load or create an active case before editing." : undefined
                  }
                  className="font-label text-label-sm text-primary hover:underline disabled:opacity-40 disabled:pointer-events-none"
                >
                  {editingField === "confirmedFacts" ? "Done" : "Edit"}
                </button>
              </div>
              {editingField === "confirmedFacts" ? (
                <textarea
                  aria-label="Confirmed Facts"
                  rows={3}
                  value={draftValues.confirmedFacts}
                  onChange={(e) =>
                    onChangeField("confirmedFacts", e.target.value)
                  }
                  className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                />
              ) : (
                <p
                  className={`font-body text-body-sm whitespace-pre-wrap ${
                    draftValues.confirmedFacts
                      ? "text-on-surface"
                      : "text-on-surface-variant"
                  }`}
                >
                  {draftValues.confirmedFacts ||
                    "Only facts explicitly stated by the student or verified by a coordinator will appear here."}
                </p>
              )}
            </div>

            <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between gap-gutter-sm">
                <div className="flex items-center gap-gutter-sm flex-wrap">
                  <h3 className="font-headline text-headline-sm text-on-surface">
                    Relevant Deadlines
                  </h3>
                  <span className="px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
                    If stated
                  </span>
                </div>
                <button
                  type="button"
                  disabled={!hasCase}
                  onClick={() =>
                    onToggleEditField(
                      editingField === "relevantDeadlines"
                        ? null
                        : "relevantDeadlines"
                    )
                  }
                  title={
                    !hasCase ? "Load or create an active case before editing." : undefined
                  }
                  className="font-label text-label-sm text-primary hover:underline disabled:opacity-40 disabled:pointer-events-none"
                >
                  {editingField === "relevantDeadlines" ? "Done" : "Edit"}
                </button>
              </div>
              {editingField === "relevantDeadlines" ? (
                <textarea
                  aria-label="Relevant Deadlines"
                  rows={3}
                  value={draftValues.relevantDeadlines}
                  onChange={(e) =>
                    onChangeField("relevantDeadlines", e.target.value)
                  }
                  className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                />
              ) : (
                <p
                  className={`font-body text-body-sm whitespace-pre-wrap ${
                    draftValues.relevantDeadlines
                      ? "text-on-surface"
                      : "text-on-surface-variant"
                  }`}
                >
                  {draftValues.relevantDeadlines ||
                    "No deadlines stated. LOOPBACK will not invent dates that were not provided."}
                </p>
              )}
            </div>
          </div>

          {/* 5. Missing Information & 6. Items Requiring Coordinator Verification */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
            <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
              <h3 className="font-headline text-headline-sm text-on-surface">
                Missing Information
              </h3>
              <p className="font-body text-body-sm text-on-surface-variant whitespace-pre-wrap">
                {missingInformationSummary ||
                  "Gaps identified by the Intake Agent will populate actionable clarification tasks below."}
              </p>
            </div>

            <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
              <h3 className="font-headline text-headline-sm text-on-surface">
                Items Requiring Coordinator Verification
              </h3>
              <p className="font-body text-body-sm text-on-surface-variant whitespace-pre-wrap">
                {verificationRequiredSummary ||
                  "No unverified interpretations pending. All AI-extracted items require sign-off before routing."}
              </p>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
