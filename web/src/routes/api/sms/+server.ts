import { PUBLIC_SITE_URL, TWILIO_AUTH_TOKEN } from '$app/env/private';
import { error } from '@sveltejs/kit';
import { inboundSms, validTwilioSignature } from '#lib/server/subscriptions.ts';
import type { RequestHandler } from './$types';

function twiml(message: string | null): Response {
	const escaped = message?.replace(
		/[<>&]/g,
		(c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;' })[c]!
	);
	const body = escaped ? `<Message>${escaped}</Message>` : '';
	return new Response(`<?xml version="1.0" encoding="UTF-8"?><Response>${body}</Response>`, {
		headers: { 'Content-Type': 'text/xml' }
	});
}

/** Twilio inbound-message webhook: STOP / START / HELP keywords. */
export const POST: RequestHandler = async ({ request, url }) => {
	const form = await request.formData();
	const params: Record<string, string> = {};
	for (const [key, value] of form.entries()) {
		if (typeof value === 'string') params[key] = value;
	}
	const token = TWILIO_AUTH_TOKEN;
	if (!token) error(503, 'SMS is not configured');
	const publicUrl = `${PUBLIC_SITE_URL || url.origin}${url.pathname}`;
	const signature = request.headers.get('x-twilio-signature') ?? '';
	if (!validTwilioSignature(token, signature, publicUrl, params)) error(403, 'Bad signature');
	return twiml(await inboundSms(params.From ?? '', params.Body ?? ''));
};
