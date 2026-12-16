import React from "react";
import { Building2, Download, Radar, RefreshCw } from "lucide-react";
import { getExcelDownloadUrl } from "../services/api";
import { LILLE } from "../config/location";

interface NavbarProps {
  onOpenScan: () => void;
  onRefresh: () => void;
  isLoading: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({ onOpenScan, onRefresh, isLoading }) => {
  return (
    <header className="bg-slate-900 border-b border-slate-800 sticky top-0 z-30 shadow-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-lg shadow-blue-500/30">
            <Building2 className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
              Real Estate Scanner
              <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30">
                {LILLE.city}
              </span>
            </h1>
            <p className="text-xs text-slate-400">{LILLE.city} Scanner & Deal Evaluator</p>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <button
            onClick={onRefresh}
            disabled={isLoading}
            className="p-2 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800 transition-colors"
            title="Refresh listings"
          >
            <RefreshCw className={`w-5 h-5 ${isLoading ? "animate-spin text-blue-400" : ""}`} />
          </button>

          <a
            href={getExcelDownloadUrl()}
            download
            className="flex items-center space-x-2 px-3.5 py-2 text-sm font-medium text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-lg transition-colors shadow-sm"
          >
            <Download className="w-4 h-4 text-emerald-400" />
            <span className="hidden sm:inline">Export Excel</span>
          </a>

          <button
            onClick={onOpenScan}
            className="flex items-center space-x-2 px-4 py-2 text-sm font-semibold text-white bg-blue-600 hover:bg-blue-500 rounded-lg transition-colors shadow-md shadow-blue-600/30"
          >
            <Radar className="w-4 h-4" />
            <span>Launch Scan</span>
          </button>
        </div>
      </div>
    </header>
  );
};
