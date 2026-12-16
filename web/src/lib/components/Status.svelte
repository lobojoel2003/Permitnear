<script lang="ts">
	import type { Translate } from '#lib/i18n.ts';
	import type { Status } from '#lib/types.ts';

	let { status, t }: { status: Status; t: Translate } = $props();
	const KEYS = {
		open: 'status.open',
		hearing: 'status.hearing',
		closed: 'status.closed',
		final: 'status.final',
		tbd: 'status.tbd'
	} as const;
</script>

<span class="chip chip-{status}">{t(KEYS[status])}</span>
