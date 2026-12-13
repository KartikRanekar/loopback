export type ApiErrorKind =
  | "not_found"
  | "endpoint_unavailable"
  | "validation_error"
  | "server_error"
  | "network_error"
  | "timeout"
  | "aborted";

export class ApiError extends Error {
  public readonly kind: ApiErrorKind;
  public readonly status?: number;
  public readonly detail?: string;
  public readonly errorCode?: string;
  public readonly endpoint: string;

  constructor(params: {
    message: string;
    kind: ApiErrorKind;
    endpoint: string;
    status?: number;
    detail?: string;
    errorCode?: string;
  }) {
    super(params.message);
    this.name = "ApiError";
    this.kind = params.kind;
    this.status = params.status;
    this.detail = params.detail;
    this.errorCode = params.errorCode;
    this.endpoint = params.endpoint;
  }
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const base =
    configured && configured.length > 0 ? configured : "http://127.0.0.1:8000";
  return base.replace(/\/+$/, "");
}

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  isFormData?: boolean;
  signal?: AbortSignal;
  timeoutMs?: number;
}

interface ParsedBackendError {
  code?: string;
  message?: string;
  detail?: string;
}

function extractBackendError(parsedBody: unknown): ParsedBackendError {
  if (!parsedBody || typeof parsedBody !== "object") {
    return {};
  }

  const record = parsedBody as Record<string, unknown>;
  const detail = typeof record.detail === "string" ? record.detail : undefined;

  if (record.error && typeof record.error === "object") {
    const errObj = record.error as Record<string, unknown>;
    const code = typeof errObj.code === "string" ? errObj.code : undefined;
    const message =
      typeof errObj.message === "string" ? errObj.message : undefined;
    return { code, message, detail: detail ?? message };
  }

  return { detail };
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const {
    method = "GET",
    body,
    headers: customHeaders,
    isFormData = false,
    signal,
    timeoutMs = 15000,
  } = options;

  const baseUrl = getApiBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;

  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort();
  };

  if (signal) {
    if (signal.aborted) {
      throw new ApiError({
        message: "Request was cancelled.",
        kind: "aborted",
        endpoint: normalizedPath,
      });
    }
    signal.addEventListener("abort", onExternalAbort, { once: true });
  }

  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const headers: Record<string, string> = { ...(customHeaders ?? {}) };
  let requestBody: BodyInit | undefined;

  if (body !== undefined) {
    if (isFormData && body instanceof FormData) {
      requestBody = body;
    } else {
      headers["Content-Type"] = "application/json";
      requestBody = JSON.stringify(body);
    }
  }

  try {
    const response = await fetch(url, {
      method,
      headers,
      body: requestBody,
      signal: controller.signal,
      cache: "no-store",
    });

    const contentType = response.headers.get("content-type") ?? "";
    let parsedBody: unknown = null;

    if (contentType.includes("application/json")) {
      parsedBody = await response.json().catch(() => null);
    } else {
      const text = await response.text().catch(() => "");
      parsedBody = text ? { detail: text } : null;
    }

    if (!response.ok) {
      const { code, message, detail } = extractBackendError(parsedBody);

      if (
        response.status === 501 ||
        (response.status === 404 && !code && detail === "Not Found")
      ) {
        throw new ApiError({
          message: `Backend endpoint ${normalizedPath} is not yet implemented on the FastAPI service (HTTP ${response.status}).`,
          kind: "endpoint_unavailable",
          status: response.status,
          detail,
          errorCode: code,
          endpoint: normalizedPath,
        });
      }

      if (response.status === 404 || code === "case_not_found") {
        throw new ApiError({
          message:
            message ||
            detail ||
            `Requested resource was not found (${normalizedPath}).`,
          kind: "not_found",
          status: response.status,
          detail,
          errorCode: code,
          endpoint: normalizedPath,
        });
      }

      if (
        response.status === 400 ||
        response.status === 401 ||
        response.status === 403 ||
        response.status === 409 ||
        response.status === 422
      ) {
        throw new ApiError({
          message:
            message ||
            detail ||
            `Request could not be processed (HTTP ${response.status}).`,
          kind: "validation_error",
          status: response.status,
          detail,
          errorCode: code,
          endpoint: normalizedPath,
        });
      }

      throw new ApiError({
        message:
          message ||
          detail ||
          `Backend request failed with HTTP ${response.status}.`,
        kind: "server_error",
        status: response.status,
        detail,
        errorCode: code,
        endpoint: normalizedPath,
      });
    }

    return parsedBody as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }

    if (timedOut) {
      throw new ApiError({
        message: `Request to ${normalizedPath} timed out after ${Math.round(
          timeoutMs / 1000
        )}s.`,
        kind: "timeout",
        endpoint: normalizedPath,
      });
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError({
        message: "Request was cancelled.",
        kind: "aborted",
        endpoint: normalizedPath,
      });
    }

    throw new ApiError({
      message: `Unable to reach the FastAPI backend at ${baseUrl}. Confirm the backend server is running and CORS allows this origin.`,
      kind: "network_error",
      endpoint: normalizedPath,
    });
  } finally {
    clearTimeout(timeoutId);
    if (signal) {
      signal.removeEventListener("abort", onExternalAbort);
    }
  }
}

export function isAbortError(error: unknown): boolean {
  return error instanceof ApiError && error.kind === "aborted";
}

export function formatApiErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
