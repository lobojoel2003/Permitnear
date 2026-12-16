<script lang="ts">
	import { PUBLIC_MAP_ATTRIBUTION, PUBLIC_MAP_STYLE_URL, PUBLIC_MAP_TILES } from '$app/env/public';
	import { onMount } from 'svelte';
	import type { GeoJSONSource, Map as MapLibre, Marker } from 'maplibre-gl';
	import 'maplibre-gl/dist/maplibre-gl.css';
	// MapLibre finds its worker at runtime, which bundlers cannot see; hand it the URL.
	import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
	import { bounds, circleRing, polygonFeature } from '#lib/geo.ts';
	import type { Area, NearbySite, NoticeSummary } from '#lib/types.ts';

	interface Props {
		label: string;
		/** [lon, lat] to start at when nothing else sets the view. */
		center?: [number, number];
		zoom?: number;
		facility?: { lon: number; lat: number; name: string } | null;
		/** Radius of the dashed ring around the facility, in meters. */
		ring?: number | null;
		schools?: NearbySite[];
		area?: Area | null;
		notices?: NoticeSummary[];
		noticeHref?: (slug: string) => string;
		drawing?: boolean;
		onDrawn?: (ring: [number, number][]) => void;
		onDrawingChange?: (points: number) => void;
		height?: string;
	}

	let {
		label,
		center = [-90.5, 35.5],
		zoom = 4,
		facility = null,
		ring = null,
		schools = [],
		area = null,
		notices = [],
		noticeHref = (slug) => `/permits/${slug}`,
		drawing = false,
		onDrawn,
		onDrawingChange,
		height = '420px'
	}: Props = $props();

	let container: HTMLDivElement;
	let map: MapLibre | undefined = $state();
	let ready = $state(false);
	let markers: Marker[] = [];
	let draft: [number, number][] = $state([]);
	let maplibre: typeof import('maplibre-gl') | undefined;

	const EMPTY = { type: 'FeatureCollection' as const, features: [] };

	function style() {
		const tiles = PUBLIC_MAP_TILES;
		const attribution = PUBLIC_MAP_ATTRIBUTION;
		return {
			version: 8 as const,
			sources: {
				base: { type: 'raster' as const, tiles: [tiles], tileSize: 256, maxzoom: 19, attribution }
			},
			layers: [{ id: 'base', type: 'raster' as const, source: 'base' }]
		};
	}

	onMount(() => {
		let destroyed = false;
		void (async () => {
			maplibre = await import('maplibre-gl');
			if (destroyed) return;
			maplibre.setWorkerUrl(workerUrl);
			const instance = new maplibre.Map({
				container,
				style: PUBLIC_MAP_STYLE_URL || style(),
				center,
				zoom,
				attributionControl: { compact: true },
				cooperativeGestures: false,
				dragRotate: false,
				pitchWithRotate: false
			});
			instance.addControl(new maplibre.NavigationControl({ showCompass: false }), 'top-right');
			instance.touchZoomRotate.disableRotation();
			instance.on('load', () => {
				for (const id of ['area', 'ring', 'draft', 'schools']) {
					instance.addSource(id, { type: 'geojson', data: EMPTY });
				}
				instance.addLayer({
					id: 'area-fill',
					type: 'fill',
					source: 'area',
					paint: { 'fill-color': '#0f4c45', 'fill-opacity': 0.12 }
				});
				instance.addLayer({
					id: 'area-line',
					type: 'line',
					source: 'area',
					paint: { 'line-color': '#0f4c45', 'line-width': 2.5 }
				});
				instance.addLayer({
					id: 'ring-line',
					type: 'line',
					source: 'ring',
					paint: { 'line-color': '#a3261c', 'line-width': 2.5, 'line-dasharray': [2, 1.5] }
				});
				instance.addLayer({
					id: 'draft-line',
					type: 'line',
					source: 'draft',
					paint: { 'line-color': '#b86e00', 'line-width': 3 }
				});
				instance.addLayer({
					id: 'draft-points',
					type: 'circle',
					source: 'draft',
					filter: ['==', '$type', 'Point'],
					paint: {
						'circle-radius': 6,
						'circle-color': '#fff',
						'circle-stroke-color': '#b86e00',
						'circle-stroke-width': 3
					}
				});
				instance.addLayer({
					id: 'schools',
					type: 'circle',
					source: 'schools',
					paint: {
						'circle-radius': 7,
						'circle-color': '#2856c4',
						'circle-stroke-color': '#fff',
						'circle-stroke-width': 2
					}
				});
				ready = true;
			});
			instance.on('click', (event) => {
				if (!drawing) return;
				const point: [number, number] = [event.lngLat.lng, event.lngLat.lat];
				if (draft.length >= 3) {
					const first = instance.project(draft[0]);
					const here = instance.project(point);
					if (Math.hypot(first.x - here.x, first.y - here.y) < 14) {
						finish();
						return;
					}
				}
				draft = [...draft, point];
				onDrawingChange?.(draft.length);
			});
			map = instance;
		})();
		return () => {
			destroyed = true;
			map?.remove();
		};
	});

	export function finish() {
		if (draft.length < 3) return;
		const closed: [number, number][] = [...draft, draft[0]];
		draft = [];
		onDrawingChange?.(0);
		onDrawn?.(closed);
	}

	export function undo() {
		draft = draft.slice(0, -1);
		onDrawingChange?.(draft.length);
	}

	export function clear() {
		draft = [];
		onDrawingChange?.(0);
	}

	type Data = Parameters<GeoJSONSource['setData']>[0];

	function setData(id: string, data: Data) {
		void map?.getSource<GeoJSONSource>(id)?.setData(data);
	}

	// Watch area (radius circle or drawn polygon)
	$effect(() => {
		if (!ready || !map) return;
		let points: [number, number][] = [];
		if (area?.kind === 'radius' && area.lat !== undefined && area.lon !== undefined) {
			points = circleRing(area.lon, area.lat, area.radius_m ?? 1609);
		} else if (area?.kind === 'polygon' && area.ring) {
			points = area.ring;
		}
		setData('area', points.length ? polygonFeature(points) : EMPTY);
		if (points.length) map.fitBounds(bounds(points), { padding: 40, maxZoom: 15, duration: 600 });
	});

	// Facility marker, 1-mile ring and schools
	$effect(() => {
		if (!ready || !map || !maplibre) return;
		for (const marker of markers) marker.remove();
		markers = [];
		const points: [number, number][] = [];
		if (facility) {
			const el = document.createElement('div');
			el.className = 'pn-facility';
			el.setAttribute('aria-hidden', 'true');
			el.title = facility.name;
			markers.push(
				new maplibre.Marker({ element: el }).setLngLat([facility.lon, facility.lat]).addTo(map)
			);
			points.push([facility.lon, facility.lat]);
			if (ring) {
				const circle = circleRing(facility.lon, facility.lat, ring);
				setData('ring', polygonFeature(circle));
				points.push(...circle);
			}
		} else {
			setData('ring', EMPTY);
		}
		setData('schools', {
			type: 'FeatureCollection',
			features: schools.map((s) => ({
				type: 'Feature',
				properties: { name: s.name },
				geometry: { type: 'Point', coordinates: [s.lon, s.lat] }
			}))
		});
		for (const notice of notices) {
			if (notice.lat === null || notice.lon === null) continue;
			const link = document.createElement('a');
			link.className = `pn-notice pn-${notice.precision}`;
			link.href = noticeHref(notice.slug);
			link.title = notice.facility_name;
			link.setAttribute('aria-label', notice.facility_name);
			markers.push(
				new maplibre.Marker({ element: link }).setLngLat([notice.lon, notice.lat]).addTo(map)
			);
			if (!area) points.push([notice.lon, notice.lat]);
		}
		if (points.length && !area) {
			map.fitBounds(bounds(points), { padding: 48, maxZoom: 14, duration: 0 });
		}
	});

	// Drawing preview
	$effect(() => {
		if (!ready || !map) return;
		map.getCanvas().style.cursor = drawing ? 'crosshair' : '';
		map.doubleClickZoom[drawing ? 'disable' : 'enable']();
		const features: object[] = draft.map((p) => ({
			type: 'Feature',
			properties: {},
			geometry: { type: 'Point', coordinates: p }
		}));
		if (draft.length > 1) {
			features.push({
				type: 'Feature',
				properties: {},
				geometry: { type: 'LineString', coordinates: draft }
			});
		}
		setData('draft', { type: 'FeatureCollection', features });
	});
</script>

<div class="map" style:height bind:this={container} role="region" aria-label={label}></div>

<style>
	.map {
		width: 100%;
		border-radius: var(--radius);
		overflow: hidden;
		border: 1px solid var(--line);
		background: #e8ebe4;
	}

	.map :global(.pn-facility) {
		width: 26px;
		height: 26px;
		border-radius: 50% 50% 50% 0;
		transform: rotate(-45deg);
		background: #a3261c;
		border: 3px solid #fff;
		box-shadow: 0 2px 6px rgb(0 0 0 / 35%);
	}

	.map :global(.pn-notice) {
		display: block;
		width: 20px;
		height: 20px;
		border-radius: 50%;
		background: #a3261c;
		border: 3px solid #fff;
		box-shadow: 0 1px 5px rgb(0 0 0 / 40%);
		cursor: pointer;
	}

	.map :global(.pn-notice.pn-county) {
		background: #b86e00;
		opacity: 0.85;
	}

	.map :global(.pn-notice:focus-visible) {
		outline: 3px solid #f2b33d;
	}
</style>
