import { db } from './db.ts';

/**
 * Fixed-window rate limit stored in Postgres, so it works across several
 * web processes. Returns true when the request is allowed.
 */
export async function allow(key: string, limit: number, windowSeconds: number): Promise<boolean> {
	const sql = db();
	const [row] = await sql<{ hits: number }[]>`
		INSERT INTO rate_limits (key, window_start, hits)
		VALUES (${key}, to_timestamp(floor(extract(epoch FROM now()) / ${windowSeconds}::int) * ${windowSeconds}::int), 1)
		ON CONFLICT (key, window_start) DO UPDATE SET hits = rate_limits.hits + 1
		RETURNING hits
	`;
	if (Math.random() < 0.01) {
		await sql`DELETE FROM rate_limits WHERE window_start < now() - interval '2 days'`;
	}
	return row.hits <= limit;
}
