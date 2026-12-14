"use client";

import React from "react";
import Link from "next/link";
import type { EngineStage } from "@/types/case";
import { buildEngineRoute } from "@/utils/caseUrl";

interface StageStepperProps {
  currentStage: EngineStage;
  caseId: string | null;
}

const STAGES: Array<{ key: EngineStage; number: number; label: string }> = [
  { key: "intake", number: 1, label: "Understand" },
  { key: "permissions", number: 2, label: "Choose support" },
  { key: "routing", number: 3, label: "Support roadmap" },
  { key: "follow-through", number: 4, label: "Timeline & outcome" },
];

export function StageStepper({ currentStage, caseId }: StageStepperProps) {
  const currentIndex = STAGES.findIndex((s) => s.key === currentStage);

  return (
    <ol
      aria-label="Case workflow stages"
      className="grid grid-cols-2 md:grid-cols-4 gap-gutter-sm"
    >
      {STAGES.map((stage, idx) => {
        const isCurrent = stage.key === currentStage;
        const isCompleted = idx < currentIndex;

        return (
          <li key={stage.key}>
            <Link
              href={buildEngineRoute(stage.key, caseId)}
              aria-current={isCurrent ? "step" : undefined}
              className={`h-full flex items-center gap-gutter-sm px-gutter-md py-2.5 rounded-md border transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                isCurrent
                  ? "bg-primary-container border-primary/20 text-on-primary-container"
                  : isCompleted
                  ? "bg-surface-container-lowest border-outline-variant text-on-surface hover:bg-surface-container-low"
                  : "bg-surface-container-lowest border-outline-variant text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
              }`}
            >
              {isCurrent ? (
                <span className="w-6 h-6 rounded-full bg-primary text-on-primary flex items-center justify-center font-label text-label-sm tabular-nums shrink-0">
                  {stage.number}
                </span>
              ) : isCompleted ? (
                <span className="w-6 h-6 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
                  <span className="material-symbols-outlined text-body-sm" aria-hidden="true">
                    check
                  </span>
                </span>
              ) : (
                <span className="w-6 h-6 rounded-full bg-surface-container-low text-on-surface-variant flex items-center justify-center font-label text-label-sm tabular-nums shrink-0">
                  {stage.number}
                </span>
              )}
              <span className="font-label text-label-md">{stage.label}</span>
            </Link>
          </li>
        );
      })}
    </ol>
  );
}
