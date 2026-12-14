"use client";

import React, { useEffect, useRef } from "react";
import {
  DepartmentIcon,
  PRIMARY_BUTTON,
  SECONDARY_BUTTON,
} from "@/components/journey/JourneyFrame";
import { FeedbackBanner } from "@/components/shared/FeedbackBanner";
import type { SharingDepartment } from "@/services/api/journey";

interface SharingReviewDialogProps {
  departments: SharingDepartment[];
  isSubmitting: boolean;
  errorMessage: string | null;
  onApprove: () => void;
  onClose: () => void;
}

/** Final check before anything is shared. The action area stays visible at the bottom. */
export function SharingReviewDialog({
  departments,
  isSubmitting,
  errorMessage,
  onApprove,
  onClose,
}: SharingReviewDialogProps) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  const closeRef = useRef({ isSubmitting, onClose });
  closeRef.current = { isSubmitting, onClose };
  const approved = departments.filter((d) => d.decision === "approved");
  const rejected = departments.filter((d) => d.decision === "rejected");

  useEffect(() => {
    const openedFrom = document.activeElement as HTMLElement | null;
    panelRef.current?.focus();
    document.body.style.overflow = "hidden";

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !closeRef.current.isSubmitting) {
        closeRef.current.onClose();
      }
      if (event.key !== "Tab" || !panelRef.current) return;
      const focusable = panelRef.current.querySelectorAll<HTMLElement>(
        "button:not([disabled])"
      );
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const current = document.activeElement;
      if (event.shiftKey && (current === first || current === panelRef.current)) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && current === last) {
        event.preventDefault();
        first?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = "";
      openedFrom?.focus();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-on-surface/40 sm:p-gutter-md">
      <div
        ref={panelRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="sharing-review-title"
        className="w-full max-w-2xl max-h-[92dvh] rounded-t-xl sm:rounded-xl bg-surface-container-lowest border border-outline-variant shadow-lg flex flex-col focus:outline-none"
      >
        <header className="p-gutter-lg border-b border-outline-variant">
          <h2
            id="sharing-review-title"
            className="font-headline text-headline-sm text-on-surface"
          >
            Review your sharing plan
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Nothing is shared until you approve.
          </p>
        </header>

        <div className="overflow-y-auto p-gutter-lg flex flex-col gap-gutter-md">
          {errorMessage ? (
            <FeedbackBanner tone="error" message={errorMessage} />
          ) : null}
          {approved.length === 0 ? (
            <FeedbackBanner
              tone="warning"
              message="You have not approved any department. Go back and share with at least one to get a support roadmap."
            />
          ) : null}
          {approved.map((department) => (
            <section
              key={department.departmentId}
              aria-label={department.name}
              className="rounded-lg border border-outline-variant p-gutter-md flex gap-gutter-md"
            >
              <DepartmentIcon name={department.icon} />
              <div className="flex flex-col gap-gutter-sm min-w-0">
                <h3 className="font-label text-label-lg text-on-surface">
                  {department.name}
                </h3>
                <div className="font-body text-body-sm text-on-surface">
                  <p className="text-on-surface-variant">Will receive</p>
                  <ul className="list-disc pl-5">
                    {department.items.map((item) => (
                      <li key={item.text}>{item.text}</li>
                    ))}
                  </ul>
                </div>
                <p className="font-body text-body-sm text-on-surface">
                  <span className="text-on-surface-variant">Expected help: </span>
                  {department.expectedHelp}
                </p>
              </div>
            </section>
          ))}
          {rejected.length > 0 ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              Not sharing with {rejected.map((d) => d.name).join(", ")}. They will
              receive nothing.
            </p>
          ) : null}
        </div>

        <footer className="p-gutter-lg border-t border-outline-variant flex flex-col-reverse sm:flex-row sm:justify-end gap-gutter-sm">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onClose}
            className={SECONDARY_BUTTON}
          >
            Go back
          </button>
          <button
            type="button"
            disabled={isSubmitting || approved.length === 0}
            onClick={onApprove}
            className={PRIMARY_BUTTON}
          >
            {isSubmitting
              ? "Approving..."
              : "Approve Sharing Plan & Continue to Support Roadmap"}
          </button>
        </footer>
      </div>
    </div>
  );
}
