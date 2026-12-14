"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useCaseContext } from "@/context/CaseContext";
import { ApiError, isAbortError } from "@/services/api/client";
import { fetchJourney, type Journey } from "@/services/api/journey";

export interface JourneyState {
  caseId: string | null;
  journey: Journey | null;
  isLoading: boolean;
  /** Label of the operation in progress, or null. */
  busy: string | null;
  error: ApiError | null;
  reload: () => Promise<void>;
  /** Runs one backend operation and shows its confirmed result. Returns null on failure. */
  run: (
    label: string,
    operation: (caseId: string) => Promise<Journey>
  ) => Promise<Journey | null>;
}

interface AutoStep {
  label: string;
  /** Whether this screen still needs the engine to prepare something. */
  needed: (journey: Journey) => boolean;
  operation: (caseId: string) => Promise<Journey>;
}

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError
    ? error
    : new ApiError({
        message: "Something went wrong. Please try again.",
        kind: "server_error",
        endpoint: "journey",
      });
}

export function useJourney(auto: AutoStep): JourneyState {
  const { caseId } = useCaseContext();
  const [journey, setJourney] = useState<Journey | null>(null);
  const [isLoading, setIsLoading] = useState(Boolean(caseId));
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const currentCase = useRef(caseId);
  const running = useRef(false);
  const autoRef = useRef(auto);
  autoRef.current = auto;

  const run = useCallback<JourneyState["run"]>(async (label, operation) => {
    const target = currentCase.current;
    if (!target || running.current) return null;
    running.current = true;
    setBusy(label);
    setError(null);
    try {
      const next = await operation(target);
      if (currentCase.current !== target) return null;
      setJourney(next);
      return next;
    } catch (caught) {
      if (currentCase.current === target) setError(toApiError(caught));
      return null;
    } finally {
      // A newer case has already reset these, so only the owner may clear them.
      if (currentCase.current === target) {
        running.current = false;
        setBusy(null);
      }
    }
  }, []);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      const target = currentCase.current;
      if (!target) return;
      setIsLoading(true);
      setError(null);
      try {
        const next = await fetchJourney(target, signal);
        if (signal?.aborted || currentCase.current !== target) return;
        setJourney(next);
        setIsLoading(false);
        const step = autoRef.current;
        if (next.caseReady && step.needed(next)) {
          await run(step.label, step.operation);
        }
      } catch (caught) {
        if (isAbortError(caught) || signal?.aborted) return;
        setError(toApiError(caught));
        setIsLoading(false);
      }
    },
    [run]
  );

  useEffect(() => {
    currentCase.current = caseId;
    running.current = false;
    setJourney(null);
    setBusy(null);
    setError(null);
    setIsLoading(Boolean(caseId));
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [caseId, load]);

  const reload = useCallback(() => load(), [load]);

  return { caseId, journey, isLoading, busy, error, reload, run };
}
