<script lang="ts">
	import Status from './Status.svelte';
	import { daysBetween, formatDate, miles, status } from '#lib/format.ts';
	import { prefix, type Lang, type Translate } from '#lib/i18n.ts';
	import type { NoticeSummary } from '#lib/types.ts';

	let {
		notice,
		lang,
		t,
		today
	}: { notice: NoticeSummary; lang: Lang; t: Translate; today: string } = $props();

	const plain = $derived(notice.plain[lang] ?? notice.plain.en);
	const phase = $derived(status(notice, today));
	const left = $derived(
		notice.comment_deadline ? daysBetween(today, notice.comment_deadline) : null
	);
	const place = $derived([notice.city, notice.county, notice.state].filter(Boolean).join(', '));
</script>

<article class="notice">
	<div class="top">
		<Status status={phase} {t} />
		{#if notice.distance_m !== null}
			<span class="dist">{t('notice.distance', { n: miles(notice.distance_m, lang) })}</span>
		{/if}
	</div>
	<h3><a href="{prefix(lang)}/permits/{notice.slug}">{plain.headline}</a></h3>
	<p class="muted small">{place}</p>
	{#if notice.comment_deadline && (phase === 'open' || phase === 'hearing')}
		<p class="due">
			<strong>{t('notice.due')}:</strong>
			{formatDate(notice.comment_deadline, lang, 'short')}
			{#if left !== null && left >= 0}
				<span class="left">
					· {left === 0
						? t('notice.today')
						: left === 1
							? t('notice.day.left')
							: t('notice.days.left', { n: left })}
				</span>
			{/if}
		</p>
	{/if}
	<p class="small muted kind">{plain.permit_name}</p>
</article>

<style>
	.notice {
		background: var(--card);
		border: 1px solid var(--line);
		border-radius: var(--radius);
		padding: 1rem 1.15rem;
		display: grid;
		gap: 0.3rem;
		box-shadow: var(--shadow);
	}

	.top {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.5rem;
	}

	.dist {
		font-weight: 700;
		color: var(--muted);
		font-size: 0.9rem;
	}

	h3 {
		margin: 0.2rem 0 0;
		font-size: 1.06rem;
	}

	h3 a {
		color: var(--ink);
		text-decoration: none;
	}

	h3 a:hover {
		text-decoration: underline;
		color: var(--brand);
	}

	p {
		margin: 0;
	}

	.due {
		font-size: 0.95rem;
	}

	.left {
		color: #7a4a00;
		font-weight: 650;
	}

	.kind {
		margin-top: 0.2rem;
	}
</style>
