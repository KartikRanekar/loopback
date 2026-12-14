"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  CARD,
  Icon,
  JourneyFrame,
  PRIMARY_BUTTON,
  Working,
} from "@/components/journey/JourneyFrame";
import { RoadmapFlow } from "@/components/journey/RoadmapFlow";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import { FeedbackBanner } from "@/components/shared/FeedbackBanner";
import { useJourney } from "@/hooks/useJourney";
import { ApiError } from "@/services/api/client";
import {
  emailOutcome,
  generateOutcome,
  type Journey,
  type Outcome,
  type Roadmap,
} from "@/services/api/journey";
import { buildEngineRoute } from "@/utils/caseUrl";
import { formatDay } from "@/utils/roadmapLayout";

const PHASE: Record<Outcome["phase"], { label: string; note: string; icon: string }> = {
  planned: {
    label: "Planned",
    note: "This is the plan. No department has reported any work yet.",
    icon: "event",
  },
  in_progress: {
    label: "In progress",
    note: "Some work has started. Only results recorded by a department are listed as done.",
    icon: "autorenew",
  },
  completed: {
    label: "Completed",
    note: "Every department has recorded its work as completed.",
    icon: "verified",
  },
};

function Progress({ roadmap }: { roadmap: Roadmap }) {
  const total = roadmap.actions.length;
  return (
    <div className="flex flex-col gap-gutter-sm">
      <p className="font-label text-label-lg text-on-surface">
        {roadmap.completedCount} of {total} steps completed
        {roadmap.inProgressCount > 0 ? `, ${roadmap.inProgressCount} in progress` : ""}
      </p>
      <div
        role="progressbar"
        aria-label="Overall progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={roadmap.completedCount}
        className="h-2 rounded-full bg-outline-variant overflow-hidden"
      >
        <div
          className="h-full rounded-full bg-primary"
          style={{ width: `${(roadmap.completedCount / total) * 100}%` }}
        />
      </div>
    </div>
  );
}

function TextList({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="flex flex-col gap-gutter-sm">
      <h3 className="font-label text-label-lg text-on-surface">{title}</h3>
      <ul className="list-disc pl-5 flex flex-col gap-1 font-body text-body-md text-on-surface">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function OutcomeCard({ outcome, timeZone }: { outcome: Outcome; timeZone: string }) {
  const phase = PHASE[outcome.phase];
  return (
    <div className={`${CARD} flex flex-col gap-gutter-lg`}>
      <div className="flex items-start gap-gutter-sm rounded-md bg-secondary-container p-gutter-md">
        <Icon name={phase.icon} className="text-body-lg text-primary shrink-0" />
        <p className="font-body text-body-sm text-on-surface">
          <span className="font-label text-label-md">{phase.label}. </span>
          {phase.note}
        </p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
        <div className="flex flex-col gap-gutter-sm">
          <h3 className="font-label text-label-lg text-on-surface">Your situation</h3>
          <p className="font-body text-body-md text-on-surface">{outcome.problem}</p>
        </div>
        <div className="flex flex-col gap-gutter-sm">
          <h3 className="font-label text-label-lg text-on-surface">
            How you will be supported
          </h3>
          <p className="font-body text-body-md text-on-surface">
            {outcome.supportPathway}
          </p>
        </div>
        <TextList
          title="Who is involved"
          items={outcome.departments.map((d) => `${d.name}: ${d.work.join(", ")}`)}
        />
        <TextList title="Next steps" items={outcome.nextSteps} />
      </div>
      {outcome.verifiedResults.length > 0 ? (
        <TextList
          title="Completed so far"
          items={outcome.verifiedResults.map(
            (r) =>
              `${r.department}: ${r.result} (recorded ${formatDay(r.completedAt, timeZone)})`
          )}
        />
      ) : null}
      <TextList title="Good to know" items={outcome.goodToKnow} />
    </div>
  );
}

function EmailSolution({
  journey,
  onUpdate,
}: {
  journey: Journey;
  onUpdate: (next: Journey) => void;
}) {
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const outcomeId = journey.outcome?.outcomeId;
  useEffect(() => setProblem(null), [outcomeId]);

  const confirmed = journey.email?.status === "sent" && !problem;
  const sending = isSending || journey.email?.status === "sending";

  const send = async () => {
    setProblem(null);
    setIsSending(true);
    try {
      onUpdate(await emailOutcome(journey.caseId));
    } catch (error) {
      // Without an answer from the backend, the email may or may not have gone out.
      setProblem(
        error instanceof ApiError && error.errorCode
          ? error.message
          : "We could not confirm that your email was sent. Please check your inbox, then try again later."
      );
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="flex flex-col gap-gutter-md">
      {problem ? <FeedbackBanner tone="error" message={problem} /> : null}
      {!problem && !sending && journey.email?.status === "failed" ? (
        <FeedbackBanner
          tone="error"
          message="Email could not be sent. Please try again later."
        />
      ) : null}
      {confirmed ? (
        <FeedbackBanner
          tone="success"
          message={`Email sent successfully to ${journey.maskedEmail}.`}
        />
      ) : null}
      <div className="flex flex-col sm:flex-row sm:items-center gap-gutter-md">
        <button
          type="button"
          disabled={sending || confirmed}
          onClick={() => void send()}
          className={PRIMARY_BUTTON}
        >
          <Icon name={confirmed ? "check_circle" : "mail"} />
          {sending ? "Sending..." : confirmed ? "Sent" : "Email Me This Solution"}
        </button>
        <p className="font-body text-body-sm text-on-surface-variant">
          {journey.maskedEmail
            ? `Goes to ${journey.maskedEmail}.`
            : "No email address is saved for your case yet. Your coordinator can add one."}
        </p>
      </div>
    </div>
  );
}

export function CaseTimeline() {
  const state = useJourney({
    label: "Writing your support outcome",
    needed: (journey) =>
      journey.roadmap?.status === "approved" && !journey.outcome,
    operation: generateOutcome,
  });
  const { caseId, busy, run } = state;

  return (
    <JourneyFrame
      stage="follow-through"
      title="Your Case Timeline & Outcome"
      subtitle="Follow each step and see what the plan means for you."
      help="Dates marked planned are estimates. A step shows as in progress or completed only after the department itself records it."
      state={state}
    >
      {(journey) => {
        const { roadmap, outcome, timezone } = journey;
        if (roadmap?.status !== "approved") {
          const ready = journey.sharing?.status === "approved";
          return (
            <EmptyStateCard
              icon="timeline"
              title="Your timeline starts with an approved roadmap"
              description="Approve your support plan, and every step will appear here with dates."
              action={
                <Link
                  href={buildEngineRoute(ready ? "routing" : "permissions", caseId)}
                  className={PRIMARY_BUTTON}
                >
                  {ready ? "Go to Your Support Roadmap" : "Choose Your Support"}
                </Link>
              }
            />
          );
        }
        return (
          <>
            <section
              aria-label="Case timeline"
              className={`${CARD} flex flex-col gap-gutter-lg`}
            >
              <Progress roadmap={roadmap} />
              <RoadmapFlow
                key={roadmap.roadmapId}
                roadmap={roadmap}
                timeZone={timezone}
              />
            </section>
            <section className="flex flex-col gap-gutter-md">
              <h2 className="font-headline text-headline-md text-on-surface">
                Your Support Outcome
              </h2>
              {outcome ? (
                <>
                  <OutcomeCard outcome={outcome} timeZone={timezone} />
                  <EmailSolution
                    journey={journey}
                    onUpdate={(next) =>
                      void run("Updating your case", () => Promise.resolve(next))
                    }
                  />
                </>
              ) : busy ? (
                <Working label={busy} />
              ) : null}
            </section>
          </>
        );
      }}
    </JourneyFrame>
  );
}
