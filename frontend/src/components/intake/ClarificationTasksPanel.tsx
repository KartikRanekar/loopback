"use client";

import React, { useState } from "react";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import type { ClarificationTask } from "@/types/case";

interface ClarificationTasksPanelProps {
  tasks: ClarificationTask[];
  isSubmitting: boolean;
  onVerifyTask: (taskId: string, note: string) => void;
  onRequestTaskClarification: (taskId: string, message: string) => void;
}

export function ClarificationTasksPanel({
  tasks,
  isSubmitting,
  onVerifyTask,
  onRequestTaskClarification,
}: ClarificationTasksPanelProps) {
  const [notesByTaskId, setNotesByTaskId] = useState<Record<string, string>>({});

  const verifiedCount = tasks.filter((t) => t.status === "verified").length;

  return (
    <section
      aria-labelledby="missing-info-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="flex flex-col gap-1">
          <h2
            id="missing-info-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Clarification tasks
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Review why each detail is needed, enter missing context, mark verified,
            or request student clarification.
          </p>
        </div>
        <span className="px-3 py-1 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant tabular-nums">
          {verifiedCount} / {tasks.length} verified
        </span>
      </header>

      {tasks.length === 0 ? (
        <EmptyStateCard
          icon="checklist"
          title="No clarification tasks yet"
          description="When the Intake Agent identifies missing context required for departmental routing, each item will appear here as an actionable task."
        />
      ) : (
        <div className="flex flex-col gap-gutter-md">
          {tasks.map((task) => {
            const noteVal =
              notesByTaskId[task.id] ?? task.coordinatorNote ?? "";
            const isVerified = task.status === "verified";

            return (
              <div
                key={task.id}
                className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                  <span className="font-label text-label-md text-on-surface">
                    {task.fieldLabel}
                  </span>
                  <span
                    className={`px-2.5 py-0.5 rounded-full font-label text-label-sm ${
                      isVerified
                        ? "bg-primary-container text-on-primary-container"
                        : "bg-tertiary-container text-on-tertiary-container"
                    }`}
                  >
                    {task.status.replace(/_/g, " ")}
                  </span>
                </div>

                <p className="font-body text-body-sm text-on-surface-variant">
                  {task.reason}
                </p>

                <div className="flex flex-col gap-gutter-xs">
                  <label
                    htmlFor={`clarification-note-${task.id}`}
                    className="font-label text-label-sm text-on-surface"
                  >
                    Coordinator context / verification note
                  </label>
                  <input
                    id={`clarification-note-${task.id}`}
                    type="text"
                    value={noteVal}
                    onChange={(e) =>
                      setNotesByTaskId((prev) => ({
                        ...prev,
                        [task.id]: e.target.value,
                      }))
                    }
                    placeholder="Enter verified detail or clarification message..."
                    className="w-full rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-gutter-sm pt-gutter-xs">
                  <button
                    type="button"
                    disabled={isSubmitting || isVerified}
                    onClick={() => onVerifyTask(task.id, noteVal)}
                    className="px-3.5 py-1.5 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover disabled:opacity-50 disabled:pointer-events-none"
                  >
                    {isVerified ? "Verified" : "Mark verified"}
                  </button>
                  <button
                    type="button"
                    disabled={isSubmitting || !noteVal.trim()}
                    onClick={() => onRequestTaskClarification(task.id, noteVal.trim())}
                    className="px-3.5 py-1.5 rounded-full bg-surface-container-lowest border border-outline-variant text-primary font-label text-label-sm hover:bg-primary-container disabled:opacity-50 disabled:pointer-events-none"
                  >
                    Request student clarification
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
