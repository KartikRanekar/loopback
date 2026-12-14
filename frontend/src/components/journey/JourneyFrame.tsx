"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useEngineHelpPanel } from "@/components/layout/EngineShell";
import { HelpGuidanceCallout } from "@/components/layout/HelpGuidanceCallout";
import { StageStepper } from "@/components/layout/StageStepper";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import { FeedbackBanner } from "@/components/shared/FeedbackBanner";
import type { JourneyState } from "@/hooks/useJourney";
import { saveStudentAccessCode, type Journey } from "@/services/api/journey";
import type { EngineStage } from "@/types/case";
import { buildEngineRoute } from "@/utils/caseUrl";

export const PRIMARY_BUTTON =
  "inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded-full bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none";

export const SECONDARY_BUTTON =
  "inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded-full bg-surface-container-lowest text-on-surface border border-outline-variant font-label text-label-lg transition-colors duration-state-change hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:pointer-events-none";

export const CARD =
  "bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg";

export function Icon({
  name,
  className = "",
}: {
  name: string;
  className?: string;
}) {
  return (
    <span className={`material-symbols-outlined ${className}`} aria-hidden="true">
      {name}
    </span>
  );
}

export function DepartmentIcon({ name }: { name: string }) {
  return (
    <span className="w-11 h-11 rounded-md bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
      <Icon name={name} className="text-headline-md" />
    </span>
  );
}

export function Working({ label }: { label: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`${CARD} flex items-center gap-gutter-md`}
    >
      <Icon
        name="progress_activity"
        className="text-headline-md text-primary animate-spin"
      />
      <div className="flex flex-col gap-1">
        <p className="font-label text-label-lg text-on-surface">{label}</p>
        <p className="font-body text-body-sm text-on-surface-variant">
          This usually takes a few seconds, and up to a minute when it is busy.
        </p>
      </div>
    </div>
  );
}

/** Keeps the main action within reach while the page scrolls. */
export function ActionBar({
  hint,
  children,
}: {
  hint: string;
  children: React.ReactNode;
}) {
  return (
    <div className="sticky bottom-0 z-20 -mx-gutter-lg md:mx-0 bg-surface-container-lowest border border-outline-variant md:rounded-xl px-gutter-lg py-gutter-md shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-gutter-md">
      <p
        className="font-body text-body-sm text-on-surface-variant"
        aria-live="polite"
      >
        {hint}
      </p>
      <div className="flex flex-col sm:flex-row gap-gutter-sm md:shrink-0">
        {children}
      </div>
    </div>
  );
}

function AccessCodeForm({ onSaved }: { onSaved: () => void }) {
  const [code, setCode] = useState("");
  return (
    <form
      className={`${CARD} flex flex-col gap-gutter-md max-w-lg`}
      onSubmit={(event) => {
        event.preventDefault();
        if (!code.trim()) return;
        saveStudentAccessCode(code);
        onSaved();
      }}
    >
      <label
        htmlFor="student-access-code"
        className="font-label text-label-lg text-on-surface"
      >
        Enter your access code to open your case
      </label>
      <input
        id="student-access-code"
        type="password"
        autoComplete="off"
        value={code}
        onChange={(event) => setCode(event.target.value)}
        className="w-full rounded-md border border-outline-variant bg-surface px-3 py-2 font-body text-body-md text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
      />
      <p className="font-body text-body-sm text-on-surface-variant">
        Your school gives you this code. It is forgotten when you close this tab.
      </p>
      <button type="submit" disabled={!code.trim()} className={PRIMARY_BUTTON}>
        Open my case
      </button>
    </form>
  );
}

interface JourneyFrameProps {
  stage: EngineStage;
  title: string;
  subtitle: string;
  help: string;
  state: JourneyState;
  /** Rendered only once the backend has returned a case that is ready for support. */
  children: (journey: Journey) => React.ReactNode;
}

export function JourneyFrame({
  stage,
  title,
  subtitle,
  help,
  state,
  children,
}: JourneyFrameProps) {
  const { helpOpen, setHelpOpen } = useEngineHelpPanel();
  const { caseId, journey, isLoading, error, reload } = state;

  let content: React.ReactNode;
  if (!caseId) {
    content = (
      <EmptyStateCard
        icon="folder_open"
        title="No case is open"
        description="Choose your case from the menu at the top, or start a new request."
        action={
          <Link href="/#query-inbox" className={PRIMARY_BUTTON}>
            Start a new request
          </Link>
        }
      />
    );
  } else if (error?.status === 401) {
    content = <AccessCodeForm onSaved={() => void reload()} />;
  } else if (journey && !journey.caseReady) {
    content = (
      <EmptyStateCard
        icon="hourglass_top"
        title="Your case is still being reviewed"
        description="You can choose your support as soon as the review is finished."
        action={
          <Link
            href={buildEngineRoute("intake", caseId)}
            className={PRIMARY_BUTTON}
          >
            Go to the review
          </Link>
        }
      />
    );
  } else {
    content = (
      <>
        {error ? (
          <FeedbackBanner
            tone="error"
            message={error.message}
            onRetry={() => void reload()}
            retryLabel="Try again"
          />
        ) : null}
        {isLoading && !journey ? <Working label="Opening your case" /> : null}
        {journey ? children(journey) : null}
      </>
    );
  }

  return (
    <>
      <section className="flex flex-col gap-gutter-lg border-b border-outline-variant pb-gutter-lg">
        <div className="flex flex-col gap-gutter-xs max-w-2xl">
          <h1 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            {title}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            {subtitle}
          </p>
        </div>
        <StageStepper currentStage={stage} caseId={caseId} />
      </section>
      <HelpGuidanceCallout
        open={helpOpen}
        icon="info"
        title="How this works"
        body={help}
        onClose={() => setHelpOpen(false)}
      />
      {content}
    </>
  );
}
