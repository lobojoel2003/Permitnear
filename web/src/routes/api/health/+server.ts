import { PERMITNEAR_BUILD } from '$app/env/private';
import { json } from '@sveltejs/kit';
import { db } from '#lib/server/db.ts';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async () => {
	const version = __APP_VERSION__;
	const build = PERMITNEAR_BUILD;
	try {
		const sources = await db()<{ source: string; last_ok: string | null; last_run: string }[]>`
			SELECT source, max(finished_at) FILTER (WHERE ok)::text AS last_ok, max(started_at)::text AS last_run
			FROM scraper_runs GROUP BY source ORDER BY source
		`;
		return json({ status: 'ok', version, build, database: 'ok', sources });
	} catch {
		return json({ status: 'degraded', version, build, database: 'unreachable' }, { status: 503 });
	}
};
