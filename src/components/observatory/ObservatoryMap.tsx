// ============================================================
// نقشهٔ مکانی رصدخانه محلات — Leaflet
// مرزهای واقعی محلات تهران، کرج و خمین + مناطق شهری کرج،
// جست‌وجوی محله، فیلتر شهر، ترسیم مرز و خواندن مشخصات محدوده.
// ============================================================
import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Loader2, MapPin, Pentagon, RotateCcw, Search, X } from 'lucide-react';
import { createBasemapLayer } from '../../lib/offlineBasemap';
import { getAdministrativeBoundaries, getNeighborhoodBoundaries } from '../typology/api';
import type { NeighborhoodBoundaryFeature } from '../typology/types';

export interface SelectedNeighborhood {
  name: string;
  city: string;
  province: string;
  quality: 'authoritative' | 'confirmed_osm' | 'provisional' | 'unknown';
  areaKm2: number | null;
  center: { lat: number; lng: number } | null;
  geometry: Record<string, unknown>;
}

interface Props {
  drawing: boolean;
  points: Array<[number, number]>;
  selectedName: string;
  city: string;
  onCityChange: (city: string) => void;
  onAddPoint: (point: [number, number]) => void;
  onSelectNeighborhood: (value: SelectedNeighborhood) => void;
}

const CITIES = ['همه', 'تهران', 'کرج', 'خمین'] as const;
type CityFilter = (typeof CITIES)[number];

const QUALITY_STYLE = {
  authoritative: { color: '#1d5940', fill: '#3c9c6a', dash: undefined, label: 'مرز رسمی شهرداری' },
  confirmed_osm: { color: '#2c8156', fill: '#7fb069', dash: undefined, label: 'مرز تأییدشده OSM' },
  provisional: { color: '#b08a1e', fill: '#e9c46a', dash: '6 4', label: 'مرز مشتق (پروکسی)' },
  unknown: { color: '#64748b', fill: '#94a3b8', dash: undefined, label: 'مرز نامشخص' },
} as const;

const INITIAL_CENTER: [number, number] = [35.6, 51.2];

function qualityOf(feature: NeighborhoodBoundaryFeature): keyof typeof QUALITY_STYLE {
  const quality = feature.properties.boundary_quality;
  if (quality === 'authoritative' || quality === 'confirmed_osm' || quality === 'provisional') return quality;
  return 'unknown';
}

function centerOf(feature: NeighborhoodBoundaryFeature): { lat: number; lng: number } | null {
  const center = feature.properties.center as { lat?: number; lng?: number } | [number, number] | null | undefined;
  if (!center) return null;
  if (Array.isArray(center)) return { lat: center[1], lng: center[0] };
  if (typeof center.lat === 'number' && typeof center.lng === 'number') return { lat: center.lat, lng: center.lng };
  return null;
}

function numberFa(value: number, digits = 0): string {
  return new Intl.NumberFormat('fa-IR', { maximumFractionDigits: digits }).format(value);
}

export default function ObservatoryMap({ drawing, points, selectedName, city, onCityChange, onAddPoint, onSelectNeighborhood }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const neighborhoodsRef = useRef<L.GeoJSON | null>(null);
  const districtsRef = useRef<L.GeoJSON | null>(null);
  const draftRef = useRef<L.Polyline | null>(null);
  const draftGroupRef = useRef<L.LayerGroup | null>(null);
  const dataRef = useRef<NeighborhoodBoundaryFeature[]>([]);
  const districtsDataRef = useRef<NeighborhoodBoundaryFeature[]>([]);
  const drawingRef = useRef(drawing);
  const onAddRef = useRef(onAddPoint);
  const onSelectRef = useRef(onSelectNeighborhood);
  const filterRef = useRef<CityFilter>('همه');
  const initialFitRef = useRef(false);

  const [filter, setFilter] = useState<CityFilter>('همه');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [listOpen, setListOpen] = useState(false);
  const [showDistricts, setShowDistricts] = useState(true);
  const [selected, setSelected] = useState<SelectedNeighborhood | null>(null);
  const [cursor, setCursor] = useState<{ lat: number; lng: number } | null>(null);

  drawingRef.current = drawing;
  onAddRef.current = onAddPoint;
  onSelectRef.current = onSelectNeighborhood;
  filterRef.current = filter;

  const pickFeature = (feature: NeighborhoodBoundaryFeature) => {
    const value: SelectedNeighborhood = {
      name: feature.properties.canonical_name,
      city: feature.properties.city_or_county,
      province: feature.properties.province,
      quality: qualityOf(feature),
      areaKm2: feature.properties.area_km2 ?? null,
      center: centerOf(feature),
      geometry: feature.geometry,
    };
    setSelected(value);
    onSelectRef.current(value);
  };

  // ─── ساخت نقشه ────────────────────────────────────────────
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: INITIAL_CENTER,
      zoom: 9,
      minZoom: 4,
      maxZoom: 18,
      zoomControl: false,
      attributionControl: true,
    });
    createBasemapLayer('light', { maxZoom: 19 }).addTo(map);
    L.control.zoom({ position: 'bottomleft' }).addTo(map);
    L.control.scale({ position: 'bottomleft', imperial: false }).addTo(map);
    map.on('click', (event: L.LeafletMouseEvent) => {
      if (drawingRef.current) onAddRef.current([event.latlng.lat, event.latlng.lng]);
    });
    map.on('mousemove', (event: L.LeafletMouseEvent) => setCursor({ lat: event.latlng.lat, lng: event.latlng.lng }));
    map.on('mouseout', () => setCursor(null));
    draftGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;
    const timer = window.setTimeout(() => map.invalidateSize(), 220);
    return () => {
      window.clearTimeout(timer);
      map.remove();
      mapRef.current = null;
      neighborhoodsRef.current = null;
      districtsRef.current = null;
      draftRef.current = null;
      draftGroupRef.current = null;
    };
  }, []);

  // ─── بارگذاری دادهٔ مکانی ─────────────────────────────────
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    void Promise.all([
      getNeighborhoodBoundaries(undefined, { signal: controller.signal }),
      getAdministrativeBoundaries('کرج', { signal: controller.signal }),
    ])
      .then(([neighborhoods, districts]) => {
        if (controller.signal.aborted) return;
        dataRef.current = neighborhoods;
        districtsDataRef.current = districts;
        renderLayers();
      })
      .catch(() => {
        if (!controller.signal.aborted) setError('مرزهای مکانی بارگذاری نشد. اتصال سرویس را بررسی کنید.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ─── رسم لایه‌ها بر اساس فیلتر ───────────────────────────
  const renderLayers = () => {
    const map = mapRef.current;
    if (!map) return;
    neighborhoodsRef.current?.remove();
    districtsRef.current?.remove();

    const rows = dataRef.current.filter((feature) => filterRef.current === 'همه' || feature.properties.city_or_county === filterRef.current);

    if (rows.length > 0) {
      neighborhoodsRef.current = L.geoJSON(rows as unknown as GeoJSON.GeoJsonObject[], {
        style: (feature) => {
          const row = feature as unknown as NeighborhoodBoundaryFeature;
          const quality = qualityOf(row);
          const tone = QUALITY_STYLE[quality];
          const active = selectedName && row.properties.canonical_name === selectedName;
          return {
            color: active ? '#12402d' : tone.color,
            weight: active ? 3.2 : 1.2,
            dashArray: active ? undefined : tone.dash,
            fillColor: tone.fill,
            fillOpacity: active ? 0.45 : 0.2,
          };
        },
        onEachFeature: (feature, layer) => {
          const row = feature as unknown as NeighborhoodBoundaryFeature;
          const props = row.properties;
          const quality = qualityOf(row);
          layer.bindTooltip(
            `<div class="obs-map-tip"><strong>${props.canonical_name}</strong>` +
              `<span>${props.city_or_county || '—'} · ${QUALITY_STYLE[quality].label}</span>` +
              `<span>${props.area_km2 != null ? `${numberFa(props.area_km2, 2)} کیلومتر مربع` : 'مساحت ثبت نشده'}</span></div>`,
            { sticky: true, direction: 'top', className: 'obs-map-tooltip' },
          );
          layer.on('click', (event) => {
            if (drawingRef.current) return;
            L.DomEvent.stopPropagation(event as unknown as Event);
            const center = centerOf(row);
            pickFeature(row);
            if (center) map.flyTo([center.lat, center.lng], Math.max(map.getZoom(), 13), { duration: 0.6 });
          });
        },
      }).addTo(map);

      const selected = rows.find((row) => row.properties.canonical_name === selectedName);
      const selectedCenter = selected ? centerOf(selected) : null;
      const bounds = neighborhoodsRef.current.getBounds();
      if (selectedCenter) map.flyTo([selectedCenter.lat, selectedCenter.lng], Math.max(map.getZoom(), 13), { duration: 0.6 });
      else if (filterRef.current !== 'همه' || !initialFitRef.current) {
        map.flyToBounds(bounds, { padding: [24, 24], duration: 0.6 });
        initialFitRef.current = true;
      }
    }

    const districtsAllowed = filterRef.current === 'همه' || filterRef.current === 'کرج';
    if (showDistricts && districtsAllowed && districtsDataRef.current.length > 0) {
      districtsRef.current = L.geoJSON(districtsDataRef.current as unknown as GeoJSON.GeoJsonObject[], {
        style: { color: '#64748b', weight: 1.4, dashArray: '6 4', fillColor: '#94a3b8', fillOpacity: 0.04 },
        onEachFeature: (feature, layer) => {
          const props = (feature as unknown as NeighborhoodBoundaryFeature).properties;
          layer.bindTooltip(`<div class="obs-map-tip"><strong>${props.canonical_name}</strong><span>منطقهٔ شهری · ${props.city_or_county}</span></div>`, {
            sticky: true,
            direction: 'top',
            className: 'obs-map-tooltip',
          });
        },
      }).addTo(map);
    }
  };

  // ─── پاسخ به تغییر فیلتر، انتخاب و لایهٔ مناطق ───────────
  useEffect(() => {
    renderLayers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter, selectedName, showDistricts, loading]);

  // ─── لایهٔ ترسیم دستی ────────────────────────────────────
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    draftRef.current?.remove();
    draftRef.current = null;
    draftGroupRef.current?.clearLayers();
    if (points.length === 0) return;
    draftRef.current = L.polyline(points, { color: '#1d5940', weight: 3, dashArray: '7 5' }).addTo(map);
    if (points.length >= 3) {
      draftRef.current.setLatLngs([...points, points[0]]);
    }
    points.forEach((point) => {
      L.circleMarker(point, { radius: 4, color: '#12402d', fillColor: '#c9a227', fillOpacity: 1, weight: 1.5 }).addTo(draftGroupRef.current ?? map);
    });
  }, [points]);

  // ─── جست‌وجوی محله ────────────────────────────────────────
  const results = listOpen && query.trim().length >= 2
    ? dataRef.current
        .filter((row) => row.properties.canonical_name.includes(query.trim()) || row.properties.city_or_county.includes(query.trim()))
        .slice(0, 8)
    : [];

  const chooseFeature = (feature: NeighborhoodBoundaryFeature) => {
    const map = mapRef.current;
    const center = centerOf(feature);
    initialFitRef.current = true;
    setQuery(feature.properties.canonical_name);
    setListOpen(false);
    if (filter !== 'همه' && feature.properties.city_or_county !== filter) {
      setFilter('همه');
      filterRef.current = 'همه';
    }
    if (map && center) map.flyTo([center.lat, center.lng], 14, { duration: 0.7 });
    pickFeature(feature);
    window.setTimeout(renderLayers, 60);
  };

  const changeFilter = (next: CityFilter) => {
    setFilter(next);
    filterRef.current = next;
    initialFitRef.current = false;
    if (next !== 'همه') onCityChange(next);
  };

  const legend = (Object.keys(QUALITY_STYLE) as Array<keyof typeof QUALITY_STYLE>).filter((key) => key !== 'unknown');

  return (
    <div className="obs-map" dir="rtl">
      <div ref={containerRef} className="obs-map-canvas" />

      <div className="obs-map-search">
        <div className="search-row">
          <Search size={14} />
          <input
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setListOpen(true);
            }}
            onFocus={() => setListOpen(true)}
            onBlur={() => window.setTimeout(() => setListOpen(false), 180)}
            placeholder="جست‌وجوی محله در تهران، کرج و خمین…"
            autoComplete="off"
            aria-label="جست‌وجوی محله"
          />
        </div>
        {results.length > 0 && (
          <ul className="search-list">
            {results.map((row) => (
              <li key={row.properties.candidate_id || row.properties.canonical_name}>
                <button type="button" onClick={() => chooseFeature(row)}>
                  <span className="nm">{row.properties.canonical_name}</span>
                  <span className="ct">{row.properties.city_or_county}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="city-chips">
          {CITIES.map((item) => (
            <button key={item} type="button" className={filter === item ? 'on' : ''} onClick={() => changeFilter(item)}>
              {item}
            </button>
          ))}
        </div>
      </div>

      <div className="obs-map-tools">
        <span className="tools-title"><MapPin size={13} /> لایه‌های مکانی</span>
        <label className="layer-row">
          <input type="checkbox" checked readOnly />
          <span>مرز محلات ({numberFa(dataRef.current.filter((row) => filter === 'همه' || row.properties.city_or_county === filter).length)})</span>
        </label>
        <label className="layer-row">
          <input type="checkbox" checked={showDistricts} onChange={(event) => setShowDistricts(event.target.checked)} />
          <span>مناطق شهری کرج</span>
        </label>
        <div className="quality-legend">
          {legend.map((key) => (
            <span key={key}>
              <i style={{ background: QUALITY_STYLE[key].fill, borderColor: QUALITY_STYLE[key].color }} />
              {QUALITY_STYLE[key].label}
            </span>
          ))}
        </div>
        <button type="button" className="reset-view" onClick={() => mapRef.current?.flyTo(INITIAL_CENTER, 9, { duration: 0.6 })}>
          <RotateCcw size={12} /> نمای کامل
        </button>
      </div>

      {drawing && (
        <div className="obs-map-draw">
          <Pentagon size={13} /> حالت ترسیم فعال است — روی نقشه کلیک کنید
        </div>
      )}

      {selected && (
        <div className="obs-map-selected">
          <button type="button" className="close" onClick={() => setSelected(null)} aria-label="بستن"><X size={12} /></button>
          <strong>{selected.name}</strong>
          <span>{selected.city} · {QUALITY_STYLE[selected.quality].label}</span>
          <span>
            {selected.areaKm2 != null ? `${numberFa(selected.areaKm2, 2)} کیلومتر مربع` : 'مساحت ثبت نشده'}
            {selected.center ? ` · ${selected.center.lat.toFixed(4)}، ${selected.center.lng.toFixed(4)}` : ''}
          </span>
        </div>
      )}

      <div className="obs-map-coords" dir="ltr">
        {cursor ? `${cursor.lat.toFixed(4)} , ${cursor.lng.toFixed(4)}` : '—'}
      </div>

      {loading && (
        <div className="obs-map-status"><Loader2 size={14} className="spin" /> بارگذاری مرزهای تهران، کرج و خمین…</div>
      )}
      {!loading && error && <div className="obs-map-status err">{error}</div>}
      {!loading && !error && dataRef.current.length === 0 && <div className="obs-map-status err">مرزی برای نمایش وجود ندارد.</div>}
      <span className="obs-map-city-hint">شهر فعال: {city || '—'}</span>
    </div>
  );
}
