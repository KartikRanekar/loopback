import React from "react";
import type { AgentActivityStep } from "@/types/case";

interface ConsentAgentActivityProps {
  statusLabel: string;
  steps: AgentActivityStep[];
}

const DEFAULT_CONSENT_STEPS: AgentActivityStep[] = [
  { id: "retrieved", label: "Permission records retrieved", status: "idle" },
  { id: "evaluated", label: "Departmental data scopes evaluated", status: "idle" },
  { id: "excluded", label: "Unauthorized fields excluded", status: "idle" },
  { id: "missing", label: "Missing consent identified", status: "idle" },
  { id: "generated", label: "Sharing plan generated", status: "idle" },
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

export function ConsentAgentActivity({
  statusLabel,
  steps,
}: ConsentAgentActivityProps) {
  const displaySteps = steps.length > 0 ? steps : DEFAULT_CONSENT_STEPS;

  return (
    <section
      aria-labelledby="consent-activity-heading"
      className="xl:col-span-5 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2
          id="consent-activity-heading"
          className="font-headline text-headline-sm text-on-surface"
        >
          Consent Agent activity
        </h2>
        <span className="px-2.5 py-1 rounded-full bg-surface-container-low text-on-surface-variant font-label text-label-sm">
          {statusLabel || "Idle"}
        </span>
      </header>

      <ol className="flex flex-col gap-gutter-xs">
        {displaySteps.map((step) => {
          const iconMeta = getStepIcon(step.status);
          return (
            <li
              key={step.id}
              className="flex items-center gap-gutter-sm p-2.5 rounded-md bg-surface border border-outline-variant"
            >
              <span
                className={`material-symbols-outlined text-body-md shrink-0 ${iconMeta.colorClass}`}
                aria-hidden="true"
              >
                {iconMeta.icon}
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
