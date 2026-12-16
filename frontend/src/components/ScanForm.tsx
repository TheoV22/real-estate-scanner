import React from "react";
import { MapPin, Radar, X } from "lucide-react";
import { LILLE, LILLE_POSTAL_LABEL } from "../config/location";

interface ScanFormProps {
  maxPrice: string;
  minSurface: string;
  limit: string;
  onMaxPriceChange: (value: string) => void;
  onMinSurfaceChange: (value: string) => void;
  onLimitChange: (value: string) => void;
  onSubmit: (e: React.FormEvent) => void;
  onClose: () => void;
}

export const ScanForm: React.FC<ScanFormProps> = ({
  maxPrice,
  minSurface,
  limit,
  onMaxPriceChange,
  onMinSurfaceChange,
  onLimitChange,
  onSubmit,
  onClose,
}) => {
  return (
    <div className="bg-white w-full max-w-lg rounded-3xl overflow-hidden shadow-2xl border border-slate-100 animate-in fade-in zoom-in duration-200">
      <div className="p-6 border-b border-slate-100 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-brand-100 text-brand-600 rounded-xl">
            <Radar className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-slate-900">Scan Portal</h3>
            <p className="text-xs text-slate-500">Live extraction from French portals</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close scan modal"
          className="p-2 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-100 transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <form onSubmit={onSubmit} className="p-6 space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Target Location</label>
          <div className="flex items-center gap-2 px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm">
            <MapPin className="w-4 h-4 text-brand-500" />
            <span className="font-semibold text-slate-800">{LILLE.city}</span>
            <span className="text-slate-400">·</span>
            <span className="text-slate-500">{LILLE_POSTAL_LABEL}</span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Max Price (€)</label>
            <input
              type="number"
              value={maxPrice}
              onChange={(e) => onMaxPriceChange(e.target.value)}
              placeholder="Max price"
              className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Min Surface (m²)
            </label>
            <input
              type="number"
              value={minSurface}
              onChange={(e) => onMinSurfaceChange(e.target.value)}
              placeholder="Min area"
              className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Fetch Limit</label>
          <input
            type="number"
            min="5"
            max="100"
            value={limit}
            onChange={(e) => onLimitChange(e.target.value)}
            className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 focus:outline-none"
          />
        </div>

        <div className="pt-4 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 rounded-xl transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            className="flex items-center gap-2 px-6 py-2.5 text-sm font-bold text-white bg-brand-600 hover:bg-brand-500 rounded-xl transition-all shadow-md shadow-brand-600/30"
          >
            <Radar className="w-4 h-4" />
            <span>Start Extraction</span>
          </button>
        </div>
      </form>
    </div>
  );
};
