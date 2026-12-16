export function maskAddress(channel: 'email' | 'sms', address: string): string {
	if (channel === 'sms') return `(•••) •••-${address.slice(-4)}`;
	const [user, domain] = address.split('@');
	return `${user.slice(0, 2)}${'•'.repeat(Math.max(user.length - 2, 1))}@${domain}`;
}
