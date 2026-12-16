import { error, redirect } from '@sveltejs/kit';
import { prefix } from '#lib/i18n.ts';
import { confirmByToken } from '#lib/server/subscriptions.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, locals }) => {
	if (!(await confirmByToken(params.token))) error(404, 'This link is not valid anymore.');
	redirect(303, `${prefix(locals.lang)}/manage/${params.token}?confirmed=1`);
};
