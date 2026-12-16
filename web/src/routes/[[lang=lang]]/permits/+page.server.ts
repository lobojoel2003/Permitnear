import { today } from '#lib/format.ts';
import { coverage, listNotices } from '#lib/server/notices.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ url }) => {
	const day = today();
	const raw = url.searchParams.get('state')?.toUpperCase() ?? '';
	const state = /^[A-Z]{2}$/.test(raw) ? raw : '';
	const all = url.searchParams.get('show') === 'all';
	const [notices, states] = await Promise.all([
		listNotices({ state: state || undefined, open: !all, today: day, limit: 300 }),
		coverage(day)
	]);
	return { notices, states, state, all, today: day };
};
