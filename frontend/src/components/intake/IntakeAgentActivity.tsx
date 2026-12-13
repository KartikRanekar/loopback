import React from "react";
import type { AgentActivityStep } from "@/types/case";

interface IntakeAgentActivityProps {
  statusLabel: string;
  steps: AgentActivityStep[];
  extractionEvidence: string[];
}

const DEFAULT_STEPS: AgentActivityStep[] = [
  {
    id: "received",
    label: "Query received",
    description: "Waiting for student concern submission or case selection.",
    status: "idle",
  },
  {
    id: "extracted",
    label: "Information extracted",
    description: "Separates direct student statements from inferred support needs.",
    status: "idle",
  },
  {
    id: "structured",
    label: "Structured case generated",
    description: "Populates summary, deadlines, and missing-information tasks.",
    status: "idle",
  },
  {
    id: "review",
    label: "Coordinator review required",
    description: "Human verification is mandatory before proceeding to Permissions.",
    status: "idle",
  },
];

function getStepIcon(status: AgentActivityStep["status"]): {
  icon: string;
  colorClass: string;
} {
  switch (status) {
    case "completed":
      return { icon: "check_circle", colorClass: "text-primary" };
    case "in_progress":
      return { icon: "progress_activity", colorClass: "text-primary animate-spin" };
    case "blocked":
      return { icon: "pending", colorClass: "text-on-tertiary-container" };
    case "error":
      return { icon: "error", colorClass: "text-error" };
    default:
      return { icon: "radio_button_unchecked", colorClass: "text-outline" };
  }
}

export function IntakeAgentActivity({
  statusLabel,
  steps,
  extractionEvidence,
}: IntakeAgentActivityProps) {
  const displaySteps = steps.length > 0 ? steps : DEFAULT_STEPS;

  return (
    <section
      aria-labelledby="agent-activity-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2
          id="agent-activity-heading"
          className="font-headline text-headline-sm text-on-surface"
        >
          Intake Agent activity
        </h2>
        <span className="px-2.5 py-1 rounded-full bg-surface-container-low text-on-surface-variant font-label text-label-sm">
          {statusLabel || "Idle"}
        </span>
      </header>

      <ol className="flex flex-col gap-gutter-sm">
        {displaySteps.map((step) => {
          const iconMeta = getStepIcon(step.status);
          return (
            <li
              key={step.id}
              className="flex items-start gap-gutter-sm p-3 rounded-md bg-surface border border-outline-variant"
            >
              <span
                className={`material-symbols-outlined text-body-lg shrink-0 mt-0.5 ${iconMeta.colorClass}`}
                aria-hidden="true"
              >
                {iconMeta.icon}
              </span>
              <div className="flex flex-col gap-0.5 min-w-0">
                <span className="font-label text-label-md text-on-surface">
                  {step.label}
                </span>
                {step.description ? (
                  <span className="font-body text-body-sm text-on-surface-variant">
                    {step.description}
                  </span>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>

      <div className="rounded-md bg-secondary-container border border-outline-variant p-gutter-md flex flex-col gap-1">
        <span className="font-label text-label-sm text-primary">
          Extraction evidence
        </span>
        {extractionEvidence.length > 0 ? (
          <ul className="flex flex-col gap-1 font-body text-body-sm text-on-secondary-container list-disc pl-4">
            {extractionEvidence.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : (
          <p className="font-body text-body-sm text-on-secondary-container">
            Source-span citations and coordinator verification notes will appear here
            once case analysis runs.
          </p>
        )}
      </div>
    </section>
  );
}
