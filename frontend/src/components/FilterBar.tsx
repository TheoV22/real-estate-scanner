import React from "react";
import { Search } from "lucide-react";

interface FilterBarProps {
  city: string;
  setCity: (city: string) => void;
  dealScore: string;
  setDealScore: (score: string) => void;
  maxPrice: string;
  setMaxPrice: (price: string) => void;
  minSurface: string;
  setMinSurface: (surface: string) => void;
}

const TOP_CITIES = ["All", "Paris", "Lyon", "Marseille", "Bordeaux", "Nice", "Lille", "Toulouse", "Nantes"];

export const FilterBar: React.FC<FilterBarProps> = ({
  city,
  setCity,
  dealScore,
  setDealScore,
  maxPrice,
  setMaxPrice,
  minSurface,
  setMinSurface,
}) => {
  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm mb-6">
      <div className="flex flex-wrap gap-2 mb-4">
        {TOP_CITIES.map((c) => {
          const isSelected = c === "All" ? city === "" : city.toLowerCase() === c.toLowerCase();
          return (
            <button
              key={c}
              onClick={() => {
                setCity(c === "All" ? "" : c);
              }}
              className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition-all ${
                isSelected
                  ? "bg-slate-900 text-white shadow-sm"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {c}
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
        <div className="relative">
          <label className="block text-xs font-medium text-slate-500 mb-1">City / Region</label>
          <div className="relative">
            <input
              type="text"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="Search by city..."
              className="w-full pl-9 pr-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
            />
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Deal Quality</label>
          <select
            value={dealScore}
            onChange={(e) => setDealScore(e.target.value)}
            className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
          >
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
            className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Min Area (m²)</label>
          <input
            type="number"
            value={minSurface}
            onChange={(e) => setMinSurface(e.target.value)}
            placeholder="e.g. 40"
            className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
          />
        </div>
      </div>
    </div>
  );
};
