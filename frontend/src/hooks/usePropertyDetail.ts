import { useRef, useState } from "react";
import { PropertyDetail, PropertySummary } from "../types/property";
import { enrichProperty, fetchPropertyDetail } from "../services/api";

export function usePropertyDetail() {
  const [selectedProperty, setSelectedProperty] = useState<PropertyDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isEnriching, setIsEnriching] = useState(false);
  const [enrichError, setEnrichError] = useState<string | null>(null);
  const requestIdRef = useRef(0);

  const openProperty = async (summary: PropertySummary) => {
    const requestId = ++requestIdRef.current;
    setSelectedProperty(null);
    setError(null);
    setEnrichError(null);
    setIsLoading(true);
    try {
      const detail = await fetchPropertyDetail(summary.id);
      if (requestId !== requestIdRef.current) return;
      setSelectedProperty(detail);
    } catch (err: unknown) {
      if (requestId !== requestIdRef.current) return;
      setError(err instanceof Error ? err.message : "Failed to load property details");
    } finally {
      if (requestId === requestIdRef.current) setIsLoading(false);
    }
  };

  const closeProperty = () => {
    requestIdRef.current += 1;
    setSelectedProperty(null);
    setError(null);
    setEnrichError(null);
    setIsLoading(false);
    setIsEnriching(false);
  };

  const enrichSelected = async () => {
    if (!selectedProperty) return;
    setIsEnriching(true);
    setEnrichError(null);
    try {
      const enriched = await enrichProperty(selectedProperty.id);
      setSelectedProperty(enriched);
    } catch (err: unknown) {
      setEnrichError(err instanceof Error ? err.message : "Failed to enrich property");
    } finally {
      setIsEnriching(false);
    }
  };

  return {
    selectedProperty,
    isLoading,
    error,
    isEnriching,
    enrichError,
    openProperty,
    closeProperty,
    enrichSelected,
  };
}
