/**
 * The dashboard is intentionally specialised to Lille for now.
 *
 * The backend stays location-agnostic and accepts arbitrary `city` / `postal_codes`
 * filters; this profile is the single place the frontend pins its coverage area.
 */
export interface LocationProfile {
  readonly city: string;
  readonly postalCodes: string[];
}

export const LILLE: LocationProfile = {
  city: "Lille",
  postalCodes: ["59000", "59800"],
};

export const LILLE_POSTAL_LABEL = LILLE.postalCodes.join(" · ");
