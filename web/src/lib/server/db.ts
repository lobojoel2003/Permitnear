import { DATABASE_POOL_SIZE, DATABASE_URL } from '$app/env/private';
import postgres, { type Sql } from 'postgres';

let client: Sql | undefined;

/** Shared connection pool, created on first use so builds work without a database. */
export function db(): Sql {
	if (!client) {
		if (!DATABASE_URL) throw new Error('DATABASE_URL is not set');
		client = postgres(DATABASE_URL, {
			max: DATABASE_POOL_SIZE,
			idle_timeout: 30,
			connect_timeout: 10,
			onnotice: () => {}
		});
	}
	return client;
}
