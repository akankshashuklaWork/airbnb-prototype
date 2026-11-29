import { ApiError } from "../lib/api";

export interface PropertyDetail {
  property_id: string;
  host_id: string;
  title: string;
  description: string;
  property_type: string;
  city: string;
  state: string;
  country: string;
  capacity: number;
  bedrooms: number;
  bathrooms: number;
  nightly_price: number;
  cleaning_fee: number;
  rating: number;
  review_count: number;
  amenities: string[];
  images: { url: string; alt_text: string }[];
  status: string;
  instant_book: boolean;
}

export interface HostDetail {
  name: string;
  profile_photo_url: string | null;
  verification_status: string;
  host_since: string;
  response_rate: number;
  response_time: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function isPropertyDetail(value: unknown): value is PropertyDetail {
  if (!isRecord(value)) return false;
  return typeof value.property_id === "string" &&
    typeof value.host_id === "string" &&
    typeof value.title === "string" &&
    typeof value.description === "string" &&
    typeof value.property_type === "string" &&
    typeof value.city === "string" &&
    typeof value.state === "string" &&
    typeof value.country === "string" &&
    Number.isInteger(value.capacity) && Number(value.capacity) > 0 &&
    Number.isInteger(value.bedrooms) && Number(value.bedrooms) >= 0 &&
    isNumber(value.bathrooms) && value.bathrooms >= 0 &&
    isNumber(value.nightly_price) && value.nightly_price > 0 &&
    isNumber(value.cleaning_fee) && value.cleaning_fee >= 0 &&
    isNumber(value.rating) && value.rating >= 0 && value.rating <= 5 &&
    Number.isInteger(value.review_count) && Number(value.review_count) >= 0 &&
    Array.isArray(value.amenities) && value.amenities.every((amenity) => typeof amenity === "string") &&
    Array.isArray(value.images) && value.images.every((image) =>
      isRecord(image) && typeof image.url === "string" && typeof image.alt_text === "string",
    ) &&
    typeof value.status === "string" &&
    typeof value.instant_book === "boolean";
}

export function isHostDetail(value: unknown): value is HostDetail {
  if (!isRecord(value)) return false;
  return typeof value.name === "string" &&
    (value.profile_photo_url === null || typeof value.profile_photo_url === "string") &&
    typeof value.verification_status === "string" &&
    typeof value.host_since === "string" &&
    isNumber(value.response_rate) &&
    isNumber(value.response_time);
}

export function invalidDetailResponse(message: string): ApiError {
  return new ApiError(502, "INVALID_RESPONSE", message);
}

export function propertyDetailHref(
  propertyId: string,
  search: { checkIn: string; checkOut: string; guests: number },
): string {
  const query = new URLSearchParams();
  if (search.checkIn) query.set("check_in", search.checkIn);
  if (search.checkOut) query.set("check_out", search.checkOut);
  if (search.guests > 0) query.set("guests", String(search.guests));
  const suffix = query.toString();
  return `/property/${encodeURIComponent(propertyId)}${suffix ? `?${suffix}` : ""}`;
}
