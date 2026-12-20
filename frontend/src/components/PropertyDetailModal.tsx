import React from "react";
import { AlertCircle, ExternalLink, Loader2, RefreshCw, X } from "lucide-react";
import { PropertyDetail } from "../types/property";
import { InvestmentDetails } from "./InvestmentDetails";
import { PropertyDetailFacts } from "./PropertyDetailFacts";
import { PropertyDetailHero } from "./PropertyDetailHero";

const SOURCE_LABELS: Record<string, string> = {
  bienici: "Bien'ici",
  paruvendu: "ParuVendu",
  notaires: "Notaires",
};

interface PropertyDetailModalProps {
  property: PropertyDetail | null;
  isLoading: boolean;
  error: string | null;
  isEnriching: boolean;
  enrichError: string | null;
  onEnrich: () => void;
  onClose: () => void;
}

export const PropertyDetailModal: React.FC<PropertyDetailModalProps> = ({
  property,
  isLoading,
  error,
  isEnriching,
  enrichError,
  onEnrich,
  onClose,
}) => {
  if (!property && !isLoading && !error) return null;
  const sourceLabel = property ? SOURCE_LABELS[property.source] ?? property.source : "";

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="relative bg-white w-full max-w-3xl rounded-3xl overflow-hidden shadow-2xl border border-slate-100 animate-in fade-in zoom-in duration-200">
        <button
          onClick={onClose}
          aria-label="Close property details"
          className="absolute top-4 right-4 z-10 p-2 rounded-full bg-slate-900/70 text-white hover:bg-slate-900 transition-colors"
        >
          <X className="w-5 h-5" />
        </button>

        {isLoading && !property && (
          <div className="p-16 flex flex-col items-center justify-center text-slate-500 gap-3">
            <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
            <p className="text-sm font-medium">Loading property details...</p>
          </div>
        )}

        {error && !property && (
          <div className="p-12 flex flex-col items-center text-center gap-3">
            <AlertCircle className="w-8 h-8 text-rose-500" />
            <p className="text-sm text-rose-700">{error}</p>
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
            >
              Close
            </button>
          </div>
        )}

        {property && (
          <>
            <PropertyDetailHero property={property} />

            <div className="p-6 space-y-6">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
                  <p className="text-xs text-slate-500">Price</p>
                  <p className="text-lg font-extrabold text-slate-900">
                    {property.price.toLocaleString()} €
                  </p>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
                  <p className="text-xs text-slate-500">Surface</p>
                  <p className="text-lg font-extrabold text-slate-900">{property.surface} m²</p>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
                  <p className="text-xs text-slate-500">Price / m²</p>
                  <p className="text-lg font-extrabold text-slate-900">
                    {property.price_per_sqm.toLocaleString()} €
                  </p>
                </div>
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
                  <p className="text-xs text-slate-500">DPE</p>
                  <p className="text-lg font-extrabold text-slate-900">
                    {property.energy_grade === "UNKNOWN" ? "-" : property.energy_grade}
                  </p>
                </div>
              </div>

              <PropertyDetailFacts property={property} />
              <InvestmentDetails investment={property.investment} />

              {property.description && (
                <div>
                  <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
                    Description
                  </h4>
                  <p className="text-sm text-slate-600 leading-relaxed max-h-36 overflow-y-auto whitespace-pre-line bg-slate-50 p-4 rounded-xl border border-slate-100">
                    {property.description}
                  </p>
                </div>
              )}

              {enrichError && (
                <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2">
                  {enrichError}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-slate-100">
                <span className="text-xs text-slate-400">
                  Source: {sourceLabel} ({property.external_id})
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={onEnrich}
                    disabled={isEnriching}
                    className="flex items-center gap-2 px-4 py-2.5 bg-slate-100 hover:bg-slate-200 disabled:opacity-60 text-slate-700 text-sm font-semibold rounded-xl transition-all"
                  >
                    <RefreshCw className={`w-4 h-4 ${isEnriching ? "animate-spin" : ""}`} />
                    <span>{isEnriching ? "Enriching..." : "Enrich from portal"}</span>
                  </button>
                  <a
                    href={property.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold rounded-xl transition-all shadow-md shadow-blue-600/30"
                  >
                    <span>View on {sourceLabel}</span>
                    <ExternalLink className="w-4 h-4" />
                  </a>
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
