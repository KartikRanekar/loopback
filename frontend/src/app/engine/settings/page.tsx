"use client";

import React from "react";
import Link from "next/link";
import { useCaseContext } from "@/context/CaseContext";
import { getApiBaseUrl } from "@/services/api/client";
import { buildEngineRoute } from "@/utils/caseUrl";

export default function EngineSettingsPage() {
  const {
    caseId,
    healthStatus,
    healthError,
    casesListError,
    refreshHealth,
    refreshCasesList,
  } = useCaseContext();

  const apiBaseUrl = getApiBaseUrl();

  return (
    <>
      <section className="flex flex-col gap-gutter-xs border-b border-outline-variant pb-gutter-xl max-w-3xl">
        <h1 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
          Engine settings &amp; backend connectivity.
        </h1>
        <p className="font-body text-body-md text-on-surface-variant text-pretty">
          Inspect live connectivity to the separate FastAPI service. No server
          credentials or secrets are exposed in this browser application.
        </p>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-start">
        <section
          aria-labelledby="backend-health-heading"
          className="lg:col-span-7 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
        >
          <header className="flex items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-md">
            <div className="flex flex-col gap-1">
              <h2
                id="backend-health-heading"
                className="font-headline text-headline-sm text-on-surface"
              >
                FastAPI service health
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Configured via <code className="font-mono text-xs">NEXT_PUBLIC_API_BASE_URL</code>
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                void refreshHealth();
                void refreshCasesList();
              }}
              className="px-4 py-2 rounded-full bg-surface border border-outline-variant font-label text-label-sm text-primary hover:bg-primary-container transition-colors duration-state-change"
            >
              Re-check connection
            </button>
          </header>

          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
            <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
              <dt className="font-label text-label-sm text-on-surface-variant">
                Public API Base URL
              </dt>
              <dd className="font-body text-body-sm text-on-surface break-all">
                {apiBaseUrl}
              </dd>
            </div>

            <div className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
              <dt className="font-label text-label-sm text-on-surface-variant">
                Liveness Check (GET /api/v1/health)
              </dt>
              <dd className="font-body text-body-sm text-on-surface">
                {healthStatus ? (
                  <span className="inline-flex items-center gap-1.5 text-primary font-label">
                    <span className="w-2 h-2 rounded-full bg-primary" aria-hidden="true" />
                    Connected ({healthStatus.status} · {healthStatus.environment})
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-error font-label">
                    <span className="w-2 h-2 rounded-full bg-error" aria-hidden="true" />
                    {healthError ? healthError.message : "Checking..."}
                  </span>
                )}
              </dd>
            </div>

            <div className="sm:col-span-2 rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1">
              <dt className="font-label text-label-sm text-on-surface-variant">
                Case Workflow Endpoints Status
              </dt>
              <dd className="font-body text-body-sm text-on-surface-variant">
                {casesListError ? (
                  <span>
                    {casesListError.message} See{" "}
                    <code className="font-mono text-xs">frontend/docs/API_CONTRACT.md</code>{" "}
                    for required case, consent, routing, and follow-through contracts.
                  </span>
                ) : (
                  "Case listing endpoint responded."
                )}
              </dd>
            </div>
          </dl>
        </section>

        <section
          aria-labelledby="governance-boundaries-heading"
          className="lg:col-span-5 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
        >
          <h2
            id="governance-boundaries-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Human oversight &amp; data boundaries
          </h2>
          <ul className="flex flex-col gap-gutter-sm font-body text-body-sm text-on-surface-variant">
            <li className="p-3 rounded-md bg-surface border border-outline-variant">
              Student consent must be recorded directly by the student; coordinators
              cannot toggle or fabricate consent.
            </li>
            <li className="p-3 rounded-md bg-surface border border-outline-variant">
              Referrals, disclosures, and case closure require explicit coordinator
              approval and backend confirmation.
            </li>
            <li className="p-3 rounded-md bg-surface border border-outline-variant">
              Zero fabricated operational data: missing backend endpoints display honest
              unavailable states.
            </li>
          </ul>
          <Link
            href={buildEngineRoute("intake", caseId)}
            className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover w-fit"
          >
            <span>Return to Engine</span>
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              arrow_forward
            </span>
          </Link>
        </section>
      </div>
    </>
  );
}
