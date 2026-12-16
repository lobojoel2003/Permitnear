import type { Lang } from './i18n.ts';
import type { NoticeSummary, Status } from './types.ts';

export const METERS_PER_MILE = 1609.344;

const LOCALE: Record<Lang, string> = { en: 'en-US', es: 'es-US' };

/** Parse "YYYY-MM-DD" as a calendar date (no time-zone shifts). */
export function parseDay(iso: string): Date {
	const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
	return new Date(Date.UTC(y, m - 1, d));
}

export function formatDate(iso: string, lang: Lang, style: 'long' | 'short' = 'long'): string {
	const options: Intl.DateTimeFormatOptions =
		style === 'long'
			? { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }
			: { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' };
	return new Intl.DateTimeFormat(LOCALE[lang], options).format(parseDay(iso));
}

export function formatTimestamp(iso: string, lang: Lang): string {
	return new Intl.DateTimeFormat(LOCALE[lang], {
		month: 'short',
		day: 'numeric',
		year: 'numeric',
		hour: 'numeric',
		minute: '2-digit',
		timeZone: 'America/Chicago',
		timeZoneName: 'short'
	}).format(new Date(iso));
}

/** Today's date in U.S. Central time as "YYYY-MM-DD" (the states we cover span CT/ET/MT). */
export function today(now: Date = new Date()): string {
	return new Intl.DateTimeFormat('en-CA', {
		timeZone: 'America/Chicago',
		year: 'numeric',
		month: '2-digit',
		day: '2-digit'
	}).format(now);
}

export function daysBetween(fromIso: string, toIso: string): number {
	return Math.round((parseDay(toIso).getTime() - parseDay(fromIso).getTime()) / 86_400_000);
}

export function status(
	notice: Pick<NoticeSummary, 'stage' | 'comment_deadline' | 'hearing_on' | 'decision'>,
	on: string
): Status {
	if (notice.stage === 'final' || notice.decision) return 'final';
	if (notice.comment_deadline && notice.comment_deadline < on) return 'closed';
	if (notice.hearing_on && notice.hearing_on >= on) return 'hearing';
	if (!notice.comment_deadline) return 'tbd';
	return 'open';
}

export function miles(meters: number, lang: Lang): string {
	const value = Math.max(meters / METERS_PER_MILE, 0.1);
	return new Intl.NumberFormat(LOCALE[lang], {
		maximumFractionDigits: 1,
		minimumFractionDigits: 1
	}).format(value);
}

export function number(value: number, lang: Lang): string {
	return new Intl.NumberFormat(LOCALE[lang]).format(value);
}

/** Round a population estimate so it does not look more precise than it is. */
export function roughCount(value: number): number {
	if (value < 100) return Math.round(value / 10) * 10;
	if (value < 1000) return Math.round(value / 50) * 50;
	return Math.round(value / 100) * 100;
}
