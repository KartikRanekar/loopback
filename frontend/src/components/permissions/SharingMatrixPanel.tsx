"use client";

import React, { useState } from "react";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import type { ConsentState, DepartmentSharingScope } from "@/types/case";

interface SharingMatrixPanelProps {
  departments: DepartmentSharingScope[];
  selectedDepartmentId: string | null;
  onSelectDepartment: (departmentId: string) => void;
}

function getStatePill(state: ConsentState): { label: string; className: string } {
  switch (state) {
    case "granted":
      return {
        label: "Permission granted",
        className: "bg-primary-container text-on-primary-container",
      };
    case "denied":
      return {
        label: "Permission denied",
        className: "bg-error-container text-on-error-container",
      };
    case "expired":
      return {
        label: "Permission expired",
        className: "bg-tertiary-container text-on-tertiary-container",
      };
    case "awaiting_verification":
      return {
        label: "Awaiting verification",
        className: "bg-secondary-container text-on-secondary-container",
      };
    default:
      return {
        label: "Permission requested",
        className:
          "bg-surface-container-low border border-outline-variant text-on-surface-variant",
      };
  }
}

export function SharingMatrixPanel({
  departments,
  selectedDepartmentId,
  onSelectDepartment,
}: SharingMatrixPanelProps) {
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});

  const toggleExpand = (departmentId: string) => {
    setExpandedIds((prev) => ({
      ...prev,
      [departmentId]: !prev[departmentId],
    }));
  };

  return (
    <section
      aria-labelledby="sharing-matrix-heading"
      className="xl:col-span-7 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-1">
          <h2
            id="sharing-matrix-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Department-specific sharing matrix
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Expand any department to inspect field-level permissions, restricted data,
            and missing authorizations.
          </p>
        </div>
      </header>

      {departments.length === 0 ? (
        <EmptyStateCard
          icon="domain_verification"
          title="No department scopes evaluated yet"
          description="Once a verified case from Stage 1 is selected, the Consent Agent will list each candidate university department with its required, permitted, and restricted information fields."
        />
      ) : (
        <div className="flex flex-col gap-gutter-md">
          {departments.map((dept) => {
            const isSelected = dept.departmentId === selectedDepartmentId;
            const isExpanded = Boolean(expandedIds[dept.departmentId]);
            const pill = getStatePill(dept.consentState);

            return (
              <div
                key={dept.departmentId}
                className={`rounded-lg border p-gutter-md transition-colors duration-state-change ${
                  isSelected
                    ? "border-primary bg-secondary-container/40"
                    : "border-outline-variant bg-surface"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                  <button
                    type="button"
                    onClick={() => onSelectDepartment(dept.departmentId)}
                    className="text-left flex flex-col gap-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-sm"
                  >
                    <span className="font-headline text-headline-sm text-on-surface">
                      {dept.departmentName}
                    </span>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      {dept.purpose}
                    </span>
                  </button>

                  <div className="flex items-center gap-gutter-xs">
                    <span
                      className={`px-2.5 py-1 rounded-full font-label text-label-sm ${pill.className}`}
                    >
                      {pill.label}
                    </span>
                    <button
                      type="button"
                      aria-expanded={isExpanded}
                      onClick={() => toggleExpand(dept.departmentId)}
                      className="px-3 py-1 rounded-full border border-outline-variant bg-surface-container-lowest font-label text-label-sm text-primary hover:bg-primary-container"
                    >
                      {isExpanded ? "Collapse" : "Inspect fields"}
                    </button>
                  </div>
                </div>

                {isExpanded ? (
                  <div className="mt-gutter-md pt-gutter-md border-t border-outline-variant flex flex-col gap-gutter-sm">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-xs">
                      {dept.fields.map((field) => (
                        <div
                          key={field.fieldName}
                          className="rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-2 flex items-center justify-between gap-2"
                        >
                          <span className="font-body text-body-sm text-on-surface">
                            {field.fieldName}
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded-full font-label text-label-sm ${
                              field.authorized
                                ? "bg-primary-container text-on-primary-container"
                                : "bg-error-container text-on-error-container"
                            }`}
                          >
                            {field.authorized ? field.category : "Restricted"}
                          </span>
                        </div>
                      ))}
                    </div>

                    {dept.missingAuthorizations.length > 0 ? (
                      <div className="rounded-md bg-tertiary-container border border-outline-variant px-3 py-2">
                        <p className="font-label text-label-sm text-on-tertiary-container">
                          Missing authorizations:{" "}
                          {dept.missingAuthorizations.join(", ")}
                        </p>
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
