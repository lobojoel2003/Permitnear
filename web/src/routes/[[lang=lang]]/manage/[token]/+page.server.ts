import { error, fail } from '@sveltejs/kit';
import { today } from '#lib/format.ts';
import { isLang } from '#lib/i18n.ts';
import { field } from '#lib/server/form.ts';
import { noticesInArea } from '#lib/server/notices.ts';
import {
	deleteData,
	getByToken,
	parseArea,
	removeArea,
	setLocale,
	unsubscribe
} from '#lib/server/subscriptions.ts';
import type { NoticeSummary } from '#lib/types.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, url }) => {
	const subscriber = await getByToken(params.token);
	if (!subscriber) error(404, 'This link is not valid anymore.');
	const day = today();
	const seen = new Map<string, NoticeSummary>();
	for (const area of subscriber.areas.filter((a) => a.confirmed)) {
		const geometry = JSON.parse(area.geojson) as { coordinates: [number, number][][] };
		const parsed = parseArea({ kind: 'polygon', ring: geometry.coordinates[0] });
		if (!parsed) continue;
		for (const notice of await noticesInArea(parsed, day)) seen.set(notice.slug, notice);
	}
	return {
		subscriber,
		notices: [...seen.values()],
		today: day,
		confirmed: url.searchParams.get('confirmed') === '1'
	};
};

export const actions: Actions = {
	locale: async ({ params, request }) => {
		const locale = (await request.formData()).get('locale');
		if (!isLang(locale)) return fail(400);
		await setLocale(params.token, locale);
		return { saved: true };
	},
	removeArea: async ({ params, request }) => {
		const id = field(await request.formData(), 'id');
		if (!/^[0-9a-f-]{36}$/i.test(id)) return fail(400);
		await removeArea(params.token, id);
		return { removed: true };
	},
	unsubscribe: async ({ params }) => {
		await unsubscribe(params.token);
		return { unsubscribed: true };
	},
	delete: async ({ params }) => {
		await deleteData(params.token);
		return { deleted: true };
	}
};
