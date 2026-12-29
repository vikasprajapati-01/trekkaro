import { API as API_BASE_URL } from "./server-auth";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, { cache: "no-store", signal: AbortSignal.timeout(10000) });
  if (!res.ok) {
    throw new ApiError(res.status, `API error: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export async function catalogue(params: URLSearchParams) {
  const response = await fetch(`${API_BASE_URL}/api/v1/treks/?${params}`, {
    cache: "no-store", signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new ApiError(response.status, "Could not load the catalogue");
  const treks: import("./types").CatalogueTrek[] = await response.json();
  // Older servers ignore filters and pagination. Never report an unfiltered page as matches.
  const count = response.headers.get("X-Total-Count");
  if (!Array.isArray(treks) || !count || !/^\d+$/.test(count) || Number(count) < treks.length) {
    throw new ApiError(502, "Invalid catalogue response");
  }
  return { treks, total: Number(count) };
}
