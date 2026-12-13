import React from "react";
import type { ConsentRecord, ConsentState } from "@/types/case";
import { formatTimestamp } from "@/utils/format";

interface ConsentStatusPanelProps {
  consentRecord: ConsentRecord | null;
}

const CONSENT_BADGE_MAP: Record<ConsentState, { label: string; style: string }> = {
  requested: {
    label: "Permission requested",
    style: "bg-surface-container-low border border-outline-variant text-on-surface-variant",
  },
  granted: {
    label: "Permission granted",
    style: "bg-primary-container text-on-primary-container",
  },
  denied: {
    label: "Permission denied",
    style: "bg-error-container text-on-error-container",
  },
  expired: {
    label: "Permission expired",
    style: "bg-tertiary-container text-on-tertiary-container",
  },
  awaiting_verification: {
    label: "Permission awaiting verification",
    style: "bg-secondary-container text-on-secondary-container",
  },
};

export function ConsentStatusPanel({ consentRecord }: ConsentStatusPanelProps) {
  const badge = consentRecord
    ? CONSENT_BADGE_MAP[consentRecord.state]
    : {
        label: "Awaiting verification",
        style: "bg-tertiary-container text-on-tertiary-container",
      };

  return (
    <section
      aria-labelledby="consent-status-heading"
      className="xl:col-span-7 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-md">
        <div className="flex items-center gap-gutter-sm">
          <div className="w-9 h-9 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
              verified_user
            </span>
          </div>
          <div className="flex flex-col">
            <h2
              id="consent-status-heading"
              className="font-headline text-headline-sm text-on-surface"
            >
              Student consent status
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Recorded directly from student authorization—never coordinator-manufactured.
            </p>
          </div>
        </div>

        <span className={`px-3 py-1 rounded-full font-label text-label-sm ${badge.style}`}>
          {badge.label}
        </span>
      </header>

      <dl className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Overall consent status
          </dt>
          <dd className="font-body text-body-md text-on-surface">
            {consentRecord?.overallStatus ?? "No consent record retrieved"}
          </dd>
        </div>
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Permission source
          </dt>
          <dd className="font-body text-body-md text-on-surface-variant">
            {consentRecord?.source ?? "Pending student authorization"}
          </dd>
        </div>
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Consent date &amp; timestamp
          </dt>
          <dd className="font-body text-body-md text-on-surface-variant tabular-nums">
            {formatTimestamp(consentRecord?.recordedAt)}
          </dd>
        </div>
        <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Scope &amp; expiry / withdrawal
          </dt>
          <dd className="font-body text-body-md text-on-surface-variant">
            {consentRecord?.scopeSummary
              ? consentRecord.expiresOrWithdrawnAt
                ? `${consentRecord.scopeSummary} (${formatTimestamp(
                    consentRecord.expiresOrWithdrawnAt
                  )})`
                : consentRecord.scopeSummary
              : "Not yet scoped"}
          </dd>
        </div>
      </dl>

      <div className="flex flex-col gap-gutter-sm pt-gutter-xs">
        <span className="font-label text-label-sm text-on-surface-variant">
          Recognized permission states
        </span>
        <div className="flex flex-wrap items-center gap-gutter-xs">
          <span className="px-2.5 py-1 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant">
            Permission requested
          </span>
          <span className="px-2.5 py-1 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
            Permission granted
          </span>
          <span className="px-2.5 py-1 rounded-full bg-error-container text-on-error-container font-label text-label-sm">
            Permission denied
          </span>
          <span className="px-2.5 py-1 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-sm">
            Permission expired
          </span>
          <span className="px-2.5 py-1 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-sm">
            Permission awaiting verification
          </span>
        </div>
      </div>
    </section>
  );
}
