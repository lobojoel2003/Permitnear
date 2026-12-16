import { createHmac } from 'node:crypto';
import { describe, expect, it, vi } from 'vitest';

vi.mock('$app/env/private', () => ({ DATABASE_URL: '', DATABASE_POOL_SIZE: 1 }));

const { maskAddress, normalizeEmail, normalizePhone, parseArea, validTwilioSignature } =
	await import('./subscriptions.ts');

describe('contact validation', () => {
	it('normalizes emails', () => {
		expect(normalizeEmail('  Maria@Example.ORG ')).toBe('maria@example.org');
		expect(normalizeEmail('not-an-email')).toBeNull();
		expect(normalizeEmail('a..b@example.org')).toBeNull();
	});

	it('normalizes U.S. phone numbers', () => {
		expect(normalizePhone('(219) 555-0123')).toBe('+12195550123');
		expect(normalizePhone('+1 219 555 0123')).toBe('+12195550123');
		expect(normalizePhone('555-0123')).toBeNull();
		expect(normalizePhone('(119) 555-0123')).toBeNull();
	});

	it('masks contacts', () => {
		expect(maskAddress('sms', '+12195550123')).toBe('(•••) •••-0123');
		expect(maskAddress('email', 'maria@example.org')).toBe('ma•••@example.org');
	});
});

describe('parseArea', () => {
	it('accepts a radius in the U.S.', () => {
		expect(parseArea({ kind: 'radius', lat: 41.65, lon: -87.47, radius_m: 1609 })).toMatchObject({
			kind: 'radius',
			radius_m: 1609
		});
	});

	it('rejects odd radii and places outside the U.S.', () => {
		expect(parseArea({ kind: 'radius', lat: 41.65, lon: -87.47, radius_m: 999999 })).toBeNull();
		expect(parseArea({ kind: 'radius', lat: 51.5, lon: -0.12, radius_m: 1609 })).toBeNull();
		expect(parseArea(null)).toBeNull();
	});

	it('closes polygons and bounds their size', () => {
		const ring = [
			[-87.48, 41.64],
			[-87.46, 41.64],
			[-87.46, 41.66]
		];
		const area = parseArea({ kind: 'polygon', ring: [...ring, [-87.48, 41.66]] });
		expect(area?.ring?.at(-1)).toEqual([-87.48, 41.64]);
		expect(parseArea({ kind: 'polygon', ring: ring.slice(0, 2) })).toBeNull();
	});
});

describe('Twilio signatures', () => {
	it('validates the documented HMAC-SHA1 scheme', () => {
		const url = 'https://permitnear.example/api/sms';
		const params = { From: '+12195550123', Body: 'STOP' };
		const signature = createHmac('sha1', 'secret')
			.update(url + 'Body' + 'STOP' + 'From' + '+12195550123')
			.digest('base64');
		expect(validTwilioSignature('secret', signature, url, params)).toBe(true);
		expect(validTwilioSignature('other', signature, url, params)).toBe(false);
	});
});
