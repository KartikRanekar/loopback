"use client";

import React, { useEffect, useState } from "react";
import { FeedbackBanner } from "@/components/shared/FeedbackBanner";
import { ApiError, formatApiErrorMessage, isAbortError } from "@/services/api/client";
import {
  fetchStudentContact,
  saveStudentContact,
  type StudentContact,
} from "@/services/api/journey";

const INPUT =
  "w-full rounded-md border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20";

/** Staff only: where the student's summary is emailed, and which student may open the case. */
export function StudentContactCard({ caseId }: { caseId: string }) {
  const [contact, setContact] = useState<StudentContact | null>(null);
  const [email, setEmail] = useState("");
  const [studentId, setStudentId] = useState("");
  const [token, setToken] = useState("");
  const [needsToken, setNeedsToken] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [feedback, setFeedback] = useState<{
    tone: "success" | "error";
    message: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    setContact(null);
    setEmail("");
    setStudentId("");
    setFeedback(null);
    fetchStudentContact(caseId)
      .then((next) => active && setContact(next))
      .catch((error) => {
        if (!active || isAbortError(error)) return;
        if (error instanceof ApiError && error.status === 401) setNeedsToken(true);
        else {
          setFeedback({
            tone: "error",
            message: formatApiErrorMessage(error, "Unable to load student contact."),
          });
        }
      });
    return () => {
      active = false;
    };
  }, [caseId]);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setFeedback(null);
    try {
      const body = {
        ...(email.trim() ? { email: email.trim() } : {}),
        ...(studentId.trim() ? { studentId: studentId.trim() } : {}),
      };
      setContact(await saveStudentContact(caseId, body, token));
      setEmail("");
      setStudentId("");
      setFeedback({ tone: "success", message: "Student contact saved." });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setNeedsToken(true);
      setFeedback({
        tone: "error",
        message: formatApiErrorMessage(error, "Unable to save student contact."),
      });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <section
      aria-labelledby="student-contact-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <div className="flex flex-col gap-1">
        <h2
          id="student-contact-heading"
          className="font-headline text-headline-sm text-on-surface"
        >
          Student contact
        </h2>
        <p className="font-body text-body-sm text-on-surface-variant">
          The student&apos;s support summary is emailed here when they ask for it.{" "}
          {contact
            ? contact.maskedEmail
              ? `Saved: ${contact.maskedEmail}.`
              : "No email saved yet."
            : null}{" "}
          {contact?.linkedToStudent ? "Linked to a student sign-in." : null}
        </p>
      </div>
      <form
        onSubmit={(event) => void save(event)}
        className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md items-end"
      >
        <label className="flex flex-col gap-1 font-label text-label-sm text-on-surface">
          Student email
          <input
            type="email"
            autoComplete="off"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={INPUT}
          />
        </label>
        <label className="flex flex-col gap-1 font-label text-label-sm text-on-surface">
          Student ID (optional)
          <input
            type="text"
            autoComplete="off"
            value={studentId}
            onChange={(event) => setStudentId(event.target.value)}
            className={INPUT}
          />
        </label>
        {needsToken ? (
          <label className="flex flex-col gap-1 font-label text-label-sm text-on-surface">
            Coordinator token
            <input
              type="password"
              autoComplete="off"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              className={INPUT}
            />
          </label>
        ) : null}
        <button
          type="submit"
          disabled={isSaving || (!email.trim() && !studentId.trim())}
          className="w-fit px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50"
        >
          {isSaving ? "Saving..." : "Save contact"}
        </button>
      </form>
      {feedback ? (
        <FeedbackBanner
          tone={feedback.tone}
          message={feedback.message}
          onDismiss={() => setFeedback(null)}
        />
      ) : null}
    </section>
  );
}
