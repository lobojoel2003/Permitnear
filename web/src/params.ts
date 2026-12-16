import { defineParams } from '@sveltejs/kit/params';

export const params = defineParams({
	// Spanish pages live under /es; English is the default with no prefix.
	lang: (param) => (param === 'es' ? param : undefined)
});
