import React from "react";
import { Building, MapPin } from "lucide-react";
import { PropertyDetail } from "../types/property";

interface PropertyDetailHeroProps {
  property: PropertyDetail;
}

export const PropertyDetailHero: React.FC<PropertyDetailHeroProps> = ({ property }) => {
  return (
    <div className="relative h-64 bg-slate-900">
      {property.images.length > 0 ? (
        <img
          src={property.images[0]}
          alt={property.title}
          className="w-full h-full object-cover opacity-90"
        />
      ) : (
        <div className="w-full h-full flex items-center justify-center text-slate-500">
          <Building className="w-16 h-16" />
        </div>
      )}
      <div className="absolute bottom-4 left-4 right-4 text-white">
        <div className="flex items-center gap-2 mb-1">
          <span className="px-2.5 py-0.5 rounded-md bg-blue-600 font-semibold text-xs uppercase">
            {property.property_type}
          </span>
          <span className="text-xs bg-slate-900/80 px-2 py-0.5 rounded-md flex items-center gap-1">
            <MapPin className="w-3 h-3 text-blue-400" /> {property.city} ({property.postal_code})
          </span>
        </div>
        <h2 className="text-xl font-bold line-clamp-1">{property.title}</h2>
      </div>
    </div>
  );
};
