import React, { useState } from "react";
import { X, Radar, Loader2, Sparkles, MapPin } from "lucide-react";
import { ScanRequest, ScanResponse } from "../types/property";

interface ScanModalProps {
  isOpen: boolean;
  onClose: () => void;
  onScan: (request: ScanRequest) => Promise<ScanResponse | void>;
}

export const ScanModal: React.FC<ScanModalProps> = ({ isOpen, onClose, onScan }) => {
  const [city, setCity] = useState("Paris");
  const [maxPrice, setMaxPrice] = useState("450000");
  const [minSurface, setMinSurface] = useState("30");
  const [limit, setLimit] = useState("30");
  const [isScanning, setIsScanning] = useState(false);
  const [lastResult, setLastResult] = useState<ScanResponse | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsScanning(true);
    setLastResult(null);
    try {
      const res = await onScan({
        city,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_surface: minSurface ? Number(minSurface) : undefined,
        limit: limit ? Number(limit) : 30,
      });
      if (res) {
        setLastResult(res);
      }
    } finally {
      setIsScanning(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white w-full max-w-lg rounded-3xl overflow-hidden shadow-2xl border border-slate-100 animate-in fade-in zoom-in duration-200">
        <div className="p-6 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-blue-100 text-blue-600 rounded-xl">
              <Radar className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-slate-900">Scan Portal</h3>
              <p className="text-xs text-slate-500">Live extraction from Bien'ici France</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Target City / Department</label>
            <div className="relative">
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                required
                placeholder="e.g. Paris, Lyon, Bordeaux, Marseille..."
                className="w-full pl-9 pr-3 py-2.5 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
              />
              <MapPin className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Max Price (€)</label>
              <input
                type="number"
                value={maxPrice}
                onChange={(e) => setMaxPrice(e.target.value)}
                placeholder="Max price"
                className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Min Surface (m²)</label>
              <input
                type="number"
                value={minSurface}
                onChange={(e) => setMinSurface(e.target.value)}
                placeholder="Min area"
                className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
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
              onChange={(e) => setLimit(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
            />
          </div>

          {lastResult && (
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-2xl text-xs space-y-1 text-emerald-900">
              <p className="font-bold flex items-center gap-1.5 text-emerald-800">
                <Sparkles className="w-4 h-4 text-emerald-600" />
                Scan Completed Successfully!
              </p>
              <p>• Scanned: <b>{lastResult.scanned_count}</b> listings</p>
              <p>• New Deals Saved: <b>{lastResult.new_count}</b></p>
              <p>• High Yield Bargains: <b>{lastResult.high_yield_count}</b></p>
            </div>
          )}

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
              disabled={isScanning}
              className="flex items-center gap-2 px-6 py-2.5 text-sm font-bold text-white bg-blue-600 hover:bg-blue-500 rounded-xl transition-all shadow-md shadow-blue-600/30 disabled:opacity-50"
            >
              {isScanning ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Scanning Bien'ici...</span>
                </>
              ) : (
                <>
                  <Radar className="w-4 h-4" />
                  <span>Start Extraction</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
