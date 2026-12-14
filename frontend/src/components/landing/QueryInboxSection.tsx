"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createCase } from "@/services/api/cases";
import { formatApiErrorMessage, isAbortError } from "@/services/api/client";
import { buildEngineRoute } from "@/utils/caseUrl";

interface QueryInboxSectionProps {
  textareaRef: React.RefObject<HTMLTextAreaElement>;
}

const MAX_LENGTH = 2000;
const MIN_LENGTH = 15;

export function QueryInboxSection({ textareaRef }: QueryInboxSectionProps) {
  const router = useRouter();
  const [concernText, setConcernText] = useState("");
  const [studentEmail, setStudentEmail] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submissionState, setSubmissionState] = useState<
    "idle" | "loading" | "success" | "error"
  >("idle");
  const [apiError, setApiError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const submitQuery = async () => {
    if (submissionState === "loading") return;

    setValidationError(null);
    setApiError(null);

    const trimmed = concernText.trim();
    if (!trimmed) {
      setValidationError("Please describe the student's concern before submitting.");
      textareaRef.current?.focus();
      return;
    }

    if (trimmed.length < MIN_LENGTH) {
      setValidationError(
        `Please provide a little more context (at least ${MIN_LENGTH} characters) so LOOPBACK can structure the support case.`
      );
      textareaRef.current?.focus();
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setSubmissionState("loading");

    try {
      const response = await createCase(
        {
          query: trimmed,
          ...(studentEmail.trim() ? { student_email: studentEmail.trim() } : {}),
        },
        controller.signal
      );
      if (!response || typeof response.caseId !== "string" || !response.caseId.trim()) {
        throw new Error(
          "Case creation response did not include a valid case identifier."
        );
      }
      setSubmissionState("success");
      router.push(buildEngineRoute("intake", response.caseId.trim()));
    } catch (error) {
      if (isAbortError(error)) return;
      setSubmissionState("error");
      setApiError(
        formatApiErrorMessage(
          error,
          "Unable to reach the case-creation service. Your draft has been preserved—please try again or open the Engine intake directly."
        )
      );
    }
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitQuery();
  };

  return (
    <section
      id="query-inbox"
      className="py-section-md md:py-section-lg bg-surface-container-low border-b border-outline-variant"
    >
      <div className="max-w-[920px] mx-auto px-gutter-lg md:px-gutter-2xl">
        <article className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-xl md:p-gutter-2xl flex flex-col gap-gutter-xl">
          <header className="flex flex-col gap-gutter-sm">
            <div className="flex items-center justify-between gap-gutter-md flex-wrap">
              <span className="inline-flex items-center gap-gutter-xs px-3 py-1 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
                <span className="material-symbols-outlined text-body-sm" aria-hidden="true">
                  inbox
                </span>
                <span>Query Inbox</span>
              </span>
              <span className="font-label text-label-sm text-on-surface-variant">
                Case status: Ready for intake
              </span>
            </div>

            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance pt-gutter-xs">
              Start with the student&apos;s story.
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant text-pretty">
              Describe the concern in natural language. LOOPBACK will help structure it
              into a coordinated support case.
            </p>
          </header>

          <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-gutter-lg">
            <div className="flex flex-col gap-gutter-sm">
              <div className="flex items-baseline justify-between gap-gutter-md">
                <label
                  htmlFor="student-concern-input"
                  className="font-label text-label-md text-on-surface"
                >
                  Student concern &amp; context
                </label>
                <span className="font-label text-label-sm text-on-surface-variant tabular-nums">
                  {concernText.length.toLocaleString()} / {MAX_LENGTH.toLocaleString()} characters
                </span>
              </div>

              <textarea
                ref={textareaRef}
                id="student-concern-input"
                name="concern"
                rows={6}
                maxLength={MAX_LENGTH}
                required
                value={concernText}
                onChange={(event) => {
                  setConcernText(event.target.value);
                  if (validationError) setValidationError(null);
                  if (submissionState === "error") {
                    setSubmissionState("idle");
                    setApiError(null);
                  }
                }}
                aria-invalid={validationError ? "true" : undefined}
                aria-describedby="query-privacy-guidance query-validation-error"
                placeholder="Describe the student's concern, the support they need and any relevant context..."
                className={`w-full rounded-md border px-gutter-md py-gutter-md font-body text-body-md text-on-surface placeholder:text-on-surface-variant focus:bg-surface-container-lowest focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 transition-colors duration-state-change ease-state-change resize-y min-h-[168px] ${
                  validationError
                    ? "border-error bg-error-container"
                    : "border-outline-variant bg-surface"
                }`}
              />

              {validationError ? (
                <div
                  id="query-validation-error"
                  role="alert"
                  className="flex items-start gap-gutter-sm rounded-md bg-error-container border border-error px-gutter-md py-3 text-on-error-container"
                >
                  <span
                    className="material-symbols-outlined text-body-lg text-error shrink-0 mt-0.5"
                    aria-hidden="true"
                  >
                    error
                  </span>
                  <p className="font-body text-body-sm text-on-error-container">
                    {validationError}
                  </p>
                </div>
              ) : null}
            </div>

            <div className="flex flex-col gap-gutter-sm">
              <label
                htmlFor="student-email-input"
                className="font-label text-label-md text-on-surface"
              >
                Student email (optional)
              </label>
              <input
                id="student-email-input"
                type="email"
                autoComplete="email"
                value={studentEmail}
                onChange={(event) => setStudentEmail(event.target.value)}
                aria-describedby="student-email-hint"
                className="w-full rounded-md border border-outline-variant bg-surface px-gutter-md py-3 font-body text-body-md text-on-surface focus:bg-surface-container-lowest focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
              <p
                id="student-email-hint"
                className="font-body text-body-sm text-on-surface-variant"
              >
                Used only to send the support summary when the student asks for it.
              </p>
            </div>

            <div
              id="query-privacy-guidance"
              className="flex items-start gap-gutter-sm rounded-md bg-secondary-container border border-outline-variant px-gutter-md py-3.5"
            >
              <span
                className="material-symbols-outlined text-body-lg text-primary shrink-0 mt-0.5"
                aria-hidden="true"
              >
                shield_lock
              </span>
              <p className="font-body text-body-sm text-on-secondary-container text-pretty">
                Share only the information necessary to initiate the case. Departmental
                sharing happens only after the student approves it, one department at a
                time.
              </p>
            </div>

            {submissionState === "loading" ? (
              <div
                role="status"
                aria-live="polite"
                className="flex items-center gap-gutter-sm rounded-md bg-primary-container px-gutter-md py-3.5 text-on-primary-container"
              >
                <span
                  className="material-symbols-outlined text-body-lg animate-spin"
                  aria-hidden="true"
                >
                  progress_activity
                </span>
                <p className="font-body text-body-sm">
                  Creating support case and preparing the case-understanding workspace...
                </p>
              </div>
            ) : null}

            {submissionState === "success" ? (
              <div
                role="status"
                aria-live="polite"
                className="flex items-start gap-gutter-sm rounded-md bg-primary-container border border-primary px-gutter-md py-3.5 text-on-primary-container"
              >
                <span
                  className="material-symbols-outlined text-body-lg text-primary shrink-0 mt-0.5"
                  aria-hidden="true"
                >
                  check_circle
                </span>
                <p className="font-body text-body-sm">
                  Support case created. Redirecting to the case-understanding workspace...
                </p>
              </div>
            ) : null}

            {submissionState === "error" && apiError ? (
              <div
                role="alert"
                className="flex items-start justify-between gap-gutter-sm rounded-md bg-error-container border border-error px-gutter-md py-3.5 text-on-error-container"
              >
                <div className="flex items-start gap-gutter-sm">
                  <span
                    className="material-symbols-outlined text-body-lg text-error shrink-0 mt-0.5"
                    aria-hidden="true"
                  >
                    warning
                  </span>
                  <div className="flex flex-col gap-1">
                    <p className="font-body text-body-sm text-on-error-container">
                      {apiError}
                    </p>
                    <p className="font-body text-body-sm text-on-error-container/90">
                      Your entered text has been preserved above.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void submitQuery()}
                  className="px-3 py-1 rounded-full bg-surface-container-lowest border border-outline-variant font-label text-label-sm text-on-surface hover:bg-primary-container shrink-0"
                >
                  Retry
                </button>
              </div>
            ) : null}

            <footer className="flex flex-wrap items-center justify-between gap-gutter-md pt-gutter-sm border-t border-outline-variant">
              <div className="flex flex-wrap items-center gap-gutter-md">
                <button
                  type="submit"
                  disabled={submissionState === "loading" || submissionState === "success"}
                  className="inline-flex items-center justify-center gap-gutter-sm px-gutter-xl py-3.5 rounded-full bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none"
                >
                  <span>
                    {submissionState === "loading" ? "Submitting..." : "Submit Query"}
                  </span>
                  <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                    arrow_forward
                  </span>
                </button>

                <Link
                  href="/engine/intake"
                  className="inline-flex items-center justify-center gap-gutter-sm px-gutter-xl py-3.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                >
                  <span>Visit the Engine</span>
                </Link>
              </div>
            </footer>
          </form>
        </article>
      </div>
    </section>
  );
}
