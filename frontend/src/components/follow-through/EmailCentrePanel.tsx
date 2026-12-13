"use client";

import React, { useEffect, useState } from "react";
import type { EmailDispatchRecord, ResolutionReportDraft } from "@/types/case";

interface EmailCentrePanelProps {
  hasCase: boolean;
  isBusy: boolean;
  emails: EmailDispatchRecord[];
  resolutionReport: ResolutionReportDraft | null;
  onRequestSendEmail: (email: EmailDispatchRecord) => void;
  onSaveReportDraft: (draft: Partial<ResolutionReportDraft>) => Promise<void>;
  onNotice: (msg: string) => void;
}

export function EmailCentrePanel({
  hasCase,
  isBusy,
  emails,
  resolutionReport,
  onRequestSendEmail,
  onSaveReportDraft,
  onNotice,
}: EmailCentrePanelProps) {
  const [activeTab, setActiveTab] = useState<"referral" | "progress" | "report">(
    "referral"
  );
  const [previewExpanded, setPreviewExpanded] = useState(false);
  const [editingReport, setEditingReport] = useState(false);
  const [reportDraft, setReportDraft] = useState({
    resolutionOutcome: "",
    nextSteps: "",
  });

  useEffect(() => {
    setReportDraft({
      resolutionOutcome: resolutionReport?.resolutionOutcome ?? "",
      nextSteps: resolutionReport?.nextSteps ?? "",
    });
  }, [resolutionReport]);

  const referralEmail =
    emails.find((e) => e.category === "referral") ?? null;
  const progressEmail =
    emails.find((e) => e.category === "progress") ?? null;
  const reportEmail =
    emails.find((e) => e.category === "resolution_report") ?? null;

  return (
    <section
      aria-labelledby="email-centre-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-1">
          <h2
            id="email-centre-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Email communication centre
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Integrated operational dispatch for departmental referrals, student
            progress updates, and the Final Resolution Report.
          </p>
        </div>

        <div
          role="tablist"
          aria-label="Email communication categories"
          className="flex flex-wrap items-center gap-gutter-xs"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "referral"}
            onClick={() => {
              setActiveTab("referral");
              setPreviewExpanded(false);
            }}
            className={`px-3.5 py-1.5 rounded-full font-label text-label-sm transition-colors duration-state-change ${
              activeTab === "referral"
                ? "bg-primary-container text-on-primary-container"
                : "bg-surface text-on-surface-variant border border-outline-variant hover:bg-surface-container-low"
            }`}
          >
            A. Departmental Referrals
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "progress"}
            onClick={() => {
              setActiveTab("progress");
              setPreviewExpanded(false);
            }}
            className={`px-3.5 py-1.5 rounded-full font-label text-label-sm transition-colors duration-state-change ${
              activeTab === "progress"
                ? "bg-primary-container text-on-primary-container"
                : "bg-surface text-on-surface-variant border border-outline-variant hover:bg-surface-container-low"
            }`}
          >
            B. Student Progress
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "report"}
            onClick={() => {
              setActiveTab("report");
              setPreviewExpanded(false);
            }}
            className={`px-3.5 py-1.5 rounded-full font-label text-label-sm transition-colors duration-state-change ${
              activeTab === "report"
                ? "bg-primary-container text-on-primary-container"
                : "bg-surface text-on-surface-variant border border-outline-variant hover:bg-surface-container-low"
            }`}
          >
            C. Resolution Report
          </button>
        </div>
      </header>

      {activeTab === "referral" ? (
        <div role="tabpanel" className="flex flex-col gap-gutter-md">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
            <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">
                Recipient department &amp; verified address
              </span>
              <span className="font-body text-body-sm text-on-surface">
                {referralEmail
                  ? `${referralEmail.recipientLabel}${
                      referralEmail.recipientAddress
                        ? ` (${referralEmail.recipientAddress})`
                        : ""
                    }`
                  : "No referral selected"}
              </span>
            </div>
            <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">
                Provider delivery status
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {referralEmail?.providerDeliveryStatus || "Not dispatched"}
              </span>
            </div>
          </div>

          <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
            <span className="font-label text-label-sm text-on-surface-variant">
              Permission-filtered brief &amp; approved attachments
            </span>
            <p className="font-body text-body-sm text-on-surface-variant whitespace-pre-wrap">
              {referralEmail
                ? previewExpanded
                  ? `${referralEmail.subject}\n\n${referralEmail.bodyPreview}`
                  : referralEmail.subject
                : "Referral subject, permission-filtered case brief, and authorized attachments will populate from the approved Stage 2/3 plan."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-sm">
            <button
              type="button"
              onClick={() => {
                if (!hasCase || !referralEmail) {
                  onNotice(
                    "Connect an active case and email provider configuration to preview or edit live dispatches."
                  );
                  return;
                }
                setPreviewExpanded((prev) => !prev);
              }}
              className="px-4 py-2 rounded-full bg-surface border border-outline-variant font-label text-label-md text-primary hover:bg-primary-container transition-colors duration-state-change"
            >
              {previewExpanded ? "Hide preview" : "Preview email"}
            </button>
            <button
              type="button"
              disabled={!referralEmail?.canSend || isBusy}
              onClick={() => referralEmail && onRequestSendEmail(referralEmail)}
              title={
                referralEmail?.blockedReason ||
                "Requires an approved referral and configured backend email provider."
              }
              className="px-5 py-2 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover disabled:opacity-50 disabled:pointer-events-none"
            >
              Send Referral
            </button>
          </div>
        </div>
      ) : null}

      {activeTab === "progress" ? (
        <div role="tabpanel" className="flex flex-col gap-gutter-md">
          <div className="rounded-md bg-secondary-container border border-outline-variant p-gutter-md flex items-start gap-gutter-sm">
            <span
              className="material-symbols-outlined text-body-lg text-primary shrink-0 mt-0.5"
              aria-hidden="true"
            >
              shield_lock
            </span>
            <p className="font-body text-body-sm text-on-secondary-container">
              Student-facing milestone updates exclude internal agent logs, private
              departmental notes, and restricted documents.
            </p>
          </div>
          <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
            <span className="font-label text-label-sm text-on-surface-variant">
              Verified student recipient &amp; milestone preview
            </span>
            <p className="font-body text-body-sm text-on-surface-variant whitespace-pre-wrap">
              {progressEmail
                ? `${progressEmail.recipientLabel} — ${progressEmail.bodyPreview}`
                : "Awaiting completed support milestone and coordinator review before dispatch."}
            </p>
          </div>
          {progressEmail ? (
            <div className="flex flex-wrap items-center gap-gutter-sm">
              <button
                type="button"
                disabled={!progressEmail.canSend || isBusy}
                onClick={() => onRequestSendEmail(progressEmail)}
                className="px-5 py-2 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover disabled:opacity-50 disabled:pointer-events-none"
              >
                Send Student Progress Update
              </button>
            </div>
          ) : null}
        </div>
      ) : null}

      {activeTab === "report" ? (
        <div role="tabpanel" className="flex flex-col gap-gutter-md">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
            <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">
                Original concern &amp; verified issue summary
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {resolutionReport?.originalConcernSummary ||
                  "Populated from Stage 1"}
              </span>
            </div>
            <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">
                Departments involved &amp; actions completed
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {resolutionReport?.departmentsAndActionsSummary ||
                  "Populated from verified handoffs"}
              </span>
            </div>
            <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">
                Resolution outcome &amp; next steps
              </span>
              {editingReport ? (
                <div className="flex flex-col gap-2 pt-1">
                  <textarea
                    aria-label="Resolution outcome"
                    rows={2}
                    value={reportDraft.resolutionOutcome}
                    onChange={(e) =>
                      setReportDraft((p) => ({
                        ...p,
                        resolutionOutcome: e.target.value,
                      }))
                    }
                    className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 font-body text-body-sm"
                  />
                  <textarea
                    aria-label="Next steps"
                    rows={2}
                    value={reportDraft.nextSteps}
                    onChange={(e) =>
                      setReportDraft((p) => ({ ...p, nextSteps: e.target.value }))
                    }
                    className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 font-body text-body-sm"
                  />
                </div>
              ) : (
                <span className="font-body text-body-sm text-on-surface-variant">
                  {resolutionReport
                    ? `${resolutionReport.resolutionOutcome} ${resolutionReport.nextSteps}`.trim()
                    : "Awaiting outcome verification"}
                </span>
              )}
            </div>
            <div className="rounded-md bg-surface border border-outline-variant p-gutter-md flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">
                Authorized contact &amp; completion date
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {resolutionReport
                  ? `${resolutionReport.authorizedContact}${
                      resolutionReport.completionDate
                        ? ` · ${resolutionReport.completionDate}`
                        : ""
                    }`
                  : "—"}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-sm">
            <button
              type="button"
              onClick={() => {
                if (!hasCase || !resolutionReport) {
                  onNotice(
                    "Connect an active case and verified outcome records to preview the Final Resolution Report."
                  );
                  return;
                }
                setPreviewExpanded((prev) => !prev);
              }}
              className="px-4 py-2 rounded-full bg-surface border border-outline-variant font-label text-label-md text-primary hover:bg-primary-container"
            >
              Preview Report
            </button>

            <button
              type="button"
              onClick={() => {
                if (!hasCase || !resolutionReport) {
                  onNotice(
                    "Connect an active case with verified outcome records before editing the report."
                  );
                  return;
                }
                if (editingReport) {
                  void onSaveReportDraft(reportDraft).then(() =>
                    setEditingReport(false)
                  );
                } else {
                  setEditingReport(true);
                }
              }}
              className="px-4 py-2 rounded-full bg-surface border border-outline-variant font-label text-label-md text-primary hover:bg-primary-container"
            >
              {editingReport ? "Save Report Draft" : "Edit Report"}
            </button>

            <button
              type="button"
              disabled={!reportEmail?.canSend || isBusy}
              onClick={() => reportEmail && onRequestSendEmail(reportEmail)}
              title={
                reportEmail?.blockedReason ||
                "Requires verified outcome approval and configured email provider."
              }
              className="px-5 py-2 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover disabled:opacity-50 disabled:pointer-events-none"
            >
              Approve &amp; Send to Student
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
