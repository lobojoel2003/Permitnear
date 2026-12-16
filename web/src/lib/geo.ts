/** Small geometry helpers that run in the browser. */

const EARTH_RADIUS_M = 6_371_008.8;

/** A circle on the sphere as a closed ring of [lon, lat] points. */
export function circleRing(
	lon: number,
	lat: number,
	radiusM: number,
	steps = 72
): [number, number][] {
	const ring: [number, number][] = [];
	const d = radiusM / EARTH_RADIUS_M;
	const lat1 = (lat * Math.PI) / 180;
	const lon1 = (lon * Math.PI) / 180;
	for (let i = 0; i <= steps; i++) {
		const bearing = (2 * Math.PI * i) / steps;
		const lat2 = Math.asin(
			Math.sin(lat1) * Math.cos(d) + Math.cos(lat1) * Math.sin(d) * Math.cos(bearing)
		);
		const lon2 =
			lon1 +
			Math.atan2(
				Math.sin(bearing) * Math.sin(d) * Math.cos(lat1),
				Math.cos(d) - Math.sin(lat1) * Math.sin(lat2)
			);
		ring.push([(lon2 * 180) / Math.PI, (lat2 * 180) / Math.PI]);
	}
	return ring;
}

export function bounds(points: [number, number][]): [[number, number], [number, number]] {
	let [minX, minY, maxX, maxY] = [Infinity, Infinity, -Infinity, -Infinity];
	for (const [x, y] of points) {
		minX = Math.min(minX, x);
		minY = Math.min(minY, y);
		maxX = Math.max(maxX, x);
		maxY = Math.max(maxY, y);
	}
	return [
		[minX, minY],
		[maxX, maxY]
	];
}

export function polygonFeature(ring: [number, number][]) {
	return {
		type: 'Feature' as const,
		properties: {},
		geometry: { type: 'Polygon' as const, coordinates: [ring] }
	};
}
