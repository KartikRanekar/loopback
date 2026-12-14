"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ActionBar,
  CARD,
  DepartmentIcon,
  Icon,
  JourneyFrame,
  PRIMARY_BUTTON,
  SECONDARY_BUTTON,
  Working,
} from "@/components/journey/JourneyFrame";
import { SharingReviewDialog } from "@/components/journey/SharingReviewDialog";
import { ConfirmationDialog } from "@/components/shared/ConfirmationDialog";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import { useJourney } from "@/hooks/useJourney";
import {
  approveSharing,
  decideSharing,
  previewSharing,
  recommendDepartments,
  restartSharing,
  type SharingDecision,
  type SharingDepartment,
  type SharingPlan,
} from "@/services/api/journey";
import { buildEngineRoute } from "@/utils/caseUrl";

function RecommendationCard({
  department,
  selected,
  onToggle,
}: {
  department: SharingDepartment;
  selected: boolean;
  onToggle: () => void;
}) {
  return (
    <li
      className={`${CARD} flex flex-col gap-gutter-md ${
        selected ? "border-primary ring-1 ring-primary" : ""
      }`}
    >
      <div className="flex items-center gap-gutter-md">
        <DepartmentIcon name={department.icon} />
        <h3 className="font-headline text-headline-sm text-on-surface">
          {department.name}
        </h3>
      </div>
      <p className="font-body text-body-md text-on-surface">
        {department.whyRelevant}
      </p>
      <dl className="flex flex-col gap-gutter-sm font-body text-body-sm">
        <div>
          <dt className="text-on-surface-variant">Can help with</dt>
          <dd className="text-on-surface">{department.problemAddressed}</dd>
        </div>
        <div>
          <dt className="text-on-surface-variant">Support it may offer</dt>
          <dd className="text-on-surface">{department.assistance}</dd>
        </div>
      </dl>
      <button
        type="button"
        aria-pressed={selected}
        aria-label={`Select ${department.name}`}
        onClick={onToggle}
        className={`mt-auto ${selected ? PRIMARY_BUTTON : SECONDARY_BUTTON}`}
      >
        <Icon name={selected ? "check_circle" : "add_circle"} />
        {selected ? "Selected" : "Select Department"}
      </button>
    </li>
  );
}

function SharingCard({
  department,
  disabled,
  onDecide,
}: {
  department: SharingDepartment;
  disabled: boolean;
  onDecide?: (decision: SharingDecision) => void;
}) {
  const choice = (decision: SharingDecision, icon: string, label: string) => {
    const chosen = department.decision === decision;
    return (
      <button
        type="button"
        aria-pressed={chosen}
        aria-label={`${label}: ${department.name}`}
        disabled={disabled}
        onClick={() => onDecide?.(decision)}
        className={`flex-1 ${chosen ? PRIMARY_BUTTON : SECONDARY_BUTTON}`}
      >
        <Icon name={chosen ? "check_circle" : icon} />
        {label}
      </button>
    );
  };

  return (
    <li className={`${CARD} flex flex-col gap-gutter-md`}>
      <div className="flex items-center gap-gutter-md">
        <DepartmentIcon name={department.icon} />
        <h3 className="font-headline text-headline-sm text-on-surface">
          {department.name}
        </h3>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg">
        <div className="md:col-span-2 flex flex-col gap-gutter-sm">
          <h4 className="font-label text-label-md text-on-surface-variant">
            What will be shared, and why
          </h4>
          <ul className="flex flex-col gap-gutter-sm">
            {department.items.map((item) => (
              <li key={item.text} className="flex gap-gutter-sm">
                <Icon
                  name="description"
                  className="text-body-lg text-primary shrink-0 mt-0.5"
                />
                <div>
                  <p className="font-body text-body-md text-on-surface">
                    {item.text}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {item.whyRelevant}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <div className="flex flex-col gap-gutter-sm">
          <h4 className="font-label text-label-md text-on-surface-variant">
            How they are expected to help
          </h4>
          <p className="font-body text-body-md text-on-surface">
            {department.expectedHelp}
          </p>
        </div>
      </div>
      {onDecide ? (
        <div className="flex flex-col sm:flex-row gap-gutter-sm pt-gutter-md border-t border-outline-variant">
          {choice("approved", "share", "Yes, Share with this Department")}
          {choice("rejected", "block", "Do Not Share")}
        </div>
      ) : null}
    </li>
  );
}

export function ChooseSupport() {
  const router = useRouter();
  const state = useJourney({
    label: "Finding the right support for you",
    needed: (journey) => !journey.sharing,
    operation: recommendDepartments,
  });
  const { caseId, journey, busy, error, run } = state;
  const plan = journey?.sharing ?? null;

  const [picked, setPicked] = useState<string[]>([]);
  const [isChoosing, setIsChoosing] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [confirmRestart, setConfirmRestart] = useState(false);
  const [finishing, setFinishing] = useState(false);

  // A new plan (first load, another case, or a restart) resets the local choices.
  const planId = plan?.planId;
  useEffect(() => {
    setPicked(
      plan?.departments.filter((d) => d.selected).map((d) => d.departmentId) ?? []
    );
    setIsChoosing(false);
    setIsReviewing(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when the plan changes
  }, [planId]);

  const goToRoadmap = () => router.push(buildEngineRoute("routing", caseId));

  const chooseStep = (sharing: SharingPlan) => (
    <>
      <ul className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-gutter-lg">
        {sharing.departments.map((department) => (
          <RecommendationCard
            key={department.departmentId}
            department={department}
            selected={picked.includes(department.departmentId)}
            onToggle={() =>
              setPicked((current) =>
                current.includes(department.departmentId)
                  ? current.filter((id) => id !== department.departmentId)
                  : [...current, department.departmentId]
              )
            }
          />
        ))}
      </ul>
      <ActionBar
        hint={
          picked.length === 0
            ? "Select the departments you would like help from."
            : `${picked.length} selected. Next, see exactly what each one would receive.`
        }
      >
        <button
          type="button"
          disabled={picked.length === 0 || Boolean(busy)}
          onClick={async () => {
            const next = await run("Preparing what each department needs to know", (id) =>
              previewSharing(id, picked)
            );
            if (next) {
              setIsChoosing(false);
              window.scrollTo({ top: 0 });
            }
          }}
          className={PRIMARY_BUTTON}
        >
          See What Will Be Shared
          <Icon name="arrow_forward" />
        </button>
      </ActionBar>
    </>
  );

  const previewStep = (sharing: SharingPlan) => {
    const selected = sharing.departments.filter((d) => d.selected);
    const waiting = selected.filter((d) => d.decision === "pending").length;
    return (
      <>
        <ul className="flex flex-col gap-gutter-lg">
          {selected.map((department) => (
            <SharingCard
              key={department.departmentId}
              department={department}
              disabled={Boolean(busy)}
              onDecide={(decision) =>
                void run("Saving your choice", (id) =>
                  decideSharing(id, department, decision)
                )
              }
            />
          ))}
        </ul>
        <ActionBar
          hint={
            waiting > 0
              ? `Choose for ${waiting} more ${waiting === 1 ? "department" : "departments"}.`
              : "All choices made. Review them before anything is shared."
          }
        >
          <button
            type="button"
            disabled={Boolean(busy)}
            onClick={() => setIsChoosing(true)}
            className={SECONDARY_BUTTON}
          >
            Change departments
          </button>
          <button
            type="button"
            disabled={waiting > 0 || Boolean(busy)}
            onClick={() => setIsReviewing(true)}
            className={PRIMARY_BUTTON}
          >
            Review Sharing Plan
          </button>
        </ActionBar>
        {isReviewing ? (
          <SharingReviewDialog
            departments={selected}
            isSubmitting={Boolean(busy) || finishing}
            errorMessage={error?.message ?? null}
            onClose={() => setIsReviewing(false)}
            onApprove={async () => {
              setFinishing(true);
              const next = await run("Saving your sharing plan", (id) =>
                approveSharing(id, sharing.planId)
              );
              if (next) goToRoadmap();
              setFinishing(false);
            }}
          />
        ) : null}
      </>
    );
  };

  const approvedStep = (sharing: SharingPlan) => {
    const approved = sharing.departments.filter((d) => d.decision === "approved");
    const declined = sharing.departments.filter((d) => d.decision === "rejected");
    return (
      <>
        <ul className="flex flex-col gap-gutter-lg">
          {approved.map((department) => (
            <SharingCard
              key={department.departmentId}
              department={department}
              disabled
            />
          ))}
        </ul>
        {declined.length > 0 ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            You chose not to share with {declined.map((d) => d.name).join(", ")}.
          </p>
        ) : null}
        <ActionBar
          hint={`You approved sharing with ${approved.length} ${
            approved.length === 1 ? "department" : "departments"
          }.`}
        >
          <button
            type="button"
            disabled={Boolean(busy)}
            onClick={() => setConfirmRestart(true)}
            className={SECONDARY_BUTTON}
          >
            Change my choices
          </button>
          <button type="button" onClick={goToRoadmap} className={PRIMARY_BUTTON}>
            Continue to Support Roadmap
            <Icon name="arrow_forward" />
          </button>
        </ActionBar>
        <ConfirmationDialog
          open={confirmRestart}
          title="Change your choices?"
          description="Your current approval stops straight away, and you will need a new roadmap. Your earlier choices are kept on record."
          confirmLabel="Yes, change my choices"
          cancelLabel="Keep my choices"
          isSubmitting={Boolean(busy)}
          onCancel={() => setConfirmRestart(false)}
          onConfirm={async () => {
            await run("Reopening your choices", restartSharing);
            setConfirmRestart(false);
          }}
        />
      </>
    );
  };

  const isPreview = plan?.status === "proposed" && !isChoosing;
  const subtitle =
    plan?.status === "approved"
      ? "Your sharing choices are saved."
      : isPreview
      ? "Here is exactly what each department would receive. You decide, one by one."
      : "These departments can help with what you told us. Pick the ones you want.";

  return (
    <JourneyFrame
      stage="permissions"
      title="Choose Your Support"
      subtitle={subtitle}
      help="Pick the departments you want help from. You then see the few details each one would receive, and say yes or no for each. Nothing is shared until you approve the final plan."
      state={state}
    >
      {({ problemSummary, sharing }) => {
        // Saving one choice is instant, so only engine work replaces the page.
        const preparing =
          busy && (!sharing || (sharing.status !== "approved" && !isPreview));
        if (preparing) return <Working label={busy} />;
        if (!sharing) return null;
        if (sharing.departments.length === 0) {
          return (
            <EmptyStateCard
              icon="support_agent"
              title="No matching department yet"
              description="Your coordinator can help you find the right support."
            />
          );
        }
        return (
          <>
            {sharing.status !== "approved" && !isPreview ? (
              <p className="rounded-lg bg-secondary-container border border-outline-variant p-gutter-md font-body text-body-md text-on-surface">
                <span className="font-label text-label-md">What we understood: </span>
                {problemSummary}
              </p>
            ) : null}
            {sharing.status === "approved"
              ? approvedStep(sharing)
              : isPreview
              ? previewStep(sharing)
              : chooseStep(sharing)}
          </>
        );
      }}
    </JourneyFrame>
  );
}
