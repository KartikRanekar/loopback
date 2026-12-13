import React, { Suspense } from "react";
import { CaseContextProvider } from "@/context/CaseContext";
import { EngineShell } from "@/components/layout/EngineShell";

export default function EngineLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-surface text-on-surface flex items-center justify-center p-gutter-xl">
          <div className="flex items-center gap-gutter-sm text-on-surface-variant font-body text-body-sm">
            <span
              className="material-symbols-outlined text-body-lg animate-spin text-primary"
              aria-hidden="true"
            >
              progress_activity
            </span>
            <span>Loading LOOPBACK engine workspace...</span>
          </div>
        </div>
      }
    >
      <CaseContextProvider>
        <EngineShell>{children}</EngineShell>
      </CaseContextProvider>
    </Suspense>
  );
}
