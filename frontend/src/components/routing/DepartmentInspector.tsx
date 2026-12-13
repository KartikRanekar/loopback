import React from "react";
import type { DepartmentRoutingNode } from "@/types/case";

interface DepartmentInspectorProps {
  node: DepartmentRoutingNode | null;
  highlightSchema: boolean;
}

export function DepartmentInspector({
  node,
  highlightSchema,
}: DepartmentInspectorProps) {
  const rows: Array<{ key: string; label: string; value: string }> = [
    {
      key: "A",
      label: "A. Department identity",
      value: node ? `${node.departmentName} (${node.role})` : "—",
    },
    {
      key: "B",
      label: "B. Selection rationale",
      value: node?.selectionRationale || "—",
    },
    {
      key: "C",
      label: "C. Requirement addressed",
      value: node?.requirementAddressed || "—",
    },
    {
      key: "D",
      label: "D. Proposed task",
      value: node?.proposedTask || "—",
    },
    {
      key: "E",
      label: "E. Information shared",
      value:
        node && node.permittedInformation.length > 0
          ? node.permittedInformation.join(", ")
          : "—",
    },
    {
      key: "F",
      label: "F. Policy / directory evidence",
      value:
        node && node.policyEvidence.length > 0
          ? node.policyEvidence
              .map(
                (ev) =>
                  `${ev.sourceDocument}${ev.section ? ` (${ev.section})` : ""}: ${ev.excerpt}`
              )
              .join(" | ")
          : "—",
    },
    {
      key: "G",
      label: "G. Availability & ownership",
      value: node
        ? `${node.availability}${
            node.assignedOwner ? ` · Owner: ${node.assignedOwner}` : ""
          }`
        : "—",
    },
    {
      key: "H",
      label: "H. Dependencies",
      value:
        node && node.dependencies.length > 0
          ? node.dependencies.join(", ")
          : "—",
    },
    {
      key: "I",
      label: "I. Alternative routing",
      value: node?.alternativeRouting || "—",
    },
  ];

  return (
    <aside
      id="department-inspector-drawer"
      aria-label="Selected department details"
      className={`xl:col-span-5 rounded-lg border bg-surface p-gutter-lg flex flex-col gap-gutter-md ${
        highlightSchema ? "border-primary ring-2 ring-primary/20" : "border-outline-variant"
      }`}
    >
      <header className="flex items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-sm">
        <div className="flex flex-col">
          <span className="font-label text-label-sm text-primary uppercase tracking-wider">
            Node inspector
          </span>
          <h3 className="font-headline text-headline-sm text-on-surface">
            {node?.departmentName ?? "No department selected"}
          </h3>
        </div>
        <span className="px-2.5 py-0.5 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant">
          A–I schema
        </span>
      </header>

      <dl className="grid grid-cols-1 gap-gutter-xs text-body-sm">
        {rows.map((row, idx) => (
          <div
            key={row.key}
            className={`flex flex-col sm:flex-row sm:justify-between gap-1 sm:gap-gutter-sm py-1.5 ${
              idx < rows.length - 1 ? "border-b border-outline-variant" : ""
            }`}
          >
            <dt className="font-label text-label-sm text-on-surface-variant shrink-0">
              {row.label}
            </dt>
            <dd className="font-body text-body-sm text-on-surface sm:text-right break-words">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}
