<script lang="ts">
	import { enhance } from '$app/forms';
	import Map from '#lib/components/Map.svelte';
	import NoticeCard from '#lib/components/NoticeCard.svelte';
	import { translator } from '#lib/i18n.ts';
	import { maskAddress } from '#lib/mask.ts';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const t = $derived(translator(data.lang));
	const s = $derived(data.subscriber);
</script>

<svelte:head>
	<title>{t('manage.title')} · Permitnear</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="narrow page stack">
	<h1>{t('manage.title')}</h1>

	{#if form?.deleted}
		<p class="notice-box" role="status">{t('manage.deleted')}</p>
	{:else}
		{#if data.confirmed}<p class="notice-box" role="status">✅ {t('sub.confirmed')}</p>{/if}
		{#if form?.unsubscribed || s.unsubscribed}<p class="notice-box warn" role="status">
				{t('manage.unsubscribed')}
			</p>{/if}

		<section class="card stack">
			<p>{t('manage.channel', { address: maskAddress(s.channel, s.address) })}</p>
			{#if !s.confirmed}<p class="notice-box warn small">{t('manage.pending')}</p>{/if}
			<form method="POST" action="?/locale" class="inline" use:enhance>
				<div class="field">
					<label for="locale">{t('manage.lang')}</label>
					<select id="locale" name="locale" value={s.locale}>
						<option value="en">English</option>
						<option value="es">Español</option>
					</select>
				</div>
				<button class="btn" type="submit">{t('manage.save')}</button>
				{#if form?.saved}<span class="muted" role="status">{t('manage.saved')}</span>{/if}
			</form>
		</section>

		<section class="card stack">
			<h2>{t('manage.areas')}</h2>
			{#each s.areas as a (a.id)}
				{@const ring = (JSON.parse(a.geojson) as { coordinates: [number, number][][] })
					.coordinates[0]}
				<div class="area">
					<Map
						label={a.label ?? t('area.heading')}
						area={{ kind: 'polygon', ring }}
						height="220px"
					/>
					<div class="area-row">
						<strong>{a.label ?? t('area.heading')}</strong>
						{#if !a.confirmed}<span class="chip chip-closed">{t('manage.pending')}</span>{/if}
						<form method="POST" action="?/removeArea" use:enhance>
							<input type="hidden" name="id" value={a.id} />
							<button class="btn btn-small" type="submit">{t('manage.remove.area')}</button>
						</form>
					</div>
				</div>
			{/each}
		</section>

		{#if data.notices.length}
			<section class="stack">
				<h2>{t('manage.open')}</h2>
				{#each data.notices as notice (notice.slug)}
					<NoticeCard {notice} lang={data.lang} {t} today={data.today} />
				{/each}
			</section>
		{/if}

		<section class="card stack danger">
			<form method="POST" action="?/unsubscribe" use:enhance>
				<button class="btn btn-danger" type="submit">{t('manage.unsubscribe')}</button>
			</form>
			<form method="POST" action="?/delete" use:enhance>
				<button class="btn btn-danger" type="submit">{t('manage.delete')}</button>
				<p class="small muted">{t('manage.delete.help')}</p>
			</form>
		</section>
	{/if}
</div>

<style>
	.page {
		padding: 2rem 0;
	}

	.inline {
		display: flex;
		gap: 0.8rem;
		align-items: flex-end;
		flex-wrap: wrap;
	}

	.area-row {
		display: flex;
		gap: 0.8rem;
		align-items: center;
		flex-wrap: wrap;
		margin-top: 0.6rem;
	}

	.area-row form {
		margin-left: auto;
	}
</style>
