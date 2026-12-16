import { describe, expect, it } from 'vitest';
import { daysBetween, formatDate, miles, roughCount, status, today } from './format.ts';

describe('format', () => {
	it('formats calendar dates without time-zone shifts', () => {
		expect(formatDate('2027-01-14', 'en')).toBe('Thursday, January 14, 2027');
		expect(formatDate('2027-01-14', 'es')).toBe('jueves, 14 de enero de 2027');
	});

	it('counts days', () => {
		expect(daysBetween('2026-12-16', '2027-01-14')).toBe(29);
	});

	it('computes status', () => {
		const n = {
			stage: 'draft' as const,
			comment_deadline: '2027-01-14',
			hearing_on: null,
			decision: null
		};
		expect(status(n, '2026-12-16')).toBe('open');
		expect(status(n, '2027-01-15')).toBe('closed');
		expect(status({ ...n, hearing_on: '2027-01-07' }, '2026-12-16')).toBe('hearing');
		expect(status({ ...n, comment_deadline: null }, '2026-12-16')).toBe('tbd');
		expect(status({ ...n, stage: 'final' }, '2026-12-16')).toBe('final');
	});

	it('formats distances and counts', () => {
		expect(miles(1609.344, 'en')).toBe('1.0');
		expect(miles(10, 'en')).toBe('0.1');
		expect(roughCount(12_345)).toBe(12_300);
		expect(roughCount(87)).toBe(90);
	});

	it('returns today in Central time', () => {
		expect(today(new Date('2027-01-01T03:00:00Z'))).toBe('2026-12-31');
	});
});
