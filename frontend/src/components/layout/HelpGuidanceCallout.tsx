"use client";

import React from "react";

interface HelpGuidanceCalloutProps {
  open: boolean;
  icon: string;
  title: string;
  body: string;
  onClose: () => void;
}

export function HelpGuidanceCallout({
  open,
  icon,
  title,
  body,
  onClose,
}: HelpGuidanceCalloutProps) {
  if (!open) return null;

  return (
    <aside
      aria-label={title}
      className="rounded-lg bg-secondary-container border border-outline-variant p-gutter-lg flex items-start justify-between gap-gutter-md"
    >
      <div className="flex items-start gap-gutter-sm">
        <span
          className="material-symbols-outlined text-body-lg text-primary shrink-0 mt-0.5"
          aria-hidden="true"
        >
          {icon}
        </span>
        <div className="flex flex-col gap-gutter-xs">
          <p className="font-label text-label-md text-on-surface">{title}</p>
          <p className="font-body text-body-sm text-on-secondary-container text-pretty">
            {body}
          </p>
        </div>
      </div>
      <button
        type="button"
        aria-label="Dismiss guidance"
        onClick={onClose}
        className="text-on-surface-variant hover:text-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-sm"
      >
        <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
          close
        </span>
      </button>
    </aside>
  );
}
