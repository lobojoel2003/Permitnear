import { describe, expect, it } from 'vitest';
import { dictionary, keys, switchPath, translator } from './i18n.ts';

describe('i18n', () => {
	it('has every key in Spanish, with the same placeholders', () => {
		for (const key of keys) {
			const en = dictionary.en[key];
			const es = dictionary.es[key];
			expect(es, key).toBeTruthy();
			const vars = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
			expect(vars(es), key).toEqual(vars(en));
		}
	});

	it('fills placeholders', () => {
		expect(translator('es')('notice.days.left', { n: 5 })).toBe('Quedan 5 días');
	});

	it('switches language paths', () => {
		expect(switchPath('/', 'es')).toBe('/es');
		expect(switchPath('/permits/abc', 'es')).toBe('/es/permits/abc');
		expect(switchPath('/es/permits/abc', 'en')).toBe('/permits/abc');
		expect(switchPath('/es', 'en')).toBe('/');
		expect(switchPath('/estados', 'en')).toBe('/estados');
	});
});
