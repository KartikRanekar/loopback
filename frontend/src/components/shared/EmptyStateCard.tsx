import React from "react";

interface EmptyStateCardProps {
  icon: string;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyStateCard({
  icon,
  title,
  description,
  action,
}: EmptyStateCardProps) {
  return (
    <div className="rounded-lg border border-dashed border-outline-variant bg-surface p-gutter-xl flex flex-col items-center text-center gap-gutter-sm">
      <div className="w-10 h-10 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center">
        <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
          {icon}
        </span>
      </div>
      <p className="font-label text-label-lg text-on-surface">{title}</p>
      <p className="font-body text-body-sm text-on-surface-variant max-w-md text-pretty">
        {description}
      </p>
      {action ? <div className="pt-gutter-xs">{action}</div> : null}
    </div>
  );
}
