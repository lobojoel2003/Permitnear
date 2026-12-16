<script lang="ts">
	import { enhance } from '$app/forms';
	import type { Lang, Translate } from '#lib/i18n.ts';
	import type { Area } from '#lib/types.ts';

	interface Props {
		lang: Lang;
		t: Translate;
		area: Area | null;
		countyFips: string | null;
		action?: string;
		result?: { ok?: boolean; error?: string; channel?: string; masked?: string } | null;
	}

	let { lang, t, area, countyFips, action = '?/subscribe', result = null }: Props = $props();
	let channel: 'email' | 'sms' = $state('email');
	// Defaults to the page language; the person can pick another.
	let locale: Lang = $derived(lang);
	let sending = $state(false);
</script>

<form
	method="POST"
	{action}
	class="card stack"
	use:enhance={() => {
		sending = true;
		return async ({ update }) => {
			await update({ reset: false });
			sending = false;
		};
	}}
>
	<h2>{t('sub.heading')}</h2>
	<input type="hidden" name="area" value={area ? JSON.stringify(area) : ''} />
	<input type="hidden" name="county" value={countyFips ?? ''} />

	{#if result?.ok && result.channel === 'email'}
		<p class="notice-box" role="status">{t('sub.check.email', { address: result.masked ?? '' })}</p>
	{:else}
		{#if !area}<p class="muted small">{t('sub.need.area')}</p>{/if}
		<fieldset>
			<legend>{t('sub.how')}</legend>
			<div class="segmented">
				<label>
					<input type="radio" name="channel" value="email" bind:group={channel} /><span>
						✉️ {t('sub.email')}
					</span>
				</label>
				<label>
					<input type="radio" name="channel" value="sms" bind:group={channel} /><span>
						💬 {t('sub.sms')}
					</span>
				</label>
			</div>
		</fieldset>

		{#if channel === 'email'}
			<div class="field">
				<label for="email">{t('sub.email.label')}</label>
				<input id="email" name="email" type="email" autocomplete="email" required />
			</div>
		{:else}
			<div class="field">
				<label for="phone">{t('sub.phone.label')}</label>
				<input id="phone" name="phone" type="tel" autocomplete="tel" inputmode="tel" required />
			</div>
		{/if}

		<div class="row">
			<div class="field">
				<label for="locale">{t('sub.lang')}</label>
				<select id="locale" name="locale" bind:value={locale}>
					<option value="en">English</option>
					<option value="es">Español</option>
				</select>
			</div>
			<div class="field">
				<label for="label">{t('sub.label')}</label>
				<input
					id="label"
					name="label"
					type="text"
					maxlength="60"
					placeholder={t('sub.label.placeholder')}
				/>
			</div>
		</div>

		{#if channel === 'sms'}
			<label class="check small">
				<input type="checkbox" name="consent" value="yes" required />
				<span>{t('sub.sms.consent')}</span>
			</label>
		{/if}

		{#if result?.error}
			<p class="notice-box error small" role="alert">{result.error}</p>
		{/if}

		<button class="btn btn-primary" type="submit" disabled={!area || sending}>
			{t('sub.submit')}
		</button>
		<p class="small muted">🔒 {t('sub.privacy')}</p>
	{/if}
</form>

<style>
	.row {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.8rem;
	}

	@media (max-width: 560px) {
		.row {
			grid-template-columns: 1fr;
		}
	}
</style>
