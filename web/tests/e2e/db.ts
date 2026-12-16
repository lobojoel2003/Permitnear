import postgres from 'postgres';

export const sql = postgres(
	process.env.DATABASE_URL ?? 'postgresql://permitnear:permitnear@localhost:5432/permitnear_e2e',
	{ max: 2, onnotice: () => {} }
);

export async function lastMessage(recipient: string) {
	const [row] = await sql<{ subject: string | null; body_text: string }[]>`
		SELECT subject, body_text FROM outbox WHERE recipient = ${recipient} ORDER BY id DESC LIMIT 1
	`;
	return row;
}

export async function slugFor(facility: string): Promise<string> {
	const [row] = await sql<{ slug: string }[]>`
		SELECT slug FROM notices WHERE facility_name = ${facility} ORDER BY id LIMIT 1
	`;
	return row.slug;
}
