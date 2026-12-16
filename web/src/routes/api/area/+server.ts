import { error, json } from '@sveltejs/kit';
import { today } from '#lib/format.ts';
import { noticesInArea } from '#lib/server/notices.ts';
import { parseArea } from '#lib/server/subscriptions.ts';
import type { RequestHandler } from './$types';

/** Open notices inside an area chosen on the map. */
export const POST: RequestHandler = async ({ request }) => {
	const body = (await request.json().catch(() => null)) as { area?: unknown } | null;
	const area = parseArea(body?.area);
	if (!area) error(400, 'Invalid area');
	return json({ notices: await noticesInArea(area, today()) });
};
