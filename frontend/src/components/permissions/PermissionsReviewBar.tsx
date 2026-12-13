"use client";

import React from "react";
import { FeedbackBanner, type BannerTone } from "@/components/shared/FeedbackBanner";

interface PermissionsReviewBarProps {
  hasCase: boolean;
  isBusy: boolean;
  planApproved: boolean;
  canApprovePlan: boolean;
  canProceedToRouting: boolean;
  blockingReasons: string[];
  feedback: { tone: BannerTone; message: string } | null;
  onDismissFeedback: () => void;
  onReviewPlan: () => void;
  onRequestConsent: () => void;
  onSaveChanges: () => void;
  onApprovePlan: () => void;
  onContinueRouting: () => void;
}

export function PermissionsReviewBar({
  hasCase,
  isBusy,
  planApproved,
  canApprovePlan,
  canProceedToRouting,
  blockingReasons,
  feedback,
  onDismissFeedback,
  onReviewPlan,
  onRequestConsent,
  onSaveChanges,
  onApprovePlan,
  onContinueRouting,
}: PermissionsReviewBarProps) {
  return (
    <section
      aria-label="Permission plan approval and stage handoff"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-gutter-md">
        <div className="flex flex-col gap-1">
          <h2 className="font-headline text-headline-sm text-on-surface">
            Permission plan review &amp; handoff
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            {blockingReasons.length > 0
              ? blockingReasons.join(" ")
              : '"Continue to Routing" remains blocked until mandatory student permissions and document verifications are complete.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <button
            type="button"
            disabled={!hasCase || isBusy}
            onClick={onReviewPlan}
            title={
              !hasCase
                ? "Load a verified case from Stage 1 before reviewing the sharing plan."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            Review sharing plan
          </button>

          <button
            type="button"
            disabled={!hasCase || isBusy}
            onClick={onRequestConsent}
            title={
              !hasCase
                ? "Load a verified case from Stage 1 before requesting student consent."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            Request Student Consent
          </button>

          <button
            type="button"
            disabled={!hasCase || isBusy}
            onClick={onSaveChanges}
            title={
              !hasCase ? "Load a verified case before saving changes." : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            Save Changes
          </button>

          <button
            type="button"
            disabled={!hasCase || !canApprovePlan || planApproved || isBusy}
            onClick={onApprovePlan}
            title={
              !hasCase || !canApprovePlan
                ? "Required student consent and document verification must be recorded before approval."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              check
            </span>
            <span>
              {planApproved ? "Permission Plan Approved" : "Approve Permission Plan"}
            </span>
          </button>

          <button
            type="button"
            disabled={!canProceedToRouting || isBusy}
            onClick={onContinueRouting}
            title={
              !canProceedToRouting
                ? "Approve the verified permission plan to proceed to Routing."
                : undefined
            }
            className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
          >
            <span>Continue to Routing</span>
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              arrow_forward
            </span>
          </button>
        </div>
      </div>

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
