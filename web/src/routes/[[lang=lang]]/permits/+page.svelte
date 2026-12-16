<script lang="ts">
	import Map from '#lib/components/Map.svelte';
	import NoticeCard from '#lib/components/NoticeCard.svelte';
	import { prefix, translator } from '#lib/i18n.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const t = $derived(translator(data.lang));
	const STATE_NAMES: Record<string, string> = { CO: 'Colorado', IN: 'Indiana', LA: 'Louisiana' };
	const located = $derived(data.notices.filter((n) => n.lat !== null && n.precision !== 'none'));
</script>

<svelte:head>
	<title>{t('list.title')} · Permitnear</title>
	<meta name="description" content={t('list.lead')} />
</svelte:head>

<div class="wrap page">
	<h1>{t('list.title')}</h1>
	<p class="muted">{t('list.lead')}</p>

	<form method="GET" class="filters" data-sveltekit-keepfocus>
		<div class="field">
			<label for="state">{t('list.state')}</label>
			<select id="state" name="state" value={data.state}>
				<option value="">{t('list.all.states')}</option>
				{#each data.states as s (s.state)}
					<option value={s.state}>{STATE_NAMES[s.state] ?? s.state}</option>
				{/each}
			</select>
		</div>
		<div class="field">
			<label for="show">{t('list.show')}</label>
			<select id="show" name="show" value={data.all ? 'all' : 'open'}>
				<option value="open">{t('list.show.open')}</option>
				<option value="all">{t('list.show.all')}</option>
			</select>
		</div>
		<button class="btn" type="submit">{t('list.filter')}</button>
	</form>

	{#if located.length}
		<Map
			label={t('list.title')}
			notices={located}
			noticeHref={(slug) => `${prefix(data.lang)}/permits/${slug}`}
			height="380px"
		/>
	{/if}

	<p class="count muted small">{data.notices.length}</p>
	{#if data.notices.length === 0}
		<p>{t('list.empty')}</p>
	{:else}
		<div class="grid">
			{#each data.notices as notice (notice.slug)}
				<NoticeCard {notice} lang={data.lang} {t} today={data.today} />
			{/each}
		</div>
	{/if}
</div>

<style>
	.page {
		padding-top: 2rem;
	}

	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 0.8rem;
		align-items: flex-end;
		margin: 1rem 0 1.25rem;
	}

	.filters .field {
		min-width: 200px;
	}

	.count {
		margin: 1rem 0 0.5rem;
	}

	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
		gap: 1rem;
	}
</style>
