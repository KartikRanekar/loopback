import React from "react";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import type { DepartmentRoutingNode, RoutingWorkspaceData } from "@/types/case";

interface RecommendationsAndEvidenceProps {
  nodes: DepartmentRoutingNode[];
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
  consultedSources: RoutingWorkspaceData["consultedSources"];
}

export function RecommendationsAndEvidence({
  nodes,
  selectedNodeId,
  onSelectNode,
  consultedSources,
}: RecommendationsAndEvidenceProps) {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-xl items-start">
      <section
        aria-labelledby="recommendations-heading"
        className="xl:col-span-7 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
      >
        <header className="flex flex-col gap-1 border-b border-outline-variant pb-gutter-md">
          <h2
            id="recommendations-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Prioritized department recommendations
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Ranked by capability fit, policy eligibility, and sharing readiness—without
            fabricated match percentages.
          </p>
        </header>

        {nodes.length === 0 ? (
          <EmptyStateCard
            icon="hub"
            title="No department recommendations yet"
            description="Recommendation cards will display department name, priority, task description, matching rationale, capability, required inputs, dependencies, availability, and sharing readiness."
          />
        ) : (
          <div className="flex flex-col gap-gutter-md">
            {nodes.map((node) => {
              const isSelected = node.id === selectedNodeId;
              return (
                <article
                  key={node.id}
                  className={`rounded-lg border p-gutter-md flex flex-col gap-gutter-sm ${
                    isSelected
                      ? "border-primary bg-secondary-container/40"
                      : "border-outline-variant bg-surface"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                    <div className="flex items-center gap-gutter-sm flex-wrap">
                      <span className="font-label text-label-sm tabular-nums text-primary">
                        #{node.priorityRank}
                      </span>
                      <h3 className="font-headline text-headline-sm text-on-surface">
                        {node.departmentName}
                      </h3>
                      <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm capitalize">
                        {node.role}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => onSelectNode(node.id)}
                      className="px-3 py-1 rounded-full bg-surface-container-lowest border border-outline-variant font-label text-label-sm text-primary hover:bg-primary-container"
                    >
                      {isSelected ? "Inspecting" : "Inspect details"}
                    </button>
                  </div>

                  <p className="font-body text-body-sm text-on-surface">
                    {node.proposedTask}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {node.selectionRationale}
                  </p>

                  <div className="flex flex-wrap items-center gap-gutter-sm font-label text-label-sm text-on-surface-variant pt-gutter-xs border-t border-outline-variant">
                    <span>Availability: {node.availability}</span>
                    <span>·</span>
                    <span>Sharing: {node.sharingReadiness}</span>
                    {node.dependencies.length > 0 ? (
                      <>
                        <span>·</span>
                        <span>Dependencies: {node.dependencies.join(", ")}</span>
                      </>
                    ) : null}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      <section
        aria-labelledby="semantic-explanation-heading"
        className="xl:col-span-5 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
      >
        <header className="flex flex-col gap-1 border-b border-outline-variant pb-gutter-md">
          <h2
            id="semantic-explanation-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Why these departments?
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Traceable semantic matching grounded in the institutional service
            directory and RAG policy knowledge base.
          </p>
        </header>

        {consultedSources.length === 0 ? (
          <div className="rounded-md bg-secondary-container border border-outline-variant p-gutter-md flex flex-col gap-1">
            <span className="font-label text-label-sm text-primary">
              Retrieved institutional sources
            </span>
            <p className="font-body text-body-sm text-on-secondary-container">
              Actual service-directory entries and policy excerpts consulted by the
              Routing Agent will appear here for coordinator inspection.
            </p>
          </div>
        ) : (
          <div className="flex flex-col gap-gutter-sm">
            {consultedSources.map((src, index) => (
              <div
                key={`${src.documentTitle}-${index}`}
                className="rounded-md bg-secondary-container border border-outline-variant p-gutter-md flex flex-col gap-1"
              >
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="font-label text-label-sm text-primary">
                    {src.documentTitle}
                  </span>
                  <span className="font-label text-label-sm text-on-surface-variant">
                    {src.department}
                    {src.effectiveDate ? ` · ${src.effectiveDate}` : ""}
                  </span>
                </div>
                <p className="font-body text-body-sm text-on-secondary-container">
                  {src.excerpt}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
