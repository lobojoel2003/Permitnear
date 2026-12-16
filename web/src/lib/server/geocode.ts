import { CENSUS_GEOCODER_URL } from '$app/env/private';
import { db } from './db.ts';

export interface Place {
	lat: number;
	lon: number;
	label: string;
	county_fips: string | null;
}

const CENSUS = () => CENSUS_GEOCODER_URL.replace(/\/$/, '');

interface CensusMatch {
	matchedAddress: string;
	coordinates: { x: number; y: number };
	geographies?: { Counties?: { GEOID: string }[] };
}

/** Geocode a U.S. address with the Census Bureau geocoder, cached in the database. */
export async function geocodeAddress(
	query: string,
	fetcher: typeof fetch = fetch
): Promise<Place | null> {
	const q = query.trim().replace(/\s+/g, ' ').slice(0, 200);
	if (q.length < 5) return null;
	const sql = db();
	const key = q.toLowerCase();
	const [cached] = await sql<{ result: Place | null }[]>`
		SELECT result FROM geocode_cache WHERE provider = 'census-web' AND query = ${key}
	`;
	if (cached) return cached.result;

	const url = new URL(`${CENSUS()}/geographies/onelineaddress`);
	url.search = new URLSearchParams({
		address: q,
		benchmark: 'Public_AR_Current',
		vintage: 'Current_Current',
		layers: 'Counties',
		format: 'json'
	}).toString();
	const response = await fetcher(url, { signal: AbortSignal.timeout(15_000) });
	if (!response.ok) throw new Error(`Census geocoder HTTP ${response.status}`);
	const data = (await response.json()) as { result?: { addressMatches?: CensusMatch[] } };
	const match = data.result?.addressMatches?.[0];
	const place: Place | null = match
		? {
				lat: match.coordinates.y,
				lon: match.coordinates.x,
				label: titleCase(match.matchedAddress),
				county_fips: match.geographies?.Counties?.[0]?.GEOID ?? null
			}
		: null;
	await sql`
		INSERT INTO geocode_cache (provider, query, result) VALUES ('census-web', ${key}, ${sql.json(place)})
		ON CONFLICT (provider, query) DO UPDATE SET result = EXCLUDED.result, created_at = now()
	`;
	return place;
}

function titleCase(address: string): string {
	return address
		.toLowerCase()
		.replace(/\b([a-z])/g, (c) => c.toUpperCase())
		.replace(/\b(Ne|Nw|Se|Sw|N|S|E|W)\b/g, (m) => m.toUpperCase())
		.replace(/, ([a-z]{2}), /i, (_, st: string) => `, ${st.toUpperCase()}, `);
}

/** Counties a watch area touches, approximated by the nearest county centroids. */
export async function countiesNear(lat: number, lon: number): Promise<string[]> {
	const sql = db();
	const rows = await sql<{ fips: string }[]>`
		SELECT fips FROM counties
		ORDER BY centroid <-> ST_SetSRID(ST_MakePoint(${lon}::float8, ${lat}::float8), 4326)::geography
		LIMIT 1
	`;
	return rows.map((r) => r.fips);
}
