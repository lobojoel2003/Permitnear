<script lang="ts">
	import AreaPicker from '#lib/components/AreaPicker.svelte';
	import NoticeCard from '#lib/components/NoticeCard.svelte';
	import SubscribeForm from '#lib/components/SubscribeForm.svelte';
	import { prefix, translator } from '#lib/i18n.ts';
	import type { Area, NoticeSummary } from '#lib/types.ts';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const t = $derived(translator(data.lang));
	let area: Area | null = $state(null);
	let nearby: NoticeSummary[] = $state([]);
	let countyFips: string | null = $state(null);

	const STATE_NAMES: Record<string, string> = { CO: 'Colorado', IN: 'Indiana', LA: 'Louisiana' };
</script>

<svelte:head>
	<title>Permitnear · {t('site.tagline')}</title>
	<meta name="description" content={t('site.description')} />
	<meta property="og:title" content="Permitnear · {t('site.tagline')}" />
	<meta property="og:description" content={t('site.description')} />
</svelte:head>

<section class="hero">
	<div class="wrap hero-grid">
		<div>
			<h1>{t('home.title')}</h1>
			<p class="lead">{t('home.lead')}</p>
		</div>
		<ol class="steps">
			<li><strong>{t('home.step1')}</strong><span>{t('home.step1.text')}</span></li>
			<li><strong>{t('home.step2')}</strong><span>{t('home.step2.text')}</span></li>
			<li><strong>{t('home.step3')}</strong><span>{t('home.step3.text')}</span></li>
		</ol>
	</div>
</section>

<section class="wrap main-grid" aria-labelledby="area-heading">
	<div class="card">
		<h2 id="area-heading">{t('area.heading')}</h2>
		<AreaPicker lang={data.lang} {t} bind:area bind:notices={nearby} bind:countyFips />
	</div>
	<div class="side">
		<SubscribeForm lang={data.lang} {t} {area} {countyFips} result={form} />
		<section class="card" aria-labelledby="nearby-h">
			<h2 id="nearby-h">{t('home.nearby')}</h2>
			{#if !area}
				<p class="muted">{t('home.nearby.pick')}</p>
			{:else if nearby.length === 0}
				<p class="muted">{t('home.nearby.none')}</p>
			{:else}
				<div class="list">
					{#each nearby as notice (notice.slug)}
						<NoticeCard {notice} lang={data.lang} {t} today={data.today} />
					{/each}
				</div>
			{/if}
		</section>
	</div>
</section>

<section class="wrap latest" aria-labelledby="latest-heading">
	<div class="head">
		<h2 id="latest-heading">{t('home.latest')}</h2>
		<a href="{prefix(data.lang)}/permits">{t('home.all')} →</a>
	</div>
	<div class="grid">
		{#each data.latest as notice (notice.slug)}
			<NoticeCard {notice} lang={data.lang} {t} today={data.today} />
		{/each}
	</div>
	{#if data.states.length}
		<p class="coverage">
			<strong>{t('home.coverage')}:</strong>
			{#each data.states as s, i (s.state)}
				<a href="{prefix(data.lang)}/permits?state={s.state}">
					{STATE_NAMES[s.state] ?? s.state} ({s.open})
				</a>{i < data.states.length - 1 ? ' · ' : ''}
			{/each}
			<span class="muted"> {t('home.coverage.more')}</span>
		</p>
	{/if}
</section>

<style>
	.hero {
		background:
			radial-gradient(circle at 85% 20%, rgb(242 179 61 / 18%), transparent 40%),
			linear-gradient(180deg, #0f4c45, #0c3f39);
		color: #fff;
		padding: 3.2rem 0 4.6rem;
	}

	.hero-grid {
		display: grid;
		grid-template-columns: 1.4fr 1fr;
		gap: 2.5rem;
		align-items: center;
	}

	.lead {
		font-size: 1.15rem;
		max-width: 60ch;
		color: #e4f0ec;
		margin: 0;
	}

	.steps {
		list-style: none;
		counter-reset: step;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.8rem;
	}

	.steps li {
		counter-increment: step;
		display: grid;
		grid-template-columns: 2.2rem 1fr;
		column-gap: 0.8rem;
		background: rgb(255 255 255 / 8%);
		border: 1px solid rgb(255 255 255 / 16%);
		border-radius: 12px;
		padding: 0.8rem 1rem;
	}

	.steps li::before {
		content: counter(step);
		grid-row: span 2;
		width: 2.2rem;
		height: 2.2rem;
		border-radius: 50%;
		background: #f2b33d;
		color: #1c1405;
		font-weight: 800;
		display: grid;
		place-items: center;
	}

	.steps span {
		color: #d7e8e2;
		font-size: 0.95rem;
	}

	.main-grid {
		display: grid;
		grid-template-columns: 1.55fr 1fr;
		gap: 1.25rem;
		margin-top: -2.6rem;
		align-items: start;
	}

	.side {
		display: grid;
		gap: 1.25rem;
	}

	.list {
		display: grid;
		gap: 0.75rem;
		max-height: 520px;
		overflow: auto;
	}

	.latest {
		margin-top: 3rem;
	}

	.head {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		gap: 1rem;
		flex-wrap: wrap;
	}

	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
		gap: 1rem;
	}

	.coverage {
		margin-top: 1.5rem;
	}

	@media (max-width: 900px) {
		.hero-grid,
		.main-grid {
			grid-template-columns: 1fr;
		}
	}
</style>
