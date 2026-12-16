import { json } from '@sveltejs/kit';
import { today } from '#lib/format.ts';
import { listNotices } from '#lib/server/notices.ts';
import type { RequestHandler } from './$types';

/**
 * Public read-only API: air permit notices as GeoJSON.
 * `?state=LA` filters by state; `?all=1` includes closed and final notices.
 */
export const GET: RequestHandler = async ({ url }) => {
	const state = url.searchParams.get('state')?.toUpperCase();
	const notices = await listNotices({
		state: state && /^[A-Z]{2}$/.test(state) ? state : undefined,
		open: url.searchParams.get('all') !== '1',
		today: today(),
		limit: 1000
	});
	const origin = url.origin;
	return json(
		{
			type: 'FeatureCollection',
			features: notices.map((n) => ({
				type: 'Feature',
				id: n.slug,
				geometry:
					n.lat !== null && n.lon !== null && n.precision !== 'none'
						? { type: 'Point', coordinates: [n.lon, n.lat] }
						: null,
				properties: {
					url: `${origin}/permits/${n.slug}`,
					state: n.state,
					agency: n.agency,
					facility: n.facility_name,
					title: n.title,
					permit_number: n.permit_number,
					stage: n.stage,
					published_on: n.published_on,
					comment_deadline: n.comment_deadline,
					hearing_on: n.hearing_on,
					location_precision: n.precision,
					headline_en: n.plain.en.headline,
					headline_es: n.plain.es.headline
				}
			}))
		},
		{ headers: { 'Cache-Control': 'public, max-age=600', 'Access-Control-Allow-Origin': '*' } }
	);
};
