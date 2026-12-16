/**
 * Drafts a public comment letter or a public-hearing request.
 *
 * Runs in the browser: nothing the person types is sent to Permitnear.
 */

import type { Lang } from './i18n.ts';
import { formatDate } from './format.ts';

export type LetterKind = 'comment' | 'hearing';
export type Connection = 'live' | 'school' | 'work' | 'group';
export type Concern =
	'health' | 'children' | 'cumulative' | 'amounts' | 'monitoring' | 'translation' | 'extension';

export interface LetterNotice {
	agency: string;
	facility_name: string;
	title: string;
	permit_number: string | null;
	comment_address: string | null;
	schools_within_mile: number | null;
	/** Pollutant names already in the letter's language. */
	pollutant_names: Record<string, string>;
}

export interface LetterInput {
	kind: LetterKind;
	lang: Lang;
	date: string; // YYYY-MM-DD
	notice: LetterNotice;
	name: string;
	address: string;
	email: string;
	phone: string;
	org: string;
	connections: Connection[];
	concerns: Concern[];
	pollutants: string[]; // codes
	story: string;
}

export interface Letter {
	subject: string;
	body: string;
}

function list(items: string[], lang: Lang): string {
	if (items.length <= 1) return items.join('');
	const and = lang === 'es' ? 'y' : 'and';
	return `${items.slice(0, -1).join(', ')} ${and} ${items.at(-1)}`;
}

const CONNECTIONS: Record<Lang, Record<Connection, string>> = {
	en: {
		live: 'I live near the facility.',
		school: 'My children go to school near the facility.',
		work: 'I work near the facility.',
		group: 'I am writing for a community group whose members live near the facility.'
	},
	es: {
		live: 'Vivo cerca de la instalación.',
		school: 'Mis hijos van a una escuela cerca de la instalación.',
		work: 'Trabajo cerca de la instalación.',
		group:
			'Escribo en nombre de un grupo de la comunidad cuyos miembros viven cerca de la instalación.'
	}
};

function concernText(concern: Concern, input: LetterInput): string {
	const n = input.notice.schools_within_mile;
	const en = input.lang === 'en';
	switch (concern) {
		case 'health':
			return en
				? 'Health. Air pollution from this facility could harm people who live nearby, especially people with asthma, heart disease or lung disease. Please explain how this permit protects their health.'
				: 'Salud. La contaminación del aire de esta instalación podría dañar a la gente que vive cerca, sobre todo a las personas con asma o con enfermedades del corazón o de los pulmones. Por favor expliquen cómo este permiso protege su salud.';
		case 'children': {
			const count =
				n && n > 0
					? en
						? ` There ${n === 1 ? 'is 1 school' : `are ${n} schools`} within one mile of the facility.`
						: ` Hay ${n === 1 ? '1 escuela' : `${n} escuelas`} a menos de una milla de la instalación.`
					: '';
			return en
				? `Children.${count} Children breathe more air for their size than adults and are more sensitive to pollution. Please consider the children who learn and play nearby.`
				: `Niños.${count} Los niños respiran más aire que los adultos para su tamaño y son más sensibles a la contaminación. Por favor tomen en cuenta a los niños que estudian y juegan cerca.`;
		}
		case 'cumulative':
			return en
				? 'Cumulative pollution. This community already lives with pollution from many sources. Please consider the combined effect of this facility and the other sources nearby, not this permit alone.'
				: 'Contaminación acumulada. Esta comunidad ya vive con contaminación de muchas fuentes. Por favor consideren el efecto combinado de esta instalación y de las otras fuentes cercanas, no solo de este permiso.';
		case 'amounts':
			return en
				? 'Missing information. The public notice does not say how much of each pollutant the facility may release. Please publish the allowed emissions of each pollutant in tons per year, and how they compare with the current permit.'
				: 'Información que falta. El aviso público no dice cuánto de cada contaminante puede echar la instalación. Por favor publiquen las emisiones permitidas de cada contaminante en toneladas por año y cómo se comparan con el permiso actual.';
		case 'monitoring':
			return en
				? 'Monitoring. Please require air monitoring at the fence line, with results posted online, so neighbors can see what is in the air.'
				: 'Monitoreo. Por favor exijan monitoreo del aire en el límite de la propiedad, con resultados publicados en internet, para que los vecinos sepan qué hay en el aire.';
		case 'translation':
			return en
				? 'Language access. Many people in this community speak Spanish. Please provide the notice and a summary of the draft permit in Spanish, and Spanish interpretation at any meeting or hearing.'
				: 'Acceso en otros idiomas. Mucha gente en esta comunidad habla español. Por favor publiquen el aviso y un resumen del borrador del permiso en español, y ofrezcan interpretación al español en cualquier reunión o audiencia.';
		case 'extension':
			return en
				? 'More time. Please extend the comment period by at least 30 days so community members have time to review the documents.'
				: 'Más tiempo. Por favor extiendan el periodo de comentarios por lo menos 30 días para que la comunidad tenga tiempo de revisar los documentos.';
	}
}

/** "A, B, Indianapolis, Indiana 46204" -> ["A", "B", "Indianapolis, Indiana 46204"] */
export function addressLines(address: string): string[] {
	const parts = address.split(/,\s*/).filter(Boolean);
	if (parts.length >= 2 && /^[A-Za-z .]+\s+\d{5}(-\d{4})?$/.test(parts.at(-1)!)) {
		const last = parts.pop()!;
		parts.push(`${parts.pop()!}, ${last}`);
	}
	return parts;
}

function permitRef(input: LetterInput): string {
	const { notice, lang } = input;
	const number = notice.permit_number
		? lang === 'en'
			? `, permit number ${notice.permit_number}`
			: `, número de permiso ${notice.permit_number}`
		: '';
	return `${notice.facility_name}${number}`;
}

function signature(input: LetterInput): string[] {
	return [input.name, input.org, input.address, input.email, input.phone]
		.map((line) => line.trim())
		.filter(Boolean);
}

export function buildLetter(input: LetterInput): Letter {
	const { lang, notice } = input;
	const en = lang === 'en';
	const name = input.name.trim() || (en ? '[Your name]' : '[Su nombre]');
	const lines: string[] = [];

	lines.push(
		formatDate(input.date, lang, 'long').replace(/^\w/, (c) => c.toUpperCase()),
		''
	);
	lines.push(notice.agency);
	if (notice.comment_address) lines.push(...addressLines(notice.comment_address));
	lines.push('');

	const subject =
		input.kind === 'hearing'
			? en
				? `Request for a public hearing: ${permitRef(input)}`
				: `Solicitud de audiencia pública: ${permitRef(input)}`
			: en
				? `Public comment: ${permitRef(input)}`
				: `Comentario público: ${permitRef(input)}`;
	lines.push(`${en ? 'Re' : 'Asunto'}: ${subject}`, '');
	lines.push(en ? 'To the permit reviewer:' : 'Estimado/a encargado/a del permiso:', '');

	const intro: string[] = [];
	const org = input.org.trim();
	if (en) {
		intro.push(`My name is ${name}${org ? `, and I am writing on behalf of ${org}` : ''}.`);
		intro.push(
			input.kind === 'hearing'
				? `I request that you hold a public hearing on the ${notice.title.toLowerCase()} for ${notice.facility_name}.`
				: `I am writing about the ${notice.title.toLowerCase()} for ${notice.facility_name}.`
		);
	} else {
		intro.push(`Me llamo ${name}${org ? ` y escribo en nombre de ${org}` : ''}.`);
		intro.push(
			input.kind === 'hearing'
				? `Pido que realicen una audiencia pública sobre el permiso de aire de ${notice.facility_name} (${notice.title}).`
				: `Escribo sobre el permiso de aire de ${notice.facility_name} (${notice.title}).`
		);
	}
	intro.push(...input.connections.map((c) => CONNECTIONS[lang][c]));
	lines.push(intro.join(' '), '');

	const points = input.concerns.map((c) => concernText(c, input));
	const named = input.pollutants
		.map((code) => notice.pollutant_names[code])
		.filter((value): value is string => Boolean(value));
	if (named.length) {
		points.push(
			en
				? `Pollutants. I am especially concerned about ${list(named, lang)}. Please explain how much the facility may release, and how the permit limits and checks these emissions.`
				: `Contaminantes. Me preocupan sobre todo: ${list(named, lang)}. Por favor expliquen cuánto puede echar la instalación y cómo el permiso limita y verifica estas emisiones.`
		);
	}

	if (input.kind === 'hearing') {
		lines.push(en ? 'I am asking for a hearing because:' : 'Pido una audiencia porque:', '');
		if (points.length) lines.push(...points.map((p) => `- ${p}`), '');
		lines.push(
			en
				? 'This permit affects me directly because of where I live, learn or work, and my interests are not adequately represented by others in this process. A public hearing would let people who live and work near the facility ask questions and speak in person. Please hold it in the evening, near the facility, with Spanish interpretation.'
				: 'Este permiso me afecta directamente por el lugar donde vivo, estudio o trabajo, y otras personas en este proceso no representan adecuadamente mis intereses. Una audiencia pública permitiría que la gente que vive y trabaja cerca de la instalación haga preguntas y hable en persona. Por favor realicen la audiencia por la tarde, cerca de la instalación y con interpretación al español.',
			''
		);
	} else if (points.length) {
		lines.push(
			en
				? 'Please consider these concerns before you make a decision:'
				: 'Por favor consideren estas preocupaciones antes de tomar una decisión:',
			''
		);
		lines.push(...points.map((p) => `- ${p}`), '');
	}

	const story = input.story.trim();
	if (story) lines.push(story, '');

	lines.push(
		input.kind === 'hearing'
			? en
				? 'Please send me notice of the hearing date and of your final decision.'
				: 'Por favor avísenme la fecha de la audiencia y su decisión final.'
			: en
				? 'Please add me to the mailing list for this permit, and send me your final decision and your response to comments.'
				: 'Por favor agréguenme a la lista de correo de este permiso y mándenme su decisión final y su respuesta a los comentarios.',
		''
	);
	lines.push(en ? 'Sincerely,' : 'Atentamente,', '');
	const sign = signature(input);
	lines.push(...(sign.length ? sign : [name]));

	return {
		subject,
		body:
			lines
				.join('\n')
				.replace(/\n{3,}/g, '\n\n')
				.trim() + '\n'
	};
}

export function mailto(to: string, letter: Letter): string {
	const params = new URLSearchParams({ subject: letter.subject, body: letter.body });
	return `mailto:${encodeURIComponent(to)}?${params.toString().replaceAll('+', '%20')}`;
}
