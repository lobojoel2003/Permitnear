import type { Area, NoticeDetail, NoticeSummary } from '#lib/types.ts';
import { METERS_PER_MILE } from '#lib/format.ts';
import { db } from './db.ts';

const SUMMARY = (sql: ReturnType<typeof db>) => sql`
	n.slug, n.state, n.agency, n.facility_name, n.title, n.permit_number, n.stage,
	n.published_on::text, n.comment_deadline::text, n.hearing_on::text, n.issued_on::text,
	n.decision, n.plain,
	f.city, COALESCE(c.name, f.county) AS county,
	ST_Y(f.location::geometry) AS lat, ST_X(f.location::geometry) AS lon,
	f.location_precision AS precision
`;

/** A geography for an area chosen on the map. */
export function areaSql(sql: ReturnType<typeof db>, area: Area) {
	if (area.kind === 'polygon' && area.ring) {
		const geojson = JSON.stringify({ type: 'Polygon', coordinates: [area.ring] });
		return sql`ST_SetSRID(ST_GeomFromGeoJSON(${geojson}::text), 4326)::geography`;
	}
	return sql`ST_Buffer(ST_SetSRID(ST_MakePoint(${area.lon!}::float8, ${area.lat!}::float8), 4326)::geography, ${area.radius_m!}::float8)`;
}

function centerSql(sql: ReturnType<typeof db>, area: Area) {
	if (area.kind === 'polygon') return sql`ST_Centroid(${areaSql(sql, area)}::geometry)::geography`;
	return sql`ST_SetSRID(ST_MakePoint(${area.lon!}::float8, ${area.lat!}::float8), 4326)::geography`;
}

export interface ListOptions {
	state?: string;
	open?: boolean;
	today: string;
	limit?: number;
}

export async function listNotices(options: ListOptions): Promise<NoticeSummary[]> {
	const sql = db();
	const rows = await sql<NoticeSummary[]>`
		SELECT ${SUMMARY(sql)}, NULL::float8 AS distance_m
		FROM notices n
		JOIN facilities f ON f.id = n.facility_id
		LEFT JOIN counties c ON c.fips = f.county_fips
		WHERE true
		${options.state ? sql`AND n.state = ${options.state}` : sql``}
		${
			options.open
				? sql`AND n.stage <> 'final' AND (n.comment_deadline IS NULL OR n.comment_deadline >= ${options.today}::date)`
				: sql``
		}
		ORDER BY n.published_on DESC NULLS LAST, n.id DESC
		LIMIT ${options.limit ?? 200}
	`;
	return rows;
}

/** Open notices whose facility is inside the area (or, for county-only locations, in its county). */
export async function noticesInArea(area: Area, todayIso: string): Promise<NoticeSummary[]> {
	const sql = db();
	const geog = areaSql(sql, area);
	const center = centerSql(sql, area);
	return sql<NoticeSummary[]>`
		WITH a AS (SELECT ${geog} AS area, ${center} AS center)
		SELECT ${SUMMARY(sql)},
			CASE WHEN f.location_precision IN ('exact', 'address')
				THEN ST_Distance(a.center, f.location) END AS distance_m
		FROM notices n
		JOIN facilities f ON f.id = n.facility_id
		LEFT JOIN counties c ON c.fips = f.county_fips
		CROSS JOIN a
		WHERE n.stage <> 'final'
		  AND (n.comment_deadline IS NULL OR n.comment_deadline >= ${todayIso}::date)
		  AND (
			(f.location_precision IN ('exact', 'address') AND ST_Intersects(a.area, f.location))
			OR (f.location_precision = 'county' AND ST_DWithin(a.center, f.location, 25 * ${METERS_PER_MILE}::float8))
		  )
		ORDER BY distance_m NULLS LAST, n.comment_deadline NULLS LAST
		LIMIT 100
	`;
}

export async function getNotice(slug: string): Promise<NoticeDetail | null> {
	const sql = db();
	const [notice] = await sql<(NoticeDetail & { facility_id: number })[]>`
		SELECT ${SUMMARY(sql)}, NULL::float8 AS distance_m,
			n.description, n.pollutants, n.documents, n.hearing_details, n.comment_url,
			n.comment_email, n.comment_address, n.contact_name, n.contact_phone, n.contact_email,
			n.files_location, n.ej_community, n.source_url, n.decision_url,
			n.response_to_comments_url, n.last_seen_at::text,
			f.id AS facility_id, f.address, f.zip_code, f.location_source, f.location_note,
			c.name AS county_name
		FROM notices n
		JOIN facilities f ON f.id = n.facility_id
		LEFT JOIN counties c ON c.fips = f.county_fips
		WHERE n.slug = ${slug}
	`;
	if (!notice) return null;

	const events = await sql<NoticeDetail['events']>`
		SELECT kind, happened_on::text, detail FROM notice_events
		WHERE notice_id = (SELECT id FROM notices WHERE slug = ${slug})
		ORDER BY happened_on NULLS LAST, id
	`;
	notice.events = events;
	notice.schools = [];
	notice.population = null;
	notice.schools_loaded = false;
	notice.population_loaded = false;

	if (notice.lat !== null && (notice.precision === 'exact' || notice.precision === 'address')) {
		const point = sql`ST_SetSRID(ST_MakePoint(${notice.lon}::float8, ${notice.lat}::float8), 4326)::geography`;
		const [schools, [loaded], [people]] = await Promise.all([
			sql<NoticeDetail['schools']>`
				SELECT name, kind, address, city, ST_Distance(location, ${point}) AS distance_m,
					ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lon
				FROM sites WHERE ST_DWithin(location, ${point}, ${METERS_PER_MILE}::float8)
				ORDER BY distance_m LIMIT 50
			`,
			sql<{ schools: boolean; population: boolean }[]>`
				SELECT EXISTS (SELECT 1 FROM sites WHERE state = ${notice.state}) AS schools,
				       EXISTS (SELECT 1 FROM population_points
				               WHERE ST_DWithin(location, ${point}, 50000)) AS population
			`,
			sql<{ total: number | null }[]>`
				SELECT sum(population)::int AS total FROM population_points
				WHERE ST_DWithin(location, ${point}, ${METERS_PER_MILE}::float8)
			`
		]);
		notice.schools = schools;
		notice.schools_loaded = loaded.schools;
		notice.population_loaded = loaded.population;
		notice.population = loaded.population ? (people.total ?? 0) : null;
	}
	return notice;
}

export interface Coverage {
	state: string;
	agency: string;
	open: number;
	last_ok: string | null;
}

export async function coverage(todayIso: string): Promise<Coverage[]> {
	const sql = db();
	return sql<Coverage[]>`
		SELECT n.state, min(n.agency) AS agency,
			count(*) FILTER (WHERE n.stage <> 'final' AND (n.comment_deadline IS NULL OR n.comment_deadline >= ${todayIso}::date))::int AS open,
			(SELECT max(finished_at)::text FROM scraper_runs r WHERE r.source = min(n.source) AND r.ok) AS last_ok
		FROM notices n GROUP BY n.state ORDER BY n.state
	`;
}
