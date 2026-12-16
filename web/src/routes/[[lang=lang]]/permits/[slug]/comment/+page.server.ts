import { error } from '@sveltejs/kit';
import { today } from '#lib/format.ts';
import { getNotice } from '#lib/server/notices.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, url }) => {
	const notice = await getNotice(params.slug);
	if (!notice) error(404, 'Notice not found');
	return {
		notice,
		today: today(),
		kind: url.searchParams.get('kind') === 'hearing' ? 'hearing' : 'comment'
	};
};
