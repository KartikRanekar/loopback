"use client";

import React, { useState } from "react";
import { FeedbackBanner, type BannerTone } from "@/components/shared/FeedbackBanner";

interface IntakeReviewBarProps {
  hasCase: boolean;
  isBusy: boolean;
  coordinatorApproved: boolean;
  canProceedToPermissions: boolean;
  blockingReasons: string[];
  feedback: { tone: BannerTone; message: string } | null;
  onDismissFeedback: () => void;
  onEditSummary: () => void;
  onRequestClarification: (message: string) => Promise<void>;
  onSaveDraft: () => void;
  onApproveCase: () => void;
  onContinuePermissions: () => void;
}

export function IntakeReviewBar({
  hasCase,
  isBusy,
  coordinatorApproved,
  canProceedToPermissions,
  blockingReasons,
  feedback,
  onDismissFeedback,
  onEditSummary,
  onRequestClarification,
  onSaveDraft,
  onApproveCase,
  onContinuePermissions,
}: IntakeReviewBarProps) {
  const [clarificationComposerOpen, setClarificationComposerOpen] = useState(false);
  const [clarificationMessage, setClarificationMessage] = useState("");

  const handleSendClarification = async () => {
    const trimmed = clarificationMessage.trim();
    if (!trimmed) return;
    await onRequestClarification(trimmed);
    setClarificationMessage("");
    setClarificationComposerOpen(false);
  };

  return (
    <section
      aria-label="Case review and approval actions"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-gutter-md">
        <div className="flex flex-col gap-1">
          <h2 className="font-headline text-headline-sm text-on-surface">
            Coordinator review &amp; stage handoff
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            {blockingReasons.length > 0
              ? blockingReasons.join(" ")
              : '"Continue to Permissions" remains locked until the structured case is reviewed and approved.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <button
            type="button"
            disabled={!hasCase || isBusy}
            onClick={onEditSummary}
            title={
              !hasCase
                ? "Select or submit a case before editing the summary."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md transition-colors duration-state-change hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none"
          >
            Edit Case Summary
          </button>

          <button
            type="button"
            disabled={!hasCase || isBusy}
            onClick={() => setClarificationComposerOpen((prev) => !prev)}
            title={
              !hasCase
                ? "Select or submit a case before requesting clarification."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md transition-colors duration-state-change hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none"
          >
            Request Clarification
          </button>

          <button
            type="button"
            disabled={!hasCase || isBusy}
            onClick={onSaveDraft}
            title={
              !hasCase ? "Select or submit a case before saving a draft." : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md transition-colors duration-state-change hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none"
          >
            Save Draft
          </button>

          <button
            type="button"
            disabled={!hasCase || isBusy || coordinatorApproved}
            onClick={onApproveCase}
            title={
              !hasCase
                ? "An active case must be analyzed before approval."
                : coordinatorApproved
                ? "Structured case already approved."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md transition-colors duration-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none"
          >
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              check
            </span>
            <span>
              {coordinatorApproved
                ? "Structured Case Approved"
                : "Approve Structured Case"}
            </span>
          </button>

          <button
            type="button"
            disabled={!canProceedToPermissions || isBusy}
            onClick={onContinuePermissions}
            title={
              !canProceedToPermissions
                ? "Approve the structured case and resolve backend prerequisites to continue."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md transition-colors duration-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none"
          >
            <span>Continue to Permissions</span>
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              arrow_forward
            </span>
          </button>
        </div>
      </div>

      {clarificationComposerOpen ? (
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm">
          <label
            htmlFor="intake-clarification-msg"
            className="font-label text-label-sm text-on-surface"
          >
            Clarification request to student
          </label>
          <textarea
            id="intake-clarification-msg"
            rows={2}
            value={clarificationMessage}
            onChange={(e) => setClarificationMessage(e.target.value)}
            placeholder="Specify the missing detail or deadline needed from the student..."
            className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
          <div className="flex items-center justify-end gap-gutter-sm">
            <button
              type="button"
              onClick={() => setClarificationComposerOpen(false)}
              className="px-3.5 py-1.5 rounded-full border border-outline-variant font-label text-label-sm text-on-surface-variant hover:bg-surface-container-low"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={!clarificationMessage.trim() || isBusy}
              onClick={() => void handleSendClarification()}
              className="px-4 py-1.5 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover disabled:opacity-50"
            >
              Send Clarification Request
            </button>
          </div>
        </div>
      ) : null}

      {feedback ? (
        <FeedbackBanner
          tone={feedback.tone}
          message={feedback.message}
          onDismiss={onDismissFeedback}
        />
      ) : null}
    </section>
  );
}
