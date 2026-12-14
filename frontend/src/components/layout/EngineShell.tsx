"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BrandLogo } from "@/components/shared/BrandLogo";
import { useCaseContext } from "@/context/CaseContext";
import type { EngineStage } from "@/types/case";
import { buildEngineRoute, buildSettingsRoute } from "@/utils/caseUrl";

interface StageNavItem {
  key: EngineStage;
  num: string;
  label: string;
  defaultStatus: string;
  helpLabel: string;
}

const STAGE_NAV: StageNavItem[] = [
  {
    key: "intake",
    num: "01",
    label: "Understand",
    defaultStatus: "Awaiting intake",
    helpLabel: "Intake guidance and verification help",
  },
  {
    key: "permissions",
    num: "02",
    label: "Choose support",
    defaultStatus: "Choose your support",
    helpLabel: "How choosing support works",
  },
  {
    key: "routing",
    num: "03",
    label: "Support roadmap",
    defaultStatus: "Awaiting roadmap",
    helpLabel: "How the roadmap works",
  },
  {
    key: "follow-through",
    num: "04",
    label: "Timeline & outcome",
    defaultStatus: "Awaiting timeline",
    helpLabel: "How the timeline works",
  },
];

interface EngineShellContextValue {
  helpOpen: boolean;
  setHelpOpen: React.Dispatch<React.SetStateAction<boolean>>;
}

const EngineShellUIContext = React.createContext<EngineShellContextValue>({
  helpOpen: false,
  setHelpOpen: () => {},
});

export function useEngineHelpPanel() {
  return React.useContext(EngineShellUIContext);
}

export function EngineShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    caseId,
    caseRecord,
    caseError,
    casesList,
    selectCaseId,
  } = useCaseContext();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);

  const isSettings = pathname.startsWith("/engine/settings");
  const currentStageIndex = useMemo(() => {
    if (pathname.startsWith("/engine/permissions")) return 1;
    if (pathname.startsWith("/engine/routing")) return 2;
    if (pathname.startsWith("/engine/follow-through")) return 3;
    if (pathname.startsWith("/engine/settings")) return -1;
    return 0;
  }, [pathname]);

  const isStudentStep = currentStageIndex > 0;
  const activeStageMeta =
    currentStageIndex >= 0 ? STAGE_NAV[currentStageIndex] : null;

  const headerStatusText = useMemo(() => {
    if (caseRecord?.statusLabel) return caseRecord.statusLabel;
    if (caseId && caseError) {
      return caseError.kind === "not_found"
        ? "Case not found"
        : "Case unavailable";
    }
    if (isSettings) return "System status";
    return activeStageMeta?.defaultStatus ?? "Awaiting intake";
  }, [caseRecord, caseId, caseError, isSettings, activeStageMeta]);

  const statusDotClass = useMemo(() => {
    if (caseId && caseError) return "bg-error";
    if (caseRecord) return "bg-primary";
    return "bg-outline";
  }, [caseId, caseError, caseRecord]);

  const hasCurrentIdInList = useMemo(() => {
    if (!caseId) return true;
    return casesList.some((item) => item.caseId === caseId);
  }, [caseId, casesList]);

  const shellUIValue = useMemo(
    () => ({ helpOpen, setHelpOpen }),
    [helpOpen]
  );

  return (
    <EngineShellUIContext.Provider value={shellUIValue}>
      <div className="min-h-screen flex flex-col lg:flex-row bg-surface text-on-surface">
        {sidebarOpen ? (
          <div
            onClick={() => setSidebarOpen(false)}
            className="fixed inset-0 z-40 bg-on-surface/30 lg:hidden"
            aria-hidden="true"
          />
        ) : null}

        <aside
          id="engine-sidebar"
          aria-label="Engine navigation"
          className={`fixed inset-y-0 left-0 z-50 w-64 bg-surface-container-lowest border-r border-outline-variant flex flex-col justify-between lg:translate-x-0 lg:sticky lg:top-0 lg:h-screen lg:shrink-0 transition-transform duration-surface-enter ease-surface-enter ${
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          <div className="flex flex-col">
            <div className="px-gutter-lg py-gutter-lg border-b border-outline-variant flex items-center justify-between gap-gutter-sm">
              <Link
                href="/"
                className="flex flex-col gap-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-sm"
              >
                <div className="inline-flex items-center gap-2.5">
                  <BrandLogo size={28} />
                  <span className="font-headline text-headline-sm text-on-surface">
                    LOOPBACK
                  </span>
                </div>
                <span className="font-label text-label-sm text-on-surface-variant tracking-wider uppercase">
                  STUDENT SUPPORT ENGINE
                </span>
              </Link>

              <button
                type="button"
                aria-label="Close navigation"
                onClick={() => setSidebarOpen(false)}
                className="lg:hidden inline-flex items-center justify-center w-8 h-8 rounded-full text-on-surface-variant hover:bg-surface-container-low"
              >
                <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                  close
                </span>
              </button>
            </div>

            <nav className="p-gutter-md flex flex-col gap-gutter-xs" aria-label="Workflow stages">
              {STAGE_NAV.map((stage, idx) => {
                const isActive = idx === currentStageIndex;
                return (
                  <Link
                    key={stage.key}
                    href={buildEngineRoute(stage.key, caseId)}
                    onClick={() => setSidebarOpen(false)}
                    aria-current={isActive ? "page" : undefined}
                    className={`flex items-center justify-between gap-gutter-sm px-3 py-2.5 rounded-md font-label text-label-lg transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                      isActive
                        ? "bg-primary-container text-on-primary-container"
                        : "text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
                    }`}
                  >
                    <span className="flex items-center gap-gutter-sm">
                      <span
                        className={`font-label text-label-sm tabular-nums ${
                          isActive ? "text-primary" : "text-on-surface-variant"
                        }`}
                      >
                        {stage.num}
                      </span>
                      <span>{stage.label}</span>
                    </span>
                    {isActive ? (
                      <span
                        className="w-2 h-2 rounded-full bg-primary"
                        aria-hidden="true"
                      />
                    ) : null}
                  </Link>
                );
              })}
            </nav>

            <div className="px-gutter-lg py-gutter-md border-t border-outline-variant flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-sm text-on-surface-variant">
                  Stage progress
                </span>
                <span className="font-label text-label-sm text-on-surface tabular-nums">
                  {currentStageIndex >= 0
                    ? `Stage ${currentStageIndex + 1} of 4`
                    : "Engine setup"}
                </span>
              </div>
              <div className="grid grid-cols-4 gap-1.5" aria-hidden="true">
                {STAGE_NAV.map((stage, idx) => (
                  <div
                    key={stage.key}
                    className={`h-1.5 rounded-full ${
                      currentStageIndex >= 0 && idx <= currentStageIndex
                        ? "bg-primary"
                        : "bg-outline-variant"
                    }`}
                  />
                ))}
              </div>
            </div>
          </div>

          <div className="p-gutter-md border-t border-outline-variant flex flex-col gap-gutter-xs">
            <div className="flex items-center gap-gutter-sm px-2 py-2">
              <div className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
                <span className="material-symbols-outlined text-body-md" aria-hidden="true">
                  person
                </span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-label text-label-md text-on-surface">
                  {isStudentStep ? "Student" : "Coordinator"}
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">
                  {isStudentStep ? "Your support journey" : "Human-supervised role"}
                </span>
              </div>
            </div>

            <Link
              href={buildSettingsRoute(caseId)}
              onClick={() => setSidebarOpen(false)}
              aria-current={isSettings ? "page" : undefined}
              className={`flex items-center gap-gutter-sm px-2 py-2 rounded-md font-label text-label-md transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                isSettings
                  ? "bg-primary-container text-on-primary-container"
                  : "text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
              }`}
            >
              <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                settings
              </span>
              <span>Settings</span>
            </Link>
          </div>
        </aside>

        <div className="flex-1 flex flex-col min-w-0">
          <header className="sticky top-0 z-30 h-16 bg-surface-container-lowest border-b border-outline-variant px-gutter-lg md:px-gutter-xl flex items-center justify-between gap-gutter-md">
            <div className="flex items-center gap-gutter-md min-w-0">
              <button
                type="button"
                aria-label="Open navigation menu"
                onClick={() => setSidebarOpen(true)}
                className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded-full bg-surface-container-lowest text-on-surface border border-outline-variant hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              >
                <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                  menu
                </span>
              </button>

              <nav aria-label="Breadcrumb" className="flex items-center gap-gutter-xs min-w-0">
                <Link
                  href={buildEngineRoute("intake", caseId)}
                  className="hidden sm:inline font-label text-label-md text-on-surface-variant hover:text-on-surface"
                >
                  Engine
                </Link>
                <span className="hidden sm:inline font-label text-label-md text-outline" aria-hidden="true">
                  /
                </span>
                <span className="font-label text-label-md text-on-surface truncate">
                  {isSettings ? "Settings" : activeStageMeta?.label ?? "Understand"}
                </span>
              </nav>
            </div>

            <div className="flex items-center gap-gutter-sm md:gap-gutter-md shrink-0">
              <div className="hidden sm:flex items-center gap-gutter-sm">
                <label htmlFor="active-case-selector" className="sr-only">
                  Active case
                </label>
                <select
                  id="active-case-selector"
                  aria-label="Current case selector"
                  value={caseId ?? ""}
                  onChange={(event) => selectCaseId(event.target.value || null)}
                  className="rounded-full border border-outline-variant bg-surface px-3.5 py-1.5 font-label text-label-md text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 max-w-[220px]"
                >
                  <option value="">No case selected</option>
                  {caseId && !hasCurrentIdInList ? (
                    <option value={caseId}>Case {caseId}</option>
                  ) : null}
                  {casesList.map((item) => (
                    <option key={item.caseId} value={item.caseId}>
                      {item.title ? `${item.caseId} — ${item.title}` : item.caseId}
                    </option>
                  ))}
                </select>
              </div>

              <span
                id="header-case-status"
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant shrink-0"
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full ${statusDotClass}`}
                  aria-hidden="true"
                />
                <span>{headerStatusText}</span>
              </span>

              {!isSettings ? (
                <button
                  type="button"
                  aria-expanded={helpOpen}
                  aria-label={activeStageMeta?.helpLabel ?? "Workflow guidance"}
                  title="Stage guidance"
                  onClick={() => setHelpOpen((prev) => !prev)}
                  className={`inline-flex items-center justify-center w-9 h-9 rounded-full border transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                    helpOpen
                      ? "bg-primary-container text-on-primary-container border-primary/20"
                      : "bg-surface-container-lowest text-on-surface-variant border-outline-variant hover:bg-primary-container hover:text-on-primary-container"
                  }`}
                >
                  <span className="material-symbols-outlined text-body-lg" aria-hidden="true">
                    help_outline
                  </span>
                </button>
              ) : null}
            </div>
          </header>

          <main className="flex-1 max-w-[1200px] w-full mx-auto px-gutter-lg md:px-gutter-xl py-gutter-xl flex flex-col gap-gutter-xl">
            {children}
          </main>
        </div>
      </div>
    </EngineShellUIContext.Provider>
  );
}
