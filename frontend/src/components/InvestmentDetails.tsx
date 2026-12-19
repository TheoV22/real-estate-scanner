import React from "react";
import { Investment } from "../types/property";

interface InvestmentDetailsProps {
  investment: Investment;
}

const euro = (value: number | null): string | null =>
  value === null ? null : `${value.toLocaleString("fr-FR")} €`;

const yesNo = (value: boolean | null): string | null =>
  value === null ? null : value ? "Oui" : "Non";

const text = (value: string | number | null): string | null =>
  value === null || value === "" ? null : String(value);

const sectionRows = (entries: [string, string | null][]): [string, string][] =>
  entries.filter((entry): entry is [string, string] => entry[1] !== null);

export const InvestmentDetails: React.FC<InvestmentDetailsProps> = ({ investment: inv }) => {
  const hasData =
    inv.detail_fetched_at !== null ||
    inv.is_coprop !== null ||
    inv.coprop_lots_count !== null ||
    inv.charges_monthly !== null ||
    inv.reference !== null ||
    inv.energy_grade !== "UNKNOWN" ||
    inv.ghg_grade !== "UNKNOWN" ||
    inv.price_history.length > 0;
  if (!hasData) return null;

  const financials = sectionRows([
    ["Charges / mois", euro(inv.charges_monthly)],
    ["Charges annuelles copro", euro(inv.coprop_annual_charges)],
    ["Charges par lot", euro(inv.coprop_charges_per_lot)],
    ["Taxe foncière", euro(inv.property_tax_annual)],
    ["Prix hors honoraires", euro(inv.price_without_fees)],
    ["Honoraires agence", euro(inv.agency_fees)],
    ["% honoraires", inv.agency_fee_percentage === null ? null : `${inv.agency_fee_percentage}%`],
    ["Honoraires à charge", text(inv.fees_charged_to)],
    ["Frais de notaire", euro(inv.notary_fees)],
    ["Reste à charge", text(inv.notary_fees_payer)],
    ["Baisse de prix", yesNo(inv.price_reduced)],
    ["Exclusivité", yesNo(inv.is_exclusive)],
  ]);

  const copro = sectionRows([
    ["Copropriété", yesNo(inv.is_coprop)],
    ["Lots", text(inv.coprop_lots_count)],
    ["Lots occupés", text(inv.coprop_occupied_lots_count)],
    ["Procédure syndic", yesNo(inv.coprop_has_procedure)],
    ["Syndic", text(inv.coprop_syndic_name)],
    ["Détail procédure", text(inv.coprop_procedure_details)],
  ]);

  const diagnostics = sectionRows([
    ["DPE", inv.energy_grade === "UNKNOWN" ? null : inv.energy_grade],
    ["Consommation", inv.energy_consumption === null ? null : `${inv.energy_consumption} kWh/m²/an`],
    ["GES", inv.ghg_grade === "UNKNOWN" ? null : inv.ghg_grade],
    ["Émissions GES", inv.ghg_emission === null ? null : `${inv.ghg_emission} kg CO₂/m²/an`],
    ["Date DPE", text(inv.dpe_date)],
    ["Coût énergie min", euro(inv.energy_cost_annual_min)],
    ["Coût énergie max", euro(inv.energy_cost_annual_max)],
    ["Chauffage", inv.heating_type === "UNKNOWN" ? null : inv.heating_type],
    ["Travaux à prévoir", yesNo(inv.work_to_do)],
    ["État", inv.building_condition === "UNKNOWN" ? null : inv.building_condition],
  ]);

  const structure = sectionRows([
    ["Surface Carrez", inv.carrez_surface === null ? null : `${inv.carrez_surface} m²`],
    ["Terrain", inv.land_surface === null ? null : `${inv.land_surface} m²`],
    ["Étage", inv.floor === null ? null : `${inv.floor}${inv.total_floors ? `/${inv.total_floors}` : ""}`],
    ["Année", text(inv.construction_year)],
    ["Exposition", text(inv.exposure)],
    ["SDB / douches / WC", inv.bathrooms === null && inv.shower_rooms === null && inv.toilets === null
      ? null
      : `${inv.bathrooms ?? 0} / ${inv.shower_rooms ?? 0} / ${inv.toilets ?? 0}`],
    ["Ascenseur", yesNo(inv.has_elevator)],
    ["Balcon / terrasse", yesNo(inv.has_balcony) ?? yesNo(inv.has_terrace)],
    ["Jardin / piscine", yesNo(inv.has_garden) ?? yesNo(inv.has_pool)],
    ["Parking / garage", inv.parking_places ? `${inv.parking_places} place(s)` : yesNo(inv.has_parking) ?? yesNo(inv.has_garage)],
    ["Cave / meublé", yesNo(inv.has_cellar) ?? yesNo(inv.is_furnished)],
    ["Fibre", yesNo(inv.has_fiber)],
  ]);

  const contact = sectionRows([
    ["Référence", text(inv.reference)],
    ["Mandat", text(inv.mandate_reference)],
    ["Agence", text(inv.agency_name)],
    ["Ville agence", text(inv.agency_city)],
    ["Type vendeur", text(inv.seller_type)],
    ["Email / téléphone", inv.has_contact_email === null && inv.has_contact_phone === null
      ? null
      : `${inv.has_contact_email ? "Email" : ""}${inv.has_contact_email && inv.has_contact_phone ? " + " : ""}${inv.has_contact_phone ? "Téléphone" : ""}`],
    ["Quartier", text(inv.neighborhood)],
    ["Adresse exacte", yesNo(inv.is_address_exact)],
  ]);

  return (
    <div className="border border-slate-200 rounded-2xl p-5 space-y-4 bg-white">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-800">Investment Intelligence</h3>
        <span className="text-[11px] px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 font-semibold">
          {inv.detail_fetched_at ? "Detail page enriched" : "Summary data"}
        </span>
      </div>
      {[["Finances & copropriété", [...financials, ...copro]], ["Diagnostics & énergie", diagnostics], ["Structure & équipements", structure], ["Contact & source", contact]].map(
        ([title, rows]) =>
          (rows as [string, string][]).length > 0 && (
            <div key={title as string}>
              <h4 className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2">{title}</h4>
              <dl className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
                {(rows as [string, string][]).map(([label, value]) => (
                  <div key={label} className="bg-slate-50 rounded-lg p-2 border border-slate-100">
                    <dt className="text-slate-500">{label}</dt>
                    <dd className="font-semibold text-slate-800 break-words">{value}</dd>
                  </div>
                ))}
              </dl>
            </div>
          )
      )}
      {inv.price_history.length > 0 && (
        <div>
          <h4 className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2">Historique des prix</h4>
          <div className="space-y-1">
            {inv.price_history.map((entry, index) => (
              <div key={`${entry.price}-${index}`} className="text-xs flex justify-between bg-slate-50 rounded-lg px-3 py-1.5">
                <span className="font-semibold text-slate-800">{entry.price.toLocaleString("fr-FR")} €</span>
                <span className="text-slate-500">
                  {entry.date ? new Date(entry.date).toLocaleDateString("fr-FR") : ""} {entry.variation ?? ""}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
      {inv.proximity.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {inv.proximity.map((item) => (
            <span key={item} className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-medium">
              {item}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};
