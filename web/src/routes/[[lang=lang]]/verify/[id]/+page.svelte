<script lang="ts">
	import { enhance } from '$app/forms';
	import { translator } from '#lib/i18n.ts';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const t = $derived(translator(data.lang));
</script>

<svelte:head><title>{t('sub.verify')} · Permitnear</title></svelte:head>

<div class="narrow page">
	<form method="POST" class="card stack" use:enhance>
		<h1>{t('sub.verify')}</h1>
		<p>{t('sub.check.sms', { address: data.masked })}</p>
		<div class="field">
			<label for="code">{t('sub.code')}</label>
			<input
				id="code"
				name="code"
				type="text"
				inputmode="numeric"
				autocomplete="one-time-code"
				pattern={'[0-9]{6}'}
				maxlength="6"
				required
			/>
		</div>
		{#if form?.error}<p class="notice-box error" role="alert">{form.error}</p>{/if}
		<button class="btn btn-primary" type="submit">{t('sub.verify')}</button>
	</form>
</div>

<style>
	.page {
		padding: 3rem 0;
	}

	input {
		font-size: 1.6rem;
		letter-spacing: 0.4em;
		max-width: 12ch;
	}
</style>
