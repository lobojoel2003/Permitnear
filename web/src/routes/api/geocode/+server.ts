import { error, json } from '@sveltejs/kit';
import { geocodeAddress } from '#lib/server/geocode.ts';
import { allow } from '#lib/server/ratelimit.ts';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async ({ url, getClientAddress, fetch }) => {
	const q = url.searchParams.get('q')?.trim() ?? '';
	if (q.length < 5 || q.length > 200) error(400, 'Address is too short or too long');
	if (!(await allow(`geocode:${getClientAddress()}`, 60, 3600))) error(429, 'Too many requests');
	let place;
	try {
		place = await geocodeAddress(q, fetch);
	} catch {
		error(502, 'The address service is not responding. Please try again.');
	}
	if (!place) error(404, 'Address not found');
	return json(place, { headers: { 'Cache-Control': 'private, max-age=3600' } });
};
