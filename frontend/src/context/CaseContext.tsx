"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  ApiError,
  formatApiErrorMessage,
  isAbortError,
} from "@/services/api/client";
import { fetchCaseById, listCases } from "@/services/api/cases";
import { fetchApiHealth } from "@/services/api/health";
import type {
  CaseRecord,
  CaseSummaryListItem,
  EngineStage,
  HealthStatus,
} from "@/types/case";
import { buildEngineRoute, buildSettingsRoute } from "@/utils/caseUrl";

interface CaseContextValue {
  caseId: string | null;
  caseRecord: CaseRecord | null;
  isLoadingCase: boolean;
  caseError: ApiError | null;
  caseErrorMessage: string | null;
  casesList: CaseSummaryListItem[];
  casesListError: ApiError | null;
  isLoadingCasesList: boolean;
  healthStatus: HealthStatus | null;
  healthError: ApiError | null;
  selectCaseId: (nextCaseId: string | null) => void;
  refreshCase: () => Promise<void>;
  refreshCasesList: () => Promise<void>;
  refreshHealth: () => Promise<void>;
  setCaseRecordFromMutation: (updated: CaseRecord) => void;
}

const CaseContext = createContext<CaseContextValue | undefined>(undefined);

function getStageFromPathname(pathname: string): EngineStage | "settings" {
  if (pathname.startsWith("/engine/permissions")) return "permissions";
  if (pathname.startsWith("/engine/routing")) return "routing";
  if (pathname.startsWith("/engine/follow-through")) return "follow-through";
  if (pathname.startsWith("/engine/settings")) return "settings";
  return "intake";
}

export function CaseContextProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const searchParams = useSearchParams();
  const pathname = usePathname();
  const router = useRouter();

  const rawCaseId = searchParams.get("caseId");
  const caseId = rawCaseId && rawCaseId.trim().length > 0 ? rawCaseId.trim() : null;

  const [caseRecord, setCaseRecord] = useState<CaseRecord | null>(null);
  const [isLoadingCase, setIsLoadingCase] = useState<boolean>(false);
  const [caseError, setCaseError] = useState<ApiError | null>(null);

  const [casesList, setCasesList] = useState<CaseSummaryListItem[]>([]);
  const [isLoadingCasesList, setIsLoadingCasesList] = useState<boolean>(false);
  const [casesListError, setCasesListError] = useState<ApiError | null>(null);

  const [healthStatus, setHealthStatus] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState<ApiError | null>(null);

  const caseAbortRef = useRef<AbortController | null>(null);
  const listAbortRef = useRef<AbortController | null>(null);
  const healthAbortRef = useRef<AbortController | null>(null);

  const refreshHealth = useCallback(async () => {
    healthAbortRef.current?.abort();
    const controller = new AbortController();
    healthAbortRef.current = controller;

    try {
      const result = await fetchApiHealth(controller.signal);
      if (!controller.signal.aborted) {
        setHealthStatus(result);
        setHealthError(null);
      }
    } catch (error) {
      if (isAbortError(error)) return;
      if (!controller.signal.aborted) {
        setHealthStatus(null);
        setHealthError(
          error instanceof ApiError
            ? error
            : new ApiError({
                message: formatApiErrorMessage(error, "Health check failed."),
                kind: "network_error",
                endpoint: "/api/v1/health",
              })
        );
      }
    }
  }, []);

  const refreshCasesList = useCallback(async () => {
    listAbortRef.current?.abort();
    const controller = new AbortController();
    listAbortRef.current = controller;

    setIsLoadingCasesList(true);
    try {
      const items = await listCases(controller.signal);
      if (!controller.signal.aborted) {
        setCasesList(Array.isArray(items) ? items : []);
        setCasesListError(null);
      }
    } catch (error) {
      if (isAbortError(error)) return;
      if (!controller.signal.aborted) {
        setCasesList([]);
        setCasesListError(
          error instanceof ApiError
            ? error
            : new ApiError({
                message: formatApiErrorMessage(error, "Unable to list cases."),
                kind: "network_error",
                endpoint: "/api/v1/cases",
              })
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoadingCasesList(false);
      }
    }
  }, []);

  const refreshCase = useCallback(async () => {
    caseAbortRef.current?.abort();

    if (!caseId) {
      setCaseRecord(null);
      setCaseError(null);
      setIsLoadingCase(false);
      return;
    }

    const controller = new AbortController();
    caseAbortRef.current = controller;
    setIsLoadingCase(true);
    setCaseError(null);

    try {
      const record = await fetchCaseById(caseId, controller.signal);
      if (!controller.signal.aborted) {
        setCaseRecord(record);
        setCaseError(null);
      }
    } catch (error) {
      if (isAbortError(error)) return;
      if (!controller.signal.aborted) {
        setCaseRecord(null);
        setCaseError(
          error instanceof ApiError
            ? error
            : new ApiError({
                message: formatApiErrorMessage(error, "Failed to load case."),
                kind: "network_error",
                endpoint: `/api/v1/cases/${caseId}`,
              })
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoadingCase(false);
      }
    }
  }, [caseId]);

  useEffect(() => {
    void refreshHealth();
    void refreshCasesList();
    return () => {
      healthAbortRef.current?.abort();
      listAbortRef.current?.abort();
    };
  }, [refreshHealth, refreshCasesList]);

  useEffect(() => {
    void refreshCase();
    return () => {
      caseAbortRef.current?.abort();
    };
  }, [refreshCase]);

  const selectCaseId = useCallback(
    (nextCaseId: string | null) => {
      const stage = getStageFromPathname(pathname);
      const normalized =
        nextCaseId && nextCaseId.trim().length > 0 ? nextCaseId.trim() : null;
      const target =
        stage === "settings"
          ? buildSettingsRoute(normalized)
          : buildEngineRoute(stage, normalized);
      router.push(target);
    },
    [pathname, router]
  );

  const setCaseRecordFromMutation = useCallback((updated: CaseRecord) => {
    setCaseRecord(updated);
    setCaseError(null);
  }, []);

  const caseErrorMessage = useMemo(() => {
    if (!caseError) return null;
    return caseError.message;
  }, [caseError]);

  const value = useMemo<CaseContextValue>(
    () => ({
      caseId,
      caseRecord,
      isLoadingCase,
      caseError,
      caseErrorMessage,
      casesList,
      casesListError,
      isLoadingCasesList,
      healthStatus,
      healthError,
      selectCaseId,
      refreshCase,
      refreshCasesList,
      refreshHealth,
      setCaseRecordFromMutation,
    }),
    [
      caseId,
      caseRecord,
      isLoadingCase,
      caseError,
      caseErrorMessage,
      casesList,
      casesListError,
      isLoadingCasesList,
      healthStatus,
      healthError,
      selectCaseId,
      refreshCase,
      refreshCasesList,
      refreshHealth,
      setCaseRecordFromMutation,
    ]
  );

  return <CaseContext.Provider value={value}>{children}</CaseContext.Provider>;
}

export function useCaseContext(): CaseContextValue {
  const ctx = useContext(CaseContext);
  if (!ctx) {
    throw new Error("useCaseContext must be used inside CaseContextProvider");
  }
  return ctx;
}
