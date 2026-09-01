import { Property, ScanRequest, ScanResponse } from "../types/property";

const API_BASE = "http://localhost:8000/api";

export async function fetchProperties(params?: {
  city?: string;
  min_price?: number;
  max_price?: number;
  min_surface?: number;
  deal_score?: string;
  limit?: number;
}): Promise<Property[]> {
  const query = new URLSearchParams();
  if (params?.city) query.append("city", params.city);
  if (params?.min_price) query.append("min_price", params.min_price.toString());
  if (params?.max_price) query.append("max_price", params.max_price.toString());
  if (params?.min_surface) query.append("min_surface", params.min_surface.toString());
  if (params?.deal_score) query.append("deal_score", params.deal_score);
  if (params?.limit) query.append("limit", params.limit.toString());

  const res = await fetch(`${API_BASE}/properties?${query.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch properties: ${res.statusText}`);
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
