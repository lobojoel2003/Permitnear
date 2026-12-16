import { error } from '@sveltejs/kit';
import { today } from '#lib/format.ts';
import { getNotice } from '#lib/server/notices.ts';
import { subscribeAction } from '#lib/server/subscribe-action.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params }) => {
	const notice = await getNotice(params.slug);
	if (!notice) error(404, 'Notice not found');
	return { notice, today: today() };
};

export const actions: Actions = { subscribe: subscribeAction };
