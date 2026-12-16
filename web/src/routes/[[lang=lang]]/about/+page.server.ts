import { today } from '#lib/format.ts';
import { coverage } from '#lib/server/notices.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async () => ({ states: await coverage(today()) });
