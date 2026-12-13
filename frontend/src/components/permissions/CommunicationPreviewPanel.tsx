"use client";

import React from "react";
import type { DepartmentSharingScope } from "@/types/case";

interface CommunicationPreviewPanelProps {
  selectedDepartment: DepartmentSharingScope | null;
  noteDraft: string;
  onChangeNoteDraft: (next: string) => void;
}

export function CommunicationPreviewPanel({
  selectedDepartment,
  noteDraft,
  onChangeNoteDraft,
}: CommunicationPreviewPanelProps) {
  const canDraft = Boolean(
    selectedDepartment &&
      selectedDepartment.canDraftNote &&
      selectedDepartment.consentState === "granted"
  );

  return (
    <section
      aria-labelledby="comm-preview-heading"
      className="xl:col-span-5 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex flex-col gap-1 border-b border-outline-variant pb-gutter-md">
        <h2
          id="comm-preview-heading"
          className="font-headline text-headline-sm text-on-surface"
        >
          Department communication preview
        </h2>
        <p className="font-body text-body-sm text-on-surface-variant">
          Exact case brief authorized for the selected department. Restricted fields
          never appear here.
        </p>
      </header>

      <dl className="flex flex-col gap-gutter-sm">
        <div className="rounded-md bg-surface border border-outline-variant p-3 flex flex-col gap-0.5">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Recipient department
          </dt>
          <dd className="font-body text-body-sm text-on-surface">
            {selectedDepartment?.departmentName ?? "No department selected"}
          </dd>
        </div>

        <div className="rounded-md bg-surface border border-outline-variant p-3 flex flex-col gap-0.5">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Purpose of referral
          </dt>
          <dd className="font-body text-body-sm text-on-surface-variant">
            {selectedDepartment?.purpose ?? "Awaiting department selection"}
          </dd>
        </div>

        <div className="rounded-md bg-surface border border-outline-variant p-3 flex flex-col gap-1">
          <dt className="font-label text-label-sm text-primary">
            Approved case information
          </dt>
          <dd className="font-body text-body-sm text-on-surface-variant">
            {selectedDepartment &&
            selectedDepartment.consentState === "granted" &&
            selectedDepartment.approvedInformationSummary.length > 0 ? (
              <ul className="list-disc pl-4 flex flex-col gap-1 text-on-surface">
                {selectedDepartment.approvedInformationSummary.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ul>
            ) : selectedDepartment && selectedDepartment.consentState !== "granted" ? (
              "Disclosure blocked until student consent is granted and verified."
            ) : (
              "Only permission-verified fields will render here."
            )}
          </dd>
        </div>

        <div className="rounded-md bg-error-container/50 border border-outline-variant p-3 flex flex-col gap-1">
          <dt className="font-label text-label-sm text-on-error-container">
            Excluded or redacted information
          </dt>
          <dd className="font-body text-body-sm text-on-surface-variant">
            {selectedDepartment &&
            selectedDepartment.redactedInformationSummary.length > 0
              ? selectedDepartment.redactedInformationSummary.join(", ")
              : "Restricted or unconsented fields are withheld by default."}
          </dd>
        </div>

        <div className="rounded-md bg-surface border border-outline-variant p-3 flex flex-col gap-1">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Authorized attachments
          </dt>
          <dd className="font-body text-body-sm text-on-surface-variant">
            {selectedDepartment &&
            selectedDepartment.consentState === "granted" &&
            selectedDepartment.authorizedAttachments.length > 0
              ? selectedDepartment.authorizedAttachments.join(", ")
              : "None authorized"}
          </dd>
        </div>
      </dl>

      <div className="flex flex-col gap-gutter-xs pt-gutter-xs">
        <label
          htmlFor="preview-coordinator-note"
          className="font-label text-label-sm text-on-surface"
        >
          Coordinator referral note (editable within permission scope)
        </label>
        <textarea
          id="preview-coordinator-note"
          rows={3}
          disabled={!canDraft}
          value={noteDraft}
          onChange={(e) => onChangeNoteDraft(e.target.value)}
          placeholder="Select a department with verified permissions to draft a scoped referral note..."
          className="w-full rounded-md border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
        />
      </div>
    </section>
  );
}
