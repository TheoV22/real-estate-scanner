import React from "react";
import { Euro, Building } from "lucide-react";
import { PropertySummary } from "../types/property";

interface MetricsOverviewProps {
  properties: PropertySummary[];
}

export const MetricsOverview: React.FC<MetricsOverviewProps> = ({ properties }) => {
  const totalCount = properties.length;

  const avgPricePerSqm =
    totalCount > 0
      ? Math.round(
          properties.reduce((sum, p) => sum + p.price_per_sqm, 0) / totalCount
        )
      : 0;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
      <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
        <div className="p-3 bg-blue-50 text-blue-600 rounded-xl">
          <Building className="w-6 h-6" />
        </div>
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">Properties</p>
          <h3 className="text-2xl font-bold text-slate-800">{totalCount}</h3>
        </div>
      </div>

      <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
        <div className="p-3 bg-purple-50 text-purple-600 rounded-xl">
          <Euro className="w-6 h-6" />
        </div>
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">Avg Price / m²</p>
          <h3 className="text-2xl font-bold text-slate-800">{avgPricePerSqm > 0 ? `${avgPricePerSqm.toLocaleString()} €` : "-"}</h3>
        </div>
      </div>
    </div>
  );
};
