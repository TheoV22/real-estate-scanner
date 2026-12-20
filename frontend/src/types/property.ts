export type PropertyType = "apartment" | "house" | "building" | "land" | "other";

export type EnergyGrade = "A" | "B" | "C" | "D" | "E" | "F" | "G" | "UNKNOWN";

export type GHGGrade = "A" | "B" | "C" | "D" | "E" | "F" | "G" | "UNKNOWN";

export type ContactType = "PRIVATE" | "AGENCY" | "OTHER";

export type HeatingType =
  | "INDIVIDUAL_ELECTRIC"
  | "INDIVIDUAL_GAS"
  | "COLLECTIVE_GAS"
  | "COLLECTIVE_ELECTRIC"
  | "HEAT_PUMP"
  | "OTHER"
  | "UNKNOWN";

export type BuildingCondition = "NEW" | "GOOD" | "TO_RENOVATE" | "UNKNOWN";

export interface PriceHistoryEntry {
  price: number;
  date: string | null;
  variation: string | null;
  delta_amount: number | null;
  delta_percentage: number | null;
}

export interface Investment {
  detail_fetched_at: string | null;
  detail_url: string | null;
  reference: string | null;
  mandate_reference: string | null;
  is_exclusive: boolean | null;
  price_without_fees: number | null;
  agency_fees: number | null;
  agency_fee_percentage: number | null;
  fees_charged_to: string | null;
  notary_fees: number | null;
  notary_fees_payer: string | null;
  charges_monthly: number | null;
  coprop_annual_charges: number | null;
  coprop_charges_per_lot: number | null;
  property_tax_annual: number | null;
  price_reduced: boolean | null;
  price_history: PriceHistoryEntry[];
  is_coprop: boolean | null;
  coprop_lots_count: number | null;
  coprop_occupied_lots_count: number | null;
  coprop_has_procedure: boolean | null;
  coprop_procedure_details: string | null;
  coprop_syndic_name: string | null;
  energy_grade: EnergyGrade;
  energy_consumption: number | null;
  ghg_grade: GHGGrade;
  ghg_emission: number | null;
  dpe_date: string | null;
  energy_cost_annual_min: number | null;
  energy_cost_annual_max: number | null;
  energy_cost_reference_year: number | null;
  heating_type: HeatingType;
  work_to_do: boolean | null;
  carrez_surface: number | null;
  land_surface: number | null;
  rooms: number | null;
  bedrooms: number | null;
  bathrooms: number | null;
  shower_rooms: number | null;
  toilets: number | null;
  floor: number | null;
  total_floors: number | null;
  construction_year: number | null;
  building_condition: BuildingCondition;
  exposure: string | null;
  has_elevator: boolean | null;
  has_balcony: boolean | null;
  balcony_surface: number | null;
  has_terrace: boolean | null;
  terrace_surface: number | null;
  has_garden: boolean | null;
  garden_surface: number | null;
  has_parking: boolean | null;
  parking_places: number | null;
  has_garage: boolean | null;
  has_cellar: boolean | null;
  is_furnished: boolean | null;
  has_pool: boolean | null;
  has_air_conditioning: boolean | null;
  is_duplex: boolean | null;
  is_studio: boolean | null;
  has_fiber: boolean | null;
  has_georisques_mention: boolean | null;
  latitude: number | null;
  longitude: number | null;
  neighborhood: string | null;
  is_address_exact: boolean | null;
  agency_name: string | null;
  agency_city: string | null;
  seller_type: string | null;
  has_contact_email: boolean | null;
  has_contact_phone: boolean | null;
}

export interface PropertySummary {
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
  rooms: number | null;
  bedrooms: number | null;
  energy_grade: EnergyGrade;
  images: string[];
  created_at: string;
}

export interface PropertyDetail extends PropertySummary {
  department: string | null;
  bathrooms: number | null;
  floor: number | null;
  has_elevator: boolean | null;
  charges_monthly: number | null;
  annual_charges: number | null;
  property_tax_annual: number | null;
  contact_type: ContactType;
  is_private_seller: boolean;
  energy_consumption: number | null;
  ghg_grade: GHGGrade;
  ghg_emission: number | null;
  is_thermal_sieve: boolean;
  description: string;
  features: string[];
  photos_count: number;
  latitude: number | null;
  longitude: number | null;
  is_ground_floor: boolean;
  is_top_floor: boolean;
  published_at: string | null;
  investment: Investment;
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
  new_properties: PropertySummary[];
}
