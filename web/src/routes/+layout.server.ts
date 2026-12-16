import { PERMITNEAR_BUILD, PUBLIC_REPO_URL } from '$app/env/private';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ locals }) => ({
	lang: locals.lang,
	version: __APP_VERSION__,
	build: PERMITNEAR_BUILD,
	repo: PUBLIC_REPO_URL
});
