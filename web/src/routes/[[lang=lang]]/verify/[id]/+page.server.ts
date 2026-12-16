import { error, fail, redirect } from '@sveltejs/kit';
import { prefix, translator } from '#lib/i18n.ts';
import { field } from '#lib/server/form.ts';
import { allow } from '#lib/server/ratelimit.ts';
import { maskedPhone, verifySmsCode } from '#lib/server/subscriptions.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params }) => {
	const masked = await maskedPhone(params.id);
	if (!masked) error(404, 'This link is not valid anymore.');
	return { id: params.id, masked };
};

export const actions: Actions = {
	default: async ({ params, request, locals, getClientAddress }) => {
		const t = translator(locals.lang);
		if (!(await allow(`verify:${getClientAddress()}`, 20, 3600))) {
			return fail(429, { error: t('sub.error.rate') });
		}
		const code = field(await request.formData(), 'code');
		const token = await verifySmsCode(params.id, code);
		if (!token) return fail(400, { error: t('sub.code.wrong') });
		redirect(303, `${prefix(locals.lang)}/manage/${token}?confirmed=1`);
	}
};
