import { describe, expect, it } from 'vitest';
import { addressLines, buildLetter, mailto, type LetterInput } from './letter.ts';

const base: LetterInput = {
	kind: 'comment',
	lang: 'en',
	date: '2026-12-16',
	notice: {
		agency: 'Indiana Department of Environmental Management',
		facility_name: 'United States Gypsum Company',
		title: 'Significant Modification to a Part 70 Operating Permit',
		permit_number: '089-50680-00333',
		comment_address:
			'IDEM, Office of Air Quality, 100 North Senate Avenue, Room 13W, Indianapolis, Indiana 46204-2251',
		schools_within_mile: 3,
		pollutant_names: { NOX: 'Nitrogen oxides' }
	},
	name: 'Maria Lopez',
	address: '123 Main St, East Chicago, IN 46312',
	email: 'maria@example.org',
	phone: '',
	org: '',
	connections: ['live', 'school'],
	concerns: ['health', 'children', 'amounts'],
	pollutants: ['NOX'],
	story: 'We smell it at night.'
};

describe('buildLetter', () => {
	it('writes an English comment letter', () => {
		const { subject, body } = buildLetter(base);
		expect(subject).toBe(
			'Public comment: United States Gypsum Company, permit number 089-50680-00333'
		);
		expect(body).toContain('Wednesday, December 16, 2026');
		expect(body).toContain('My name is Maria Lopez.');
		expect(body).toContain('I live near the facility. My children go to school near the facility.');
		expect(body).toContain('There are 3 schools within one mile of the facility.');
		expect(body).toContain('I am especially concerned about Nitrogen oxides.');
		expect(body).toContain('We smell it at night.');
		expect(body).toContain('Room 13W');
		expect(body).toContain('\nIndianapolis, Indiana 46204-2251\n');
		expect(body.trimEnd().endsWith('maria@example.org')).toBe(true);
	});

	it('writes a Spanish hearing request', () => {
		const { subject, body } = buildLetter({
			...base,
			kind: 'hearing',
			lang: 'es',
			notice: { ...base.notice, pollutant_names: { NOX: 'Óxidos de nitrógeno' } }
		});
		expect(subject).toBe(
			'Solicitud de audiencia pública: United States Gypsum Company, número de permiso 089-50680-00333'
		);
		expect(body).toContain('Miércoles, 16 de diciembre de 2026');
		expect(body).toContain('Pido que realicen una audiencia pública');
		expect(body).toContain('no representan adecuadamente mis intereses');
		expect(body).toContain('Atentamente,');
	});

	it('uses placeholders when the name is empty and skips empty sections', () => {
		const { body } = buildLetter({ ...base, name: '', concerns: [], pollutants: [], story: '' });
		expect(body).toContain('[Your name]');
		expect(body).not.toContain('Please consider these concerns');
		expect(body).not.toMatch(/\n{3,}/);
	});
});

describe('addressLines', () => {
	it('keeps city, state and ZIP together', () => {
		expect(addressLines('IDEM, 100 N Senate Ave, Indianapolis, Indiana 46204')).toEqual([
			'IDEM',
			'100 N Senate Ave',
			'Indianapolis, Indiana 46204'
		]);
	});
});

describe('mailto', () => {
	it('encodes subject and body', () => {
		const link = mailto('permits@agency.gov', { subject: 'Hi there', body: 'Line 1\nLine 2' });
		expect(link).toBe('mailto:permits%40agency.gov?subject=Hi%20there&body=Line%201%0ALine%202');
	});
});
