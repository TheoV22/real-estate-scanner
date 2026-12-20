import React from "react";
import { PropertyDetail } from "../types/property";

interface PropertyDetailFactsProps {
  property: PropertyDetail;
}

const euro = (value: number | null): string | null =>
  value === null ? null : `${value.toLocaleString("fr-FR")} €`;

const bool = (value: boolean | null): string | null =>
  value === null ? null : value ? "Oui" : "Non";

const floorLabel = (property: PropertyDetail): string | null => {
  if (property.is_ground_floor) return "Rez-de-chaussée";
  if (property.is_top_floor) return "Dernier étage";
  return property.floor === null ? null : `${property.floor}`;
};

export const PropertyDetailFacts: React.FC<PropertyDetailFactsProps> = ({ property }) => {
  const rows: [string, string | null][] = [
    ["Pièces", property.rooms === null ? null : String(property.rooms)],
    ["Chambres", property.bedrooms === null ? null : String(property.bedrooms)],
    ["Salles de bain", property.bathrooms === null ? null : String(property.bathrooms)],
    ["Étage", floorLabel(property)],
    ["Ascenseur", bool(property.has_elevator)],
    ["Charges / mois", euro(property.charges_monthly)],
    ["Charges annuelles", euro(property.annual_charges)],
    ["Taxe foncière", euro(property.property_tax_annual)],
    ["DPE", property.energy_grade === "UNKNOWN" ? null : property.energy_grade],
    [
      "Consommation",
      property.energy_consumption === null
        ? null
        : `${property.energy_consumption} kWh/m²/an`,
    ],
    ["GES", property.ghg_grade === "UNKNOWN" ? null : property.ghg_grade],
    ["Passoire thermique", bool(property.is_thermal_sieve)],
    ["Vendeur", property.is_private_seller ? "Particulier" : property.contact_type],
    ["Département", property.department],
    ["Photos", String(property.photos_count)],
    [
      "Publié le",
      property.published_at ? new Date(property.published_at).toLocaleDateString("fr-FR") : null,
    ],
  ];

  const visibleRows = rows.filter((row): row is [string, string] => row[1] !== null);

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
          Property details
        </h3>
        <dl className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
          {visibleRows.map(([label, value]) => (
            <div key={label} className="bg-slate-50 rounded-lg p-2 border border-slate-100">
              <dt className="text-slate-500">{label}</dt>
              <dd className="font-semibold text-slate-800 break-words">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      {property.features.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {property.features.map((feature) => (
            <span
              key={feature}
              className="text-[11px] px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 font-medium"
            >
              {feature}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};
