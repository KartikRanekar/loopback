import React from "react";

export type BannerTone = "info" | "success" | "warning" | "error";

interface FeedbackBannerProps {
  tone: BannerTone;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  onDismiss?: () => void;
}

const TONE_STYLES: Record<
  BannerTone,
  { container: string; icon: string; iconColor: string; role: "alert" | "status" }
> = {
  info: {
    container: "bg-secondary-container border-outline-variant text-on-secondary-container",
    icon: "info",
    iconColor: "text-primary",
    role: "status",
  },
  success: {
    container: "bg-primary-container border-primary text-on-primary-container",
    icon: "check_circle",
    iconColor: "text-primary",
    role: "status",
  },
  warning: {
    container: "bg-tertiary-container border-tertiary text-on-tertiary-container",
    icon: "warning",
    iconColor: "text-on-tertiary-container",
    role: "status",
  },
  error: {
    container: "bg-error-container border-error text-on-error-container",
    icon: "error",
    iconColor: "text-error",
    role: "alert",
  },
};

export function FeedbackBanner({
  tone,
  message,
  onRetry,
  retryLabel = "Retry",
  onDismiss,
}: FeedbackBannerProps) {
  const style = TONE_STYLES[tone];

  return (
    <div
      role={style.role}
      aria-live={style.role === "alert" ? "assertive" : "polite"}
      className={`rounded-md px-gutter-md py-3 flex items-start justify-between gap-gutter-sm border ${style.container}`}
    >
      <div className="flex items-start gap-gutter-sm min-w-0">
        <span
          className={`material-symbols-outlined text-body-lg shrink-0 mt-0.5 ${style.iconColor}`}
          aria-hidden="true"
        >
          {style.icon}
        </span>
        <p className="font-body text-body-sm text-pretty">{message}</p>
      </div>

      <div className="flex items-center gap-gutter-xs shrink-0">
        {onRetry ? (
          <button
            type="button"
            onClick={onRetry}
            className="px-3 py-1 rounded-full bg-surface-container-lowest border border-outline-variant font-label text-label-sm text-on-surface hover:bg-primary-container transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {retryLabel}
          </button>
        ) : null}
        {onDismiss ? (
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss message"
            className="p-1 rounded-full hover:bg-surface/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              close
            </span>
          </button>
        ) : null}
      </div>
    </div>
  );
}
