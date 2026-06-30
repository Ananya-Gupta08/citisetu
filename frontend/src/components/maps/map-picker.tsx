"use client";

import { useEffect } from "react";

import { hasMaps } from "@/lib/env";
import { GoogleMapPanel } from "@/components/maps/google-map-panel";
import { Panel } from "@/components/ui/panel";

interface MapPickerProps {
  latitude: number;
  longitude: number;
  onChange: (coords: { latitude: number; longitude: number }) => void;
}

export function MapPicker({ latitude, longitude, onChange }: MapPickerProps) {
  useEffect(() => {
    if (!navigator.geolocation) {
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (!latitude && !longitude) {
          onChange({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
          });
        }
      },
      () => undefined,
      { enableHighAccuracy: true, timeout: 5000 },
    );
  }, [latitude, longitude, onChange]);

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="space-y-2 text-sm font-medium text-civic-ink">
          Latitude
          <input
            value={Number.isFinite(latitude) ? latitude : ""}
            onChange={(event) =>
              onChange({
                latitude: Number(event.target.value),
                longitude,
              })
            }
            className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none ring-0"
          />
        </label>
        <label className="space-y-2 text-sm font-medium text-civic-ink">
          Longitude
          <input
            value={Number.isFinite(longitude) ? longitude : ""}
            onChange={(event) =>
              onChange({
                latitude,
                longitude: Number(event.target.value),
              })
            }
            className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none ring-0"
          />
        </label>
      </div>
      {hasMaps ? (
        <GoogleMapPanel
          center={{ lat: latitude || 28.4595, lng: longitude || 77.0266 }}
          markers={[{ id: "selected", title: "Selected location", lat: latitude || 28.4595, lng: longitude || 77.0266 }]}
          onMapClick={(coords) =>
            onChange({
              latitude: coords.lat,
              longitude: coords.lng,
            })
          }
        />
      ) : (
        <Panel className="border-dashed">
          <p className="text-sm text-civic-slate">
            Google Maps API key is not configured. Manual coordinates still work for the backend report flow.
          </p>
        </Panel>
      )}
    </div>
  );
}
