import { PropertyDetail, PropertySummary, ScanRequest, ScanResponse } from "../types/property";

// Relative by default so the Vite dev proxy (`/api` → :8000) is used. Override with
// VITE_API_BASE_URL when the API is served from another origin.
const API_BASE: string = import.meta.env.VITE_API_BASE_URL ?? "/api";

export async function fetchProperties(params?: {
  city?: string;
  postal_codes?: string[];
  min_price?: number;
  max_price?: number;
  min_surface?: number;
  limit?: number;
}): Promise<PropertySummary[]> {
  const query = new URLSearchParams();
  if (params?.city) query.append("city", params.city);
  for (const code of params?.postal_codes ?? []) {
    query.append("postal_codes", code);
  }
  if (params?.min_price) query.append("min_price", params.min_price.toString());
  if (params?.max_price) query.append("max_price", params.max_price.toString());
  if (params?.min_surface) query.append("min_surface", params.min_surface.toString());
  if (params?.limit) query.append("limit", params.limit.toString());

  const res = await fetch(`${API_BASE}/properties?${query.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch properties: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchPropertyDetail(propertyId: string): Promise<PropertyDetail> {
  const res = await fetch(`${API_BASE}/properties/${encodeURIComponent(propertyId)}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch property detail: ${res.statusText}`);
  }
  return res.json();
}

export async function enrichProperty(propertyId: string): Promise<PropertyDetail> {
  const res = await fetch(`${API_BASE}/properties/${encodeURIComponent(propertyId)}/enrich`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error(`Failed to enrich property: ${res.statusText}`);
  }
  return res.json();
}

export async function triggerScan(request: ScanRequest): Promise<ScanResponse> {
  const res = await fetch(`${API_BASE}/scan`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    throw new Error(`Scan failed: ${res.statusText}`);
  }
  return res.json();
}

export function getExcelDownloadUrl(): string {
  return `${API_BASE}/properties/export/excel`;
}
