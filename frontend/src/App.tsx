import { useEffect, useState } from "react";
import { Navbar } from "./components/Navbar";
import { MetricsOverview } from "./components/MetricsOverview";
import { FilterBar } from "./components/FilterBar";
import { PropertyCard } from "./components/PropertyCard";
import { PropertyDetailModal } from "./components/PropertyDetailModal";
import { ScanModal } from "./components/ScanModal";
import { PropertySummary, ScanRequest, ScanResponse } from "./types/property";
import { fetchProperties, triggerScan } from "./services/api";
import { usePropertyDetail } from "./hooks/usePropertyDetail";
import { LILLE, LILLE_POSTAL_LABEL } from "./config/location";
import { AlertCircle, Building2, Loader2, Sparkles } from "lucide-react";

export function App() {
  const [properties, setProperties] = useState<PropertySummary[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isScanModalOpen, setIsScanModalOpen] = useState(false);
  const detail = usePropertyDetail();

  // Filters state
  const [maxPrice, setMaxPrice] = useState("");
  const [minSurface, setMinSurface] = useState("");

  const loadProperties = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchProperties({
        postal_codes: LILLE.postalCodes,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_surface: minSurface ? Number(minSurface) : undefined,
      });
      setProperties(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load properties");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadProperties();
  }, [maxPrice, minSurface]);

  const handleScan = async (request: ScanRequest): Promise<ScanResponse> => {
    try {
      const res = await triggerScan(request);
      await loadProperties();
      return res;
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Scan failed";
      setError(message);
      throw new Error(message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans">
      <Navbar
        onOpenScan={() => setIsScanModalOpen(true)}
        onRefresh={loadProperties}
        isLoading={isLoading}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <MetricsOverview properties={properties} />

        <FilterBar
          maxPrice={maxPrice}
          setMaxPrice={setMaxPrice}
          minSurface={minSurface}
          setMinSurface={setMinSurface}
        />

        {error && (
          <div className="mb-6 p-4 bg-rose-50 border border-rose-200 rounded-2xl flex items-center gap-3 text-rose-800 text-sm">
            <AlertCircle className="w-5 h-5 flex-shrink-0 text-rose-600" />
            <p className="flex-1">{error}</p>
            <button
              onClick={loadProperties}
              className="text-xs font-bold underline hover:text-rose-900"
            >
              Retry
            </button>
          </div>
        )}

        {isLoading && properties.length === 0 ? (
          <div className="py-20 flex flex-col items-center justify-center text-slate-400">
            <Loader2 className="w-10 h-10 animate-spin text-blue-600 mb-3" />
            <p className="text-sm font-medium">Loading properties from database...</p>
          </div>
        ) : properties.length === 0 ? (
          <div className="bg-white border border-slate-200/80 rounded-3xl p-12 text-center max-w-md mx-auto shadow-sm">
            <div className="w-16 h-16 bg-blue-50 text-blue-600 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Building2 className="w-8 h-8" />
            </div>
            <h3 className="text-lg font-bold text-slate-800 mb-1">No {LILLE.city} listings found</h3>
            <p className="text-sm text-slate-500 mb-6">
              Launch a scan of {LILLE.city} ({LILLE_POSTAL_LABEL}) to extract properties from French
              portals, or adjust your filter criteria.
            </p>
            <button
              onClick={() => setIsScanModalOpen(true)}
              className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm rounded-xl shadow-md shadow-blue-600/30 transition-all"
            >
              <Sparkles className="w-4 h-4" />
              <span>Launch First Scan</span>
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {properties.map((prop) => (
              <PropertyCard
                key={prop.id}
                property={prop}
                onSelect={(summary) => {
                  void detail.openProperty(summary);
                }}
              />
            ))}
          </div>
        )}
      </main>

      <footer className="bg-white border-t border-slate-200/80 py-6 text-center text-xs text-slate-400">
        <p>{LILLE.city} Real Estate Scanner — Hexagonal Architecture & TAD Living Documentation</p>
      </footer>

      <ScanModal
        isOpen={isScanModalOpen}
        onClose={() => setIsScanModalOpen(false)}
        onScan={handleScan}
      />

      <PropertyDetailModal
        property={detail.selectedProperty}
        isLoading={detail.isLoading}
        error={detail.error}
        isEnriching={detail.isEnriching}
        enrichError={detail.enrichError}
        onEnrich={() => {
          void detail.enrichSelected();
        }}
        onClose={detail.closeProperty}
      />
    </div>
  );
}

export default App;
