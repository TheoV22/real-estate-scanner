import React from "react";
import { ArrowLeft, CheckCircle2, RotateCcw } from "lucide-react";
import { ScanResponse } from "../types/property";

interface ScanSuccessCardProps {
  result: ScanResponse;
  onRestart: () => void;
  onBackToDashboard: () => void;
}

export const ScanSuccessCard: React.FC<ScanSuccessCardProps> = ({
  result,
  onRestart,
  onBackToDashboard,
}) => {
  return (
    <div className="bg-white w-full max-w-sm rounded-3xl shadow-2xl border border-slate-100 p-6 animate-in fade-in zoom-in duration-200">
      <div className="flex flex-col items-center text-center">
        <div className="w-14 h-14 bg-emerald-50 text-emerald-600 rounded-2xl flex items-center justify-center mb-4">
          <CheckCircle2 className="w-7 h-7" />
        </div>
        <h3 className="text-base font-bold text-slate-900">Scan Completed Successfully!</h3>
        <div className="mt-4 w-full rounded-2xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-left text-sm text-emerald-900 space-y-1.5">
          <p>
            • Scanned: <b>{result.scanned_count}</b> listings
          </p>
          <p>
            • New Listings Saved: <b>{result.new_count}</b>
          </p>
          <p>
            • Duplicates Skipped: <b>{result.duplicate_count}</b>
          </p>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-2">
        <button
          type="button"
          onClick={onRestart}
          className="flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-bold text-white bg-brand-600 hover:bg-brand-500 rounded-xl transition-colors shadow-md shadow-brand-600/25"
        >
          <RotateCcw className="w-4 h-4" />
          <span>Start new extraction</span>
        </button>
        <button
          type="button"
          onClick={onBackToDashboard}
          className="flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-100 rounded-xl transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to dashboard</span>
        </button>
      </div>
    </div>
  );
};
