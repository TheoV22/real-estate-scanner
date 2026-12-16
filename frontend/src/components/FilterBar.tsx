import React from "react";
import { MapPin } from "lucide-react";
import { LILLE, LILLE_POSTAL_LABEL } from "../config/location";

interface FilterBarProps {
  dealScore: string;
  setDealScore: (score: string) => void;
  maxPrice: string;
  setMaxPrice: (price: string) => void;
  minSurface: string;
  setMinSurface: (surface: string) => void;
}

const inputClass =
  "w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors";

export const FilterBar: React.FC<FilterBarProps> = ({
  dealScore,
  setDealScore,
  maxPrice,
  setMaxPrice,
  minSurface,
  setMinSurface,
}) => {
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm mb-6">
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <span className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-slate-900 text-white shadow-sm">
          <MapPin className="w-3.5 h-3.5 text-blue-400" />
          {LILLE.city}
        </span>
        <span className="text-xs text-slate-500">
          Postal codes <span className="font-medium text-slate-700">{LILLE_POSTAL_LABEL}</span>
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Deal Quality</label>
          <select value={dealScore} onChange={(e) => setDealScore(e.target.value)} className={inputClass}>
            <option value="">All Deal Types</option>
            <option value="EXCELLENT">💎 Excellent Bargain</option>
            <option value="HIGH_YIELD">🔥 High Yield</option>
            <option value="FAIR">⚖️ Fair Market</option>
            <option value="OVERPRICED">⚠️ Overpriced</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Max Budget (€)</label>
          <input
            type="number"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="e.g. 350000"
            className={inputClass}
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Min Area (m²)</label>
          <input
            type="number"
            value={minSurface}
            onChange={(e) => setMinSurface(e.target.value)}
            placeholder="e.g. 40"
            className={inputClass}
          />
        </div>
      </div>
    </div>
  );
};
