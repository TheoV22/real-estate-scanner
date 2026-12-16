export type PropertyType = "apartment" | "house" | "building" | "land" | "other";

export type EnergyGrade = "A" | "B" | "C" | "D" | "E" | "F" | "G" | "UNKNOWN";

export type DealScore = "EXCELLENT" | "HIGH_YIELD" | "FAIR" | "OVERPRICED" | "UNKNOWN";

export interface Valuation {
  estimated_market_price_per_sqm: number;
  estimated_gross_yield: number;
  deal_score: DealScore;
  discount_percentage: number;
  is_attractive: boolean;
}

export interface Property {
  id: string;
  source: string;
  external_id: string;
  title: string;
  property_type: PropertyType;
  price: number;
  surface: number;
  price_per_sqm: number;
  city: string;
  postal_code: string;
  url: string;
  rooms?: number | null;
  bedrooms?: number | null;
  description: string;
  energy_grade: EnergyGrade;
  images: string[];
  valuation?: Valuation | null;
  created_at: string;
}

export interface ScanRequest {
  city?: string;
  postal_codes?: string[];
  min_price?: number;
  max_price?: number;
  min_surface?: number;
  property_type?: string;
  limit?: number;
}

export interface ScanResponse {
  scanned_count: number;
  new_count: number;
  duplicate_count: number;
  high_yield_count: number;
  new_properties: Property[];
}
