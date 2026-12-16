// See https://svelte.dev/docs/kit/types#app.d.ts
import type { Lang } from '#lib/i18n.ts';

declare global {
	const __APP_VERSION__: string;

	namespace App {
		interface Locals {
			lang: Lang;
		}
		interface Error {
			message: string;
		}
	}
}

export {};
