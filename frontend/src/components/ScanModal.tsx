import React, { useEffect, useRef, useState } from "react";
import { ScanRequest, ScanResponse } from "../types/property";
import { LILLE, LILLE_POSTAL_LABEL } from "../config/location";
import { ScanForm } from "./ScanForm";
import { ScanProgressCard } from "./ScanProgressCard";
import { ScanSuccessCard } from "./ScanSuccessCard";
import { ScanErrorCard } from "./ScanErrorCard";

type ScanPhase = "form" | "scanning" | "success" | "error";

interface ScanModalProps {
  isOpen: boolean;
  onClose: () => void;
  onScan: (request: ScanRequest) => Promise<ScanResponse>;
}

export const ScanModal: React.FC<ScanModalProps> = ({ isOpen, onClose, onScan }) => {
  const [maxPrice, setMaxPrice] = useState("450000");
  const [minSurface, setMinSurface] = useState("30");
  const [limit, setLimit] = useState("30");
  const [phase, setPhase] = useState<ScanPhase>("form");
  const [lastResult, setLastResult] = useState<ScanResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const isOpenRef = useRef(isOpen);

  useEffect(() => {
    isOpenRef.current = isOpen;
    if (!isOpen) {
      setPhase("form");
      setLastResult(null);
      setErrorMessage(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const reset = () => {
    setPhase("form");
    setLastResult(null);
    setErrorMessage(null);
  };

  const handleClose = () => {
    reset();
    onClose();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setPhase("scanning");
    setLastResult(null);
    setErrorMessage(null);
    try {
      const result = await onScan({
        postal_codes: LILLE.postalCodes,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_surface: minSurface ? Number(minSurface) : undefined,
        limit: limit ? Number(limit) : 30,
      });
      if (!isOpenRef.current) return;
      setLastResult(result);
      setPhase("success");
    } catch (err: unknown) {
      if (!isOpenRef.current) return;
      setErrorMessage(err instanceof Error ? err.message : "Scan failed");
      setPhase("error");
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      {phase === "form" && (
        <ScanForm
          maxPrice={maxPrice}
          minSurface={minSurface}
          limit={limit}
          onMaxPriceChange={setMaxPrice}
          onMinSurfaceChange={setMinSurface}
          onLimitChange={setLimit}
          onSubmit={handleSubmit}
          onClose={handleClose}
        />
      )}

      {phase === "scanning" && (
        <ScanProgressCard city={LILLE.city} postalLabel={LILLE_POSTAL_LABEL} onClose={handleClose} />
      )}

      {phase === "success" && lastResult && (
        <ScanSuccessCard
          result={lastResult}
          onRestart={reset}
          onBackToDashboard={handleClose}
        />
      )}

      {phase === "error" && (
        <ScanErrorCard
          message={errorMessage ?? "Scan failed"}
          onRetry={reset}
          onBackToDashboard={handleClose}
        />
      )}
    </div>
  );
};
