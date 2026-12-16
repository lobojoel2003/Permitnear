import { text } from '@sveltejs/kit';
import { unsubscribe } from '#lib/server/subscriptions.ts';
import type { RequestHandler } from './$types';

/** RFC 8058 one-click unsubscribe, called by mail clients from the List-Unsubscribe header. */
export const POST: RequestHandler = async ({ params }) => {
	await unsubscribe(params.token);
	return text('Unsubscribed', { status: 200 });
};
