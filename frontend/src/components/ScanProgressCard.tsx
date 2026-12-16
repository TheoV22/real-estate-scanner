import React from "react";
import { Loader2, Radar, X } from "lucide-react";

interface ScanProgressCardProps {
  city: string;
  postalLabel: string;
  onClose: () => void;
}

export const ScanProgressCard: React.FC<ScanProgressCardProps> = ({
  city,
  postalLabel,
  onClose,
}) => {
  return (
    <div className="relative bg-white w-full max-w-sm rounded-3xl shadow-2xl border border-slate-100 p-8 text-center animate-in fade-in zoom-in duration-200">
      <button
        type="button"
        onClick={onClose}
        aria-label="Close scan"
        className="absolute top-4 right-4 p-2 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-100 transition-colors"
      >
        <X className="w-4 h-4" />
      </button>

      <div className="w-16 h-16 bg-brand-50 text-brand-600 rounded-2xl flex items-center justify-center mx-auto mb-5">
        <Radar className="w-8 h-8" />
      </div>

      <Loader2 className="w-8 h-8 animate-spin text-brand-600 mx-auto mb-4" />
      <h3 className="text-lg font-bold text-slate-900">Scanning {city}</h3>
      <p className="text-sm text-slate-500 mt-1">{postalLabel}</p>
      <p className="text-xs text-slate-400 mt-4">
        Fetching live listings from the selected portals. This can take a moment.
      </p>
    </div>
  );
};
