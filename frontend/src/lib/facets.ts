import { post } from "./api";

export interface CitySuggestion {
  city: string;
  state: string;
  count: number;
}

/** Cities that have listings, for the typed text (a prefix); with no text, the ones with most listings. */
export async function fetchCities(typed: string, signal?: AbortSignal): Promise<CitySuggestion[]> {
  const body = typed.trim() ? { city: typed.trim().slice(0, 80) } : {};
  return (await post<{ cities: CitySuggestion[] }>("/properties/facets", body, { signal })).data.cities;
}
