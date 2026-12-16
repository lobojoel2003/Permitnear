import { today } from '#lib/format.ts';
import { coverage, listNotices } from '#lib/server/notices.ts';
import { subscribeAction } from '#lib/server/subscribe-action.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const day = today();
	const [states, latest] = await Promise.all([
		coverage(day),
		listNotices({ open: true, today: day, limit: 6 })
	]);
	return { states, latest, today: day };
};

export const actions: Actions = { subscribe: subscribeAction };
