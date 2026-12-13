import React from "react";
import type { RoutingWorkspaceData } from "@/types/case";
import { formatCount } from "@/utils/format";

interface RoutingSummaryStripProps {
  hasCase: boolean;
  summary: RoutingWorkspaceData["summary"] | null;
}

export function RoutingSummaryStrip({
  hasCase,
  summary,
}: RoutingSummaryStripProps) {
  return (
    <section
      aria-label="Routing analysis summary"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-gutter-md"
    >
      <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-md flex flex-col gap-1">
        <span className="font-label text-label-sm text-on-surface-variant">
          Verified requirements
        </span>
        <span className="font-body text-body-md text-on-surface tabular-nums">
          {summary && summary.verifiedRequirementsCount !== null
            ? formatCount(summary.verifiedRequirementsCount)
            : hasCase
            ? "Pending"
            : "Awaiting case"}
        </span>
      </div>

      <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-md flex flex-col gap-1">
        <span className="font-label text-label-sm text-on-surface-variant">
          Recommendations
        </span>
        <span className="font-body text-body-md text-on-surface-variant tabular-nums">
          {formatCount(summary?.recommendationsCount)}
        </span>
      </div>

      <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-md flex flex-col gap-1">
        <span className="font-label text-label-sm text-on-surface-variant">
          Knowledge sources
        </span>
        <span className="font-body text-body-md text-on-surface-variant tabular-nums">
          {summary && summary.knowledgeSourcesCount !== null
            ? `${summary.knowledgeSourcesCount} sources`
            : "None queried"}
        </span>
      </div>

      <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-md flex flex-col gap-1">
        <span className="font-label text-label-sm text-on-surface-variant">
          Routing validation
        </span>
        <span className="font-body text-body-md text-on-surface-variant">
          {summary?.validationStatus ?? "Not run"}
        </span>
      </div>

      <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-md flex flex-col gap-1">
        <span className="font-label text-label-sm text-on-surface-variant">
          Directory freshness
        </span>
        <span className="font-body text-body-md text-on-surface-variant">
          {summary?.directoryFreshness ?? "Unknown"}
        </span>
      </div>
    </section>
  );
}
