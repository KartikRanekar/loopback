"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ActionBar,
  CARD,
  DepartmentIcon,
  Icon,
  JourneyFrame,
  PRIMARY_BUTTON,
  Working,
} from "@/components/journey/JourneyFrame";
import { RoadmapFlow } from "@/components/journey/RoadmapFlow";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import { useJourney } from "@/hooks/useJourney";
import {
  approveRoadmap,
  generateRoadmap,
  type RoadmapAction,
} from "@/services/api/journey";
import { buildEngineRoute } from "@/utils/caseUrl";
import { formatWorkingDays } from "@/utils/roadmapLayout";

function DepartmentPlanCard({ actions }: { actions: RoadmapAction[] }) {
  const [first] = actions;
  const facts = (action: RoadmapAction): Array<[string, string]> => [
    ["What it will do", action.description],
    ["How this will help", action.howItHelps],
    ["Expected outcome", action.expectedOutcome],
    ["Estimated duration", formatWorkingDays(action.estimatedDays)],
    ["Expected deliverable", action.deliverable],
  ];
  return (
    <li className={`${CARD} flex flex-col gap-gutter-md`}>
      <div className="flex items-center gap-gutter-md">
        <DepartmentIcon name={first.icon} />
        <h3 className="font-headline text-headline-sm text-on-surface">
          {first.departmentName}
        </h3>
      </div>
      {actions.map((action) => (
        <section
          key={action.key}
          aria-label={action.title}
          className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md"
        >
          <h4 className="font-label text-label-lg text-on-surface">{action.title}</h4>
          <dl className="flex flex-col gap-gutter-sm font-body text-body-sm">
            {facts(action).map(([term, value]) => (
              <div key={term}>
                <dt className="text-on-surface-variant">{term}</dt>
                <dd className="text-on-surface">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
    </li>
  );
}

export function SupportRoadmap() {
  const router = useRouter();
  const state = useJourney({
    label: "Building your support roadmap",
    needed: (journey) =>
      journey.sharing?.status === "approved" && !journey.roadmap,
    operation: generateRoadmap,
  });
  const { caseId, busy, run } = state;
  const goToTimeline = () =>
    router.push(buildEngineRoute("follow-through", caseId));

  return (
    <JourneyFrame
      stage="routing"
      title="Your Support Roadmap"
      subtitle="How the departments you approved will work together to help you."
      help="The map reads from left to right, from your situation to the result you are working towards. Select any step to read more. Dates are set when you approve the plan."
      state={state}
    >
      {({ sharing, roadmap, timezone }) => {
        if (sharing?.status !== "approved") {
          return (
            <EmptyStateCard
              icon="alt_route"
              title="Choose your support first"
              description="Your roadmap is built from the departments you agree to share with."
              action={
                <Link
                  href={buildEngineRoute("permissions", caseId)}
                  className={PRIMARY_BUTTON}
                >
                  Choose Your Support
                </Link>
              }
            />
          );
        }
        if (!roadmap) return busy ? <Working label={busy} /> : null;

        const departments = new Map<string, RoadmapAction[]>();
        for (const action of roadmap.actions) {
          const list = departments.get(action.departmentId) ?? [];
          departments.set(action.departmentId, [...list, action]);
        }
        const approved = roadmap.status === "approved";
        return (
          <>
            <section aria-label="Connected roadmap" className={CARD}>
              <RoadmapFlow
                key={roadmap.roadmapId}
                roadmap={roadmap}
                timeZone={timezone}
              />
            </section>
            <section className="flex flex-col gap-gutter-md">
              <h2 className="font-headline text-headline-md text-on-surface">
                What each department will do
              </h2>
              <ul className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-gutter-lg items-start">
                {Array.from(departments).map(([id, actions]) => (
                  <DepartmentPlanCard key={id} actions={actions} />
                ))}
              </ul>
            </section>
            <ActionBar
              hint={
                approved
                  ? "You approved this plan."
                  : `About ${formatWorkingDays(roadmap.totalWorkingDays)} in total. This is an estimate.`
              }
            >
              <button
                type="button"
                disabled={Boolean(busy)}
                onClick={async () => {
                  if (
                    approved ||
                    (await run("Saving your plan", (id) => approveRoadmap(id, roadmap)))
                  ) {
                    goToTimeline();
                  }
                }}
                className={PRIMARY_BUTTON}
              >
                {busy
                  ? "Approving..."
                  : approved
                  ? "Continue to Follow Through"
                  : "Approve All Support Plan & Continue to Follow Through"}
                <Icon name="arrow_forward" />
              </button>
            </ActionBar>
          </>
        );
      }}
    </JourneyFrame>
  );
}
