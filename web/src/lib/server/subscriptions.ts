import { createHash, createHmac, randomBytes, randomInt, timingSafeEqual } from 'node:crypto';
import type { Lang } from '#lib/i18n.ts';
import type { Area } from '#lib/types.ts';
import { db } from './db.ts';
import { areaSql } from './notices.ts';

export type Channel = 'email' | 'sms';

const EMAIL = /^[^\s@<>()[\]\\,;:"]{1,64}@[a-z0-9.-]{1,253}\.[a-z]{2,24}$/i;
const ALLOWED_RADII = [805, 1609, 3219, 4828, 8047]; // 0.5, 1, 2, 3, 5 miles
const MAX_POLYGON_KM2 = 500;

export function normalizeEmail(value: string): string | null {
	const email = value.trim().toLowerCase();
	return EMAIL.test(email) && !email.includes('..') ? email : null;
}

/** U.S. numbers only, as E.164 (+1XXXXXXXXXX). */
export function normalizePhone(value: string): string | null {
	let digits = value.replace(/\D/g, '');
	if (digits.length === 11 && digits.startsWith('1')) digits = digits.slice(1);
	if (digits.length !== 10 || /^[01]/.test(digits) || /^\d{3}[01]/.test(digits)) return null;
	return `+1${digits}`;
}

import { maskAddress } from '#lib/mask.ts';

export { maskAddress };

/** Validate an area sent by the browser. Coordinates must be in or near the United States. */
export function parseArea(raw: unknown): Area | null {
	if (!raw || typeof raw !== 'object') return null;
	const a = raw as Record<string, unknown>;
	const inUS = (lat: number, lon: number) =>
		Number.isFinite(lat) && Number.isFinite(lon) && lat > 17 && lat < 72 && lon > -180 && lon < -64;
	if (a.kind === 'radius') {
		const lat = Number(a.lat);
		const lon = Number(a.lon);
		const radius = Number(a.radius_m);
		if (!inUS(lat, lon) || !ALLOWED_RADII.includes(radius)) return null;
		const place = typeof a.place === 'string' ? a.place.slice(0, 200) : undefined;
		return { kind: 'radius', lat, lon, radius_m: radius, place };
	}
	if (a.kind === 'polygon' && Array.isArray(a.ring)) {
		const ring = a.ring as unknown[];
		if (ring.length < 4 || ring.length > 201) return null;
		const points: [number, number][] = [];
		for (const p of ring) {
			if (!Array.isArray(p) || p.length !== 2) return null;
			const [lon, lat] = p.map(Number);
			if (!inUS(lat, lon)) return null;
			points.push([lon, lat]);
		}
		const [first, last] = [points[0], points.at(-1)!];
		if (first[0] !== last[0] || first[1] !== last[1]) points.push(first);
		return { kind: 'polygon', ring: points };
	}
	return null;
}

function hashCode(subscriberId: string, code: string): string {
	return createHash('sha256').update(`${subscriberId}:${code}`).digest('hex');
}

export interface CreateResult {
	id: string;
	channel: Channel;
	address: string;
	alreadyConfirmed: boolean;
}

export class AreaError extends Error {}

/**
 * Create (or reuse) a subscriber, add a pending watch area, and queue a
 * confirmation email or SMS code. Nothing triggers alerts until confirmed.
 */
export async function createSubscription(input: {
	channel: Channel;
	address: string;
	locale: Lang;
	label: string | null;
	area: Area;
	countyFips: string[];
	siteUrl: string;
}): Promise<CreateResult> {
	const sql = db();
	return sql.begin(async (tx) => {
		const geog = areaSql(tx as never, input.area);
		const [check] = await tx<{ valid: boolean; km2: number }[]>`
			SELECT ST_IsValid(g::geometry) AS valid, ST_Area(g) / 1e6 AS km2 FROM (SELECT ${geog} AS g) q
		`;
		if (!check.valid || check.km2 > MAX_POLYGON_KM2) throw new AreaError('invalid area');

		const token = randomBytes(24).toString('base64url');
		const [subscriber] = await tx<
			{ id: string; confirmed_at: Date | null; unsubscribed_at: Date | null; token: string }[]
		>`
			INSERT INTO subscribers (channel, address, locale, token)
			VALUES (${input.channel}, ${input.address}, ${input.locale}, ${token})
			ON CONFLICT (channel, address) DO UPDATE SET locale = EXCLUDED.locale
			RETURNING id, confirmed_at, unsubscribed_at, token
		`;
		if (subscriber.unsubscribed_at) {
			// Signing up again after stopping: start over with a fresh confirmation.
			await tx`UPDATE subscribers SET unsubscribed_at = NULL, confirmed_at = NULL WHERE id = ${subscriber.id}`;
			subscriber.confirmed_at = null;
		}

		const center =
			input.area.kind === 'radius'
				? tx`ST_SetSRID(ST_MakePoint(${input.area.lon!}::float8, ${input.area.lat!}::float8), 4326)::geography`
				: tx`NULL`;
		await tx`
			INSERT INTO watch_areas (subscriber_id, label, kind, center, radius_m, area, county_fips)
			VALUES (${subscriber.id}, ${input.label}, ${input.area.kind}, ${center},
				${input.area.radius_m ?? null}::int, ${geog}, ${input.countyFips}::char(5)[])
		`;

		if (input.channel === 'email') {
			const link = `${input.siteUrl}${input.locale === 'es' ? '/es' : ''}/confirm/${subscriber.token}`;
			const message = confirmationEmail(input.locale, link, input.label);
			await tx`
				INSERT INTO outbox (channel, recipient, subject, body_text, body_html)
				VALUES ('email', ${input.address}, ${message.subject}, ${message.text}, ${message.html})
			`;
		} else {
			const code = String(randomInt(0, 1_000_000)).padStart(6, '0');
			await tx`
				UPDATE subscribers SET confirm_code_hash = ${hashCode(subscriber.id, code)},
					confirm_attempts = 0, confirm_expires_at = now() + interval '30 minutes'
				WHERE id = ${subscriber.id}
			`;
			await tx`
				INSERT INTO outbox (channel, recipient, body_text)
				VALUES ('sms', ${input.address}, ${confirmationSms(input.locale, code)})
			`;
		}
		return {
			id: subscriber.id,
			channel: input.channel,
			address: input.address,
			alreadyConfirmed: Boolean(subscriber.confirmed_at)
		};
	});
}

async function confirmAll(subscriberId: string): Promise<void> {
	const sql = db();
	await sql`UPDATE subscribers SET confirmed_at = COALESCE(confirmed_at, now()), confirm_code_hash = NULL WHERE id = ${subscriberId}`;
	await sql`UPDATE watch_areas SET confirmed_at = now() WHERE subscriber_id = ${subscriberId} AND confirmed_at IS NULL`;
}

/** Email link: confirm the subscriber and every pending area. */
export async function confirmByToken(token: string): Promise<boolean> {
	const sql = db();
	const [row] = await sql<
		{ id: string }[]
	>`SELECT id FROM subscribers WHERE token = ${token} AND unsubscribed_at IS NULL`;
	if (!row) return false;
	await confirmAll(row.id);
	return true;
}

/** The masked phone number waiting for an SMS code, for the verify page. */
export async function maskedPhone(subscriberId: string): Promise<string | null> {
	if (!/^[0-9a-f-]{36}$/i.test(subscriberId)) return null;
	const [row] = await db()<{ address: string }[]>`
		SELECT address FROM subscribers WHERE id = ${subscriberId} AND channel = 'sms'
	`;
	return row ? maskAddress('sms', row.address) : null;
}

/** SMS code: returns the manage token on success. Five tries, 30 minutes. */
export async function verifySmsCode(subscriberId: string, code: string): Promise<string | null> {
	const sql = db();
	if (!/^[0-9a-f-]{36}$/i.test(subscriberId) || !/^\d{6}$/.test(code.trim())) return null;
	const [row] = await sql<
		{ id: string; token: string; confirm_code_hash: string | null; ok: boolean }[]
	>`
		UPDATE subscribers SET confirm_attempts = confirm_attempts + 1
		WHERE id = ${subscriberId} AND channel = 'sms'
		RETURNING id, token, confirm_code_hash,
			(confirm_attempts <= 5 AND confirm_expires_at > now()) AS ok
	`;
	if (!row?.confirm_code_hash || !row.ok) return null;
	const expected = Buffer.from(row.confirm_code_hash, 'hex');
	const actual = Buffer.from(hashCode(row.id, code.trim()), 'hex');
	if (!timingSafeEqual(expected, actual)) return null;
	await confirmAll(row.id);
	return row.token;
}

export interface ManagedArea {
	id: string;
	label: string | null;
	kind: 'radius' | 'polygon';
	radius_m: number | null;
	confirmed: boolean;
	geojson: string;
}

export interface Subscriber {
	id: string;
	channel: Channel;
	address: string;
	locale: Lang;
	confirmed: boolean;
	unsubscribed: boolean;
	areas: ManagedArea[];
}

export async function getByToken(token: string): Promise<Subscriber | null> {
	const sql = db();
	const [row] = await sql<Omit<Subscriber, 'areas'>[]>`
		SELECT id, channel, address, locale, confirmed_at IS NOT NULL AS confirmed,
			unsubscribed_at IS NOT NULL AS unsubscribed
		FROM subscribers WHERE token = ${token}
	`;
	if (!row) return null;
	const areas = await sql<ManagedArea[]>`
		SELECT id, label, kind, radius_m, confirmed_at IS NOT NULL AS confirmed,
			ST_AsGeoJSON(area, 6) AS geojson
		FROM watch_areas WHERE subscriber_id = ${row.id} ORDER BY created_at
	`;
	return { ...row, areas };
}

export async function setLocale(token: string, locale: Lang): Promise<void> {
	await db()`UPDATE subscribers SET locale = ${locale} WHERE token = ${token}`;
}

export async function removeArea(token: string, areaId: string): Promise<void> {
	await db()`
		DELETE FROM watch_areas WHERE id = ${areaId}
		AND subscriber_id = (SELECT id FROM subscribers WHERE token = ${token})
	`;
}

export async function unsubscribe(token: string): Promise<boolean> {
	const rows =
		await db()`UPDATE subscribers SET unsubscribed_at = now() WHERE token = ${token} RETURNING id`;
	return rows.length > 0;
}

/** Delete the subscriber, their areas and alert history (cascade) and pending messages. */
export async function deleteData(token: string): Promise<boolean> {
	const sql = db();
	return sql.begin(async (tx) => {
		const [row] = await tx<{ id: string; address: string }[]>`
			DELETE FROM subscribers WHERE token = ${token} RETURNING id, address
		`;
		if (!row) return false;
		await tx`DELETE FROM outbox WHERE recipient = ${row.address} AND status = 'pending'`;
		return true;
	});
}

const STOP_WORDS = new Set([
	'stop',
	'stopall',
	'unsubscribe',
	'cancel',
	'end',
	'quit',
	'parar',
	'cancelar'
]);
const START_WORDS = new Set(['start', 'unstop', 'yes']);
const HELP_WORDS = new Set(['help', 'info', 'ayuda']);

/** Handle an inbound SMS (Twilio webhook). Returns the reply text, if any. */
export async function inboundSms(from: string, body: string): Promise<string | null> {
	const phone = normalizePhone(from);
	if (!phone) return null;
	const word = body.trim().toLowerCase().split(/\s+/)[0] ?? '';
	const sql = db();
	if (STOP_WORDS.has(word)) {
		await sql`UPDATE subscribers SET unsubscribed_at = now() WHERE channel = 'sms' AND address = ${phone}`;
		return null; // the carrier/Twilio sends the standard opt-out confirmation
	}
	if (START_WORDS.has(word)) {
		await sql`UPDATE subscribers SET unsubscribed_at = NULL WHERE channel = 'sms' AND address = ${phone} AND confirmed_at IS NOT NULL`;
		return null;
	}
	if (HELP_WORDS.has(word)) {
		return word === 'ayuda'
			? 'Permitnear: alertas de permisos de aire. Responda STOP para cancelar. Más información en el sitio web de Permitnear.'
			: 'Permitnear: air permit alerts. Reply STOP to cancel. More at the Permitnear website.';
	}
	return null;
}

/** Validate Twilio's X-Twilio-Signature header (HMAC-SHA1 of URL + sorted params). */
export function validTwilioSignature(
	authToken: string,
	signature: string,
	url: string,
	params: Record<string, string>
): boolean {
	const data = Object.keys(params)
		.sort()
		.reduce((acc, key) => acc + key + params[key], url);
	const expected = createHmac('sha1', authToken).update(data).digest('base64');
	const a = Buffer.from(expected);
	const b = Buffer.from(signature);
	return a.length === b.length && timingSafeEqual(a, b);
}

function confirmationEmail(lang: Lang, link: string, label: string | null) {
	const area = label ? ` (${label})` : '';
	if (lang === 'es') {
		const subject = 'Confirme sus alertas de Permitnear';
		const text = `Hola:\n\nAlguien (ojalá usted) pidió que Permitnear mande a este correo alertas de permisos de aire para una zona${area}.\n\nConfirme aquí para empezar:\n${link}\n\nSi no fue usted, ignore este mensaje. No le volveremos a escribir.\n\n— Permitnear\n`;
		return { subject, text, html: emailHtml('es', subject, text, link, 'Confirmar mis alertas') };
	}
	const subject = 'Confirm your Permitnear alerts';
	const text = `Hi,\n\nSomeone (hopefully you) asked Permitnear to send air permit alerts for an area${area} to this address.\n\nConfirm here to start:\n${link}\n\nIf this was not you, ignore this email. We will not write again.\n\n— Permitnear\n`;
	return { subject, text, html: emailHtml('en', subject, text, link, 'Confirm my alerts') };
}

function escapeHtml(value: string): string {
	return value.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function emailHtml(
	lang: Lang,
	subject: string,
	text: string,
	link: string,
	button: string
): string {
	const paragraphs = text
		.split('\n\n')
		.filter((p) => !p.includes(link))
		.map(
			(p) =>
				`<p style="margin:0 0 14px;font-size:16px;line-height:1.5;">${escapeHtml(p).replaceAll('\n', '<br>')}</p>`
		)
		.join('');
	return `<!doctype html><html lang="${lang}"><head><meta charset="utf-8"><title>${escapeHtml(subject)}</title></head>
<body style="margin:0;background:#f4f1ea;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1d2a26;">
<div style="max-width:520px;margin:24px auto;background:#fff;border-radius:12px;overflow:hidden">
<div style="background:#0f4c45;color:#fff;padding:16px 22px;font-weight:700;font-size:18px">Permitnear</div>
<div style="padding:22px">${paragraphs}
<p style="margin:18px 0 0"><a href="${escapeHtml(link)}" style="display:inline-block;background:#0f4c45;color:#fff;text-decoration:none;padding:12px 18px;border-radius:8px;font-weight:600">${button}</a></p>
</div></div></body></html>`;
}

function confirmationSms(lang: Lang, code: string): string {
	return lang === 'es'
		? `Código de Permitnear: ${code}. Escríbalo en el sitio para empezar las alertas de permisos de aire. Responda STOP para cancelar.`
		: `Permitnear code: ${code}. Enter it on the website to start air permit alerts. Reply STOP to opt out.`;
}
