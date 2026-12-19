import React from "react";
import { X, ExternalLink, MapPin, Building, TrendingUp } from "lucide-react";
import { Property } from "../types/property";
import { LILLE } from "../config/location";
import { InvestmentDetails } from "./InvestmentDetails";

const SOURCE_LABELS: Record<string, string> = {
  bienici: "Bien'ici",
  paruvendu: "ParuVendu",
  notaires: "Notaires",
};

interface PropertyDetailModalProps {
  property: Property | null;
  onClose: () => void;
}

export const PropertyDetailModal: React.FC<PropertyDetailModalProps> = ({ property, onClose }) => {
  if (!property) return null;
  const valuation = property.valuation;
  const sourceLabel = SOURCE_LABELS[property.source] ?? property.source;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white w-full max-w-3xl rounded-3xl overflow-hidden shadow-2xl border border-slate-100 animate-in fade-in zoom-in duration-200">
        <div className="relative h-64 bg-slate-900">
          {property.images && property.images.length > 0 ? (
            <img
              src={property.images[0]}
              alt={property.title}
              className="w-full h-full object-cover opacity-90"
            />
          ) : (
            <div className="w-full h-full flex items-center justify-center text-slate-500">
              <Building className="w-16 h-16" />
            </div>
          )}
          <button
            onClick={onClose}
            className="absolute top-4 right-4 p-2 rounded-full bg-slate-900/70 text-white hover:bg-slate-900 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
          <div className="absolute bottom-4 left-4 right-4 text-white">
            <div className="flex items-center gap-2 mb-1">
              <span className="px-2.5 py-0.5 rounded-md bg-blue-600 font-semibold text-xs uppercase">
                {property.property_type}
              </span>
              <span className="text-xs bg-slate-900/80 px-2 py-0.5 rounded-md flex items-center gap-1">
                <MapPin className="w-3 h-3 text-blue-400" /> {property.city} ({property.postal_code})
              </span>
            </div>
            <h2 className="text-xl font-bold line-clamp-1">{property.title}</h2>
          </div>
        </div>

        <div className="p-6 space-y-6">
          {/* Key metrics row */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
              <p className="text-xs text-slate-500">Price</p>
              <p className="text-lg font-extrabold text-slate-900">{property.price.toLocaleString()} €</p>
            </div>
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
              <p className="text-xs text-slate-500">Surface</p>
              <p className="text-lg font-extrabold text-slate-900">{property.surface} m²</p>
            </div>
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
              <p className="text-xs text-slate-500">Price / m²</p>
              <p className="text-lg font-extrabold text-slate-900">{property.price_per_sqm.toLocaleString()} €</p>
            </div>
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200/60">
              <p className="text-xs text-slate-500">Gross Yield</p>
              <p className="text-lg font-extrabold text-emerald-600">{valuation ? `${valuation.estimated_gross_yield}%` : "-"}</p>
            </div>
          </div>

          {/* Valuation Analysis */}
          {valuation && (
            <div className="bg-gradient-to-br from-blue-50 to-indigo-50 border border-blue-100 p-5 rounded-2xl">
              <h3 className="text-sm font-bold text-slate-800 mb-3 flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-blue-600" />
                Valuation & Investment Benchmark
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
                <div>
                  <span className="text-xs text-slate-500 block">{LILLE.city} Benchmark Price</span>
                  <span className="font-semibold text-slate-800">{valuation.estimated_market_price_per_sqm.toLocaleString()} €/m²</span>
                </div>
                <div>
                  <span className="text-xs text-slate-500 block">Market Discount</span>
                  <span className={`font-semibold ${valuation.discount_percentage >= 0 ? "text-emerald-600" : "text-rose-600"}`}>
                    {valuation.discount_percentage > 0 ? `+${valuation.discount_percentage}% discount` : `${valuation.discount_percentage}%`}
                  </span>
                </div>
                <div>
                  <span className="text-xs text-slate-500 block">Deal Category</span>
                  <span className="font-bold text-blue-700">{valuation.deal_score}</span>
                </div>
              </div>
            </div>
          )}

          {/* Investment enrichment */}
          {property.investment && <InvestmentDetails investment={property.investment} />}

          {/* Description */}
          {property.description && (
            <div>
              <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Description</h4>
              <p className="text-sm text-slate-600 leading-relaxed max-h-36 overflow-y-auto whitespace-pre-line bg-slate-50 p-4 rounded-xl border border-slate-100">
                {property.description}
              </p>
            </div>
          )}

          {/* Actions */}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <span className="text-xs text-slate-400">
              Source: {sourceLabel} ({property.external_id})
            </span>
            <a
              href={property.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold rounded-xl transition-all shadow-md shadow-blue-600/30"
            >
              <span>View on {sourceLabel}</span>
              <ExternalLink className="w-4 h-4" />
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};
