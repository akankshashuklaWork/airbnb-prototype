import { useEffect, useState } from "react";
import { ApiError, post, type ApiResult } from "../lib/api";
import type { PropertySearchRow, SearchFacets } from "./searchData";
import type { SearchRequest } from "./filterParams";

interface SearchState<T> {
  key: string;
  result?: ApiResult<T>;
  error?: ApiError;
}

export interface SearchRequestState<T> {
  result?: ApiResult<T>;
  error?: ApiError;
  loading: boolean;
  retry: () => void;
}

function asApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof Error) return new ApiError(0, "REQUEST_FAILED", error.message);
  return new ApiError(0, "REQUEST_FAILED", "The search could not be completed. Please try again.");
}

function useRequest<T>(
  path: string,
  body: string,
  enabled: boolean,
  debounceMs: number,
): SearchRequestState<T> {
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([path, body, attempt]);
  const [state, setState] = useState<SearchState<T>>({ key: "" });

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    let timedOut = false;
    let timeout: ReturnType<typeof setTimeout> | undefined;
    const controller = new AbortController();
    const delay = setTimeout(() => {
      timeout = setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, 20000);
      post<T>(path, JSON.parse(body), { signal: controller.signal }).then(
        (result) => {
          if (active) setState({ key, result });
        },
        (error: unknown) => {
          if (active) {
            setState({
              key,
              error: timedOut ? new ApiError(0, "TIMEOUT", "Loading took too long. Please try again.") : asApiError(error),
            });
          }
        },
      ).finally(() => {
        if (timeout) clearTimeout(timeout);
      });
    }, debounceMs);
    return () => {
      active = false;
      clearTimeout(delay);
      if (timeout) clearTimeout(timeout);
      controller.abort();
    };
  }, [enabled, key, path, body, debounceMs]);

  const current = state.key === key ? state : undefined;
  return {
    result: current?.result,
    error: current?.error,
    loading: enabled && !current,
    retry: () => setAttempt((value) => value + 1),
  };
}

export function usePropertySearch(
  request: SearchRequest,
  enabled = true,
  debounceMs = 0,
): SearchRequestState<PropertySearchRow[]> {
  const keyData = JSON.stringify(request);
  return useRequest(
    "/properties/search",
    keyData,
    enabled,
    debounceMs,
  );
}

export function usePropertyFacets(enabled = true): SearchRequestState<SearchFacets> {
  return useRequest(
    "/properties/facets",
    "{}",
    enabled,
    0,
  );
}
