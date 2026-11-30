export interface PropertyImage {
  url: string;
  alt_text: string;
}

export interface PropertySearchRow {
  property_id: string;
  title: string;
  property_type: string;
  city: string;
  state: string;
  nightly_price: number;
  cleaning_fee: number;
  capacity: number;
  bedrooms: number;
  bathrooms: number;
  rating: number;
  review_count: number;
  amenities: string[];
  images: PropertyImage[];
  available_for_dates?: { check_in: string; check_out: string };
  saved?: boolean;
}

export interface SearchFacets {
  cities?: { city: string; state: string; count: number }[];
  property_types: { type: string; count: number }[];
  amenities: string[];
  price: { min: number; max: number } | null;
  capacity: { max: number } | null;
}
