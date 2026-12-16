import { PUBLIC_SITE_URL } from '$app/env/private';
import { fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { prefix, translator, type Lang } from '#lib/i18n.ts';
import { field } from './form.ts';
import { countiesNear } from './geocode.ts';
import { allow } from './ratelimit.ts';
import {
	AreaError,
	createSubscription,
	maskAddress,
	normalizeEmail,
	normalizePhone,
	parseArea
} from './subscriptions.ts';

/** Shared form action used by the home page and notice pages. */
export async function subscribeAction(event: RequestEvent) {
	const lang: Lang = event.locals.lang;
	const t = translator(lang);
	const form = await event.request.formData();
	const channel = form.get('channel') === 'sms' ? 'sms' : 'email';
	const locale: Lang = form.get('locale') === 'es' ? 'es' : 'en';
	const label = field(form, 'label').trim().slice(0, 60) || null;

	let area;
	try {
		area = parseArea(JSON.parse(field(form, 'area') || 'null'));
	} catch {
		area = null;
	}
	if (!area) return fail(400, { error: t('sub.need.area') });

	const address =
		channel === 'email'
			? normalizeEmail(field(form, 'email'))
			: normalizePhone(field(form, 'phone'));
	if (!address)
		return fail(400, { error: t(channel === 'email' ? 'sub.error.email' : 'sub.error.phone') });
	if (channel === 'sms' && form.get('consent') !== 'yes') {
		return fail(400, { error: t('sub.error.consent') });
	}

	const ip = event.getClientAddress();
	if (
		!(await allow(`subscribe:ip:${ip}`, 10, 3600)) ||
		!(await allow(`subscribe:to:${address}`, 3, 3600))
	) {
		return fail(429, { error: t('sub.error.rate') });
	}

	const county = field(form, 'county');
	let counties = /^\d{5}$/.test(county) ? [county] : [];
	if (!counties.length) {
		const [lon, lat] = area.kind === 'radius' ? [area.lon!, area.lat!] : area.ring![0];
		counties = await countiesNear(lat, lon);
	}

	let created;
	try {
		created = await createSubscription({
			channel,
			address,
			locale,
			label,
			area,
			countyFips: counties,
			siteUrl: PUBLIC_SITE_URL || event.url.origin
		});
	} catch (err) {
		if (err instanceof AreaError) return fail(400, { error: t('sub.error.area') });
		throw err;
	}

	if (channel === 'sms') redirect(303, `${prefix(lang)}/verify/${created.id}`);
	return { ok: true, channel, masked: maskAddress(channel, address) };
}
