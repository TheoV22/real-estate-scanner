import React from "react";
import { AlertCircle, ArrowLeft, RotateCcw } from "lucide-react";

interface ScanErrorCardProps {
  message: string;
  onRetry: () => void;
  onBackToDashboard: () => void;
}

export const ScanErrorCard: React.FC<ScanErrorCardProps> = ({
  message,
  onRetry,
  onBackToDashboard,
}) => {
  return (
    <div className="bg-white w-full max-w-sm rounded-3xl shadow-2xl border border-slate-100 p-6 animate-in fade-in zoom-in duration-200">
      <div className="flex flex-col items-center text-center">
        <div className="w-14 h-14 bg-rose-50 text-rose-600 rounded-2xl flex items-center justify-center mb-4">
          <AlertCircle className="w-7 h-7" />
        </div>
        <h3 className="text-base font-bold text-slate-900">Scan failed</h3>
        <p className="text-sm text-slate-500 mt-2">{message}</p>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-2">
        <button
          type="button"
          onClick={onRetry}
          className="flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-bold text-white bg-brand-600 hover:bg-brand-500 rounded-xl transition-colors shadow-md shadow-brand-600/25"
        >
          <RotateCcw className="w-4 h-4" />
          <span>Try again</span>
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
