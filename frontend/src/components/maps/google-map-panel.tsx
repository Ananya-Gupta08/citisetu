"use client";

import { MarkerClusterer } from "@googlemaps/markerclusterer";
import { useEffect, useRef, useState } from "react";

import { loadGoogleMapsScript } from "@/lib/google-maps";

interface MarkerInput {
  id: string;
  title: string;
  lat: number;
  lng: number;
}

interface HeatPointInput {
  id: string;
  lat: number;
  lng: number;
  weight: number;
}

interface GoogleMapPanelProps {
  center: { lat: number; lng: number };
  markers?: MarkerInput[];
  heatPoints?: HeatPointInput[];
  onMapClick?: (coords: { lat: number; lng: number }) => void;
  className?: string;
}

export function GoogleMapPanel({
  center,
  markers = [],
  heatPoints = [],
  onMapClick,
  className,
}: GoogleMapPanelProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let map: any;
    let clusterer: MarkerClusterer | null = null;
    const circles: any[] = [];
    const markerObjects: any[] = [];

    async function render() {
      try {
        await loadGoogleMapsScript();
        const google = (window as Window & { google?: any }).google;
        if (!google || !containerRef.current) {
          return;
        }
        map = new google.maps.Map(containerRef.current, {
          center,
          zoom: 13,
          disableDefaultUI: true,
          zoomControl: true,
          streetViewControl: false,
          mapTypeControl: false,
          gestureHandling: "greedy",
          styles: [
            { elementType: "geometry", stylers: [{ color: "#f4efe7" }] },
            { elementType: "labels.text.fill", stylers: [{ color: "#425466" }] },
            { featureType: "road", elementType: "geometry", stylers: [{ color: "#ffffff" }] },
            { featureType: "water", elementType: "geometry", stylers: [{ color: "#b8dde6" }] },
          ],
        });

        if (onMapClick) {
          map.addListener("click", (event: any) => {
            onMapClick({
              lat: event.latLng.lat(),
              lng: event.latLng.lng(),
            });
          });
        }

        markerObjects.push(
          ...markers.map(
            (marker) =>
              new google.maps.Marker({
                position: { lat: marker.lat, lng: marker.lng },
                title: marker.title,
              }),
          ),
        );

        if (markerObjects.length) {
          clusterer = new MarkerClusterer({
            map,
            markers: markerObjects,
          });
        }

        for (const point of heatPoints) {
          circles.push(
            new google.maps.Circle({
              map,
              center: { lat: point.lat, lng: point.lng },
              radius: Math.max(35, point.weight * 25),
              strokeOpacity: 0,
              fillColor: "#fb6b4b",
              fillOpacity: Math.min(0.45, 0.08 + point.weight / 60),
            }),
          );
        }
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : "Map failed to load.");
      }
    }

    void render();
    return () => {
      clusterer?.clearMarkers();
      for (const circle of circles) {
        circle.setMap(null);
      }
    };
  }, [center, heatPoints, markers, onMapClick]);

  if (error) {
    return (
      <div className={`rounded-4xl border border-dashed border-civic-slate/20 bg-white/60 p-6 ${className ?? ""}`}>
        <p className="text-sm text-civic-slate">{error}</p>
      </div>
    );
  }

  return <div ref={containerRef} className={`min-h-[340px] rounded-4xl ${className ?? ""}`} />;
}
