import React from "react";
import { Home, MapPin, Maximize2, TrendingUp } from "lucide-react";
import { Property } from "../types/property";

interface PropertyCardProps {
  property: Property;
  onSelect: (property: Property) => void;
}

export const PropertyCard: React.FC<PropertyCardProps> = ({ property, onSelect }) => {
  const valuation = property.valuation;

  const getScoreBadge = () => {
    switch (valuation?.deal_score) {
      case "EXCELLENT":
        return <span className="px-2.5 py-1 text-xs font-bold rounded-lg bg-emerald-100 text-emerald-800 border border-emerald-300 shadow-sm">💎 Excellent ({valuation.discount_percentage > 0 ? `-${valuation.discount_percentage}%` : ""})</span>;
      case "HIGH_YIELD":
        return <span className="px-2.5 py-1 text-xs font-bold rounded-lg bg-amber-100 text-amber-800 border border-amber-300 shadow-sm">🔥 High Yield ({valuation.estimated_gross_yield}%)</span>;
      case "OVERPRICED":
        return <span className="px-2.5 py-1 text-xs font-semibold rounded-lg bg-rose-100 text-rose-800 border border-rose-200">⚠️ Overpriced</span>;
      default:
        return <span className="px-2.5 py-1 text-xs font-medium rounded-lg bg-slate-100 text-slate-700">⚖️ Fair Market</span>;
    }
  };

  const getDpeColor = (dpe: string) => {
    switch (dpe) {
      case "A": return "bg-emerald-500 text-white";
      case "B": return "bg-teal-500 text-white";
      case "C": return "bg-lime-500 text-white";
      case "D": return "bg-amber-500 text-white";
      case "E": return "bg-orange-500 text-white";
      case "F": return "bg-rose-500 text-white";
      case "G": return "bg-red-700 text-white";
      default: return "bg-slate-300 text-slate-700";
    }
  };

  return (
    <div
      onClick={() => onSelect(property)}
      className="group bg-white rounded-2xl border border-slate-200/80 overflow-hidden shadow-sm hover:shadow-xl hover:border-blue-400/50 transition-all duration-300 flex flex-col cursor-pointer"
    >
      <div className="relative h-48 bg-slate-100 overflow-hidden">
        {property.images && property.images.length > 0 ? (
          <img
            src={property.images[0]}
            alt={property.title}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
            onError={(e) => {
              (e.target as HTMLElement).style.display = "none";
            }}
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-slate-100 to-slate-200 text-slate-400">
            <Home className="w-12 h-12 stroke-[1.2]" />
          </div>
        )}

        <div className="absolute top-3 left-3 flex flex-wrap gap-1.5">
          {getScoreBadge()}
        </div>

        {property.energy_grade && property.energy_grade !== "UNKNOWN" && (
          <div className={`absolute top-3 right-3 px-2 py-0.5 text-xs font-bold rounded shadow ${getDpeColor(property.energy_grade)}`}>
            DPE {property.energy_grade}
          </div>
        )}

        <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between text-xs text-white bg-slate-900/80 backdrop-blur-sm px-3 py-1.5 rounded-lg">
          <span className="font-semibold">{property.property_type.toUpperCase()}</span>
          <span>{property.price_per_sqm.toLocaleString()} €/m²</span>
        </div>
      </div>

      <div className="p-5 flex-1 flex flex-col justify-between">
        <div>
          <div className="flex items-center text-xs text-slate-500 mb-1.5 gap-1">
            <MapPin className="w-3.5 h-3.5 text-blue-500" />
            <span className="font-medium text-slate-700">{property.city}</span>
            {property.postal_code && <span>({property.postal_code})</span>}
          </div>

          <h4 className="text-base font-bold text-slate-800 line-clamp-1 mb-2 group-hover:text-blue-600 transition-colors">
            {property.title}
          </h4>

          <div className="flex items-center gap-3 text-xs text-slate-600 mb-4">
            <span className="flex items-center gap-1 font-semibold text-slate-800">
              <Maximize2 className="w-3.5 h-3.5 text-slate-400" />
              {property.surface} m²
            </span>
            {property.rooms && (
              <span>• {property.rooms} {property.rooms > 1 ? "pièces" : "pièce"}</span>
            )}
            {property.bedrooms && (
              <span>• {property.bedrooms} ch.</span>
            )}
          </div>
        </div>

        <div className="pt-3 border-t border-slate-100 flex items-end justify-between">
          <div>
            <p className="text-xs text-slate-400">Price</p>
            <p className="text-xl font-extrabold text-slate-900">
              {property.price.toLocaleString()} €
            </p>
          </div>

          {valuation && (
            <div className="text-right">
              <p className="text-xs text-slate-400">Gross Yield</p>
              <p className="text-sm font-bold text-emerald-600 flex items-center justify-end gap-0.5">
                <TrendingUp className="w-3.5 h-3.5" />
                {valuation.estimated_gross_yield}%
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
