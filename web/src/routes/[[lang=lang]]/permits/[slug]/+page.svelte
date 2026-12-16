<script lang="ts">
	import { page } from '$app/state';
	import Map from '#lib/components/Map.svelte';
	import Status from '#lib/components/Status.svelte';
	import SubscribeForm from '#lib/components/SubscribeForm.svelte';
	import {
		METERS_PER_MILE,
		daysBetween,
		formatDate,
		formatTimestamp,
		miles,
		number,
		roughCount,
		status
	} from '#lib/format.ts';
	import { prefix, translator, type Key } from '#lib/i18n.ts';
	import type { Area } from '#lib/types.ts';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const t = $derived(translator(data.lang));
	const n = $derived(data.notice);
	const plain = $derived(n.plain[data.lang] ?? n.plain.en);
	const phase = $derived(status(n, data.today));
	const left = $derived(n.comment_deadline ? daysBetween(data.today, n.comment_deadline) : null);
	const located = $derived(n.lat !== null && n.lon !== null && n.precision !== 'none');
	const precise = $derived(n.precision === 'exact' || n.precision === 'address');
	const base = $derived(`${prefix(data.lang)}/permits/${n.slug}`);
	const area: Area | null = $derived(
		precise
			? { kind: 'radius', lat: n.lat!, lon: n.lon!, radius_m: 3219, place: n.facility_name }
			: null
	);
	// "301 Riley Road, East Chicago, Indiana 46312 · Lake County" or "Patterson, St. Mary Parish, LA"
	const where = $derived(
		n.address && /\d{5}/.test(n.address)
			? [n.address, n.county_name].filter(Boolean).join(' · ')
			: [n.address, n.city, n.county_name ?? n.county, n.state].filter(Boolean).join(', ')
	);
	const sourceName: Record<string, string> = {
		frs: 'U.S. EPA Facility Registry Service',
		census: 'U.S. Census Bureau geocoder',
		nominatim: 'OpenStreetMap',
		agency: 'the agency',
		manual: 'Permitnear volunteers'
	};
	let copied = $state(false);

	async function share() {
		await navigator.clipboard.writeText(page.url.href);
		copied = true;
		setTimeout(() => (copied = false), 2000);
	}

	function leftText(days: number): string {
		if (days === 0) return t('notice.today');
		if (days === 1) return t('notice.day.left');
		return t('notice.days.left', { n: days });
	}
</script>

<svelte:head>
	<title>{plain.headline} · Permitnear</title>
	<meta name="description" content="{plain.stage} {plain.deadline ?? ''}" />
	<meta property="og:title" content={plain.headline} />
	<meta property="og:description" content="{plain.permit_name}. {plain.deadline ?? ''}" />
</svelte:head>

<article>
	<header class="top">
		<div class="wrap">
			<p class="crumbs small">
				<a href="{prefix(data.lang)}/permits">{t('nav.permits')}</a> / {n.state}
			</p>
			<div class="title-row">
				<Status status={phase} {t} />
				{#if n.ej_community}<span class="chip chip-hearing">{t('notice.ej')}</span>{/if}
			</div>
			<h1>{plain.headline}</h1>
			<p class="where">{where}</p>
		</div>
	</header>

	<div class="wrap layout">
		<div class="main stack">
			<section class="card deadline" aria-label={t('notice.due')}>
				{#if phase === 'final'}
					<p class="big">
						{#if n.decision === 'denied'}
							{t('notice.decision.denied', {
								date: n.issued_on ? formatDate(n.issued_on, data.lang) : ''
							})}
						{:else if n.decision === 'withdrawn'}
							{t('notice.decision.withdrawn')}
						{:else}
							{t('notice.decision.issued', {
								date: n.issued_on ? formatDate(n.issued_on, data.lang) : ''
							})}
						{/if}
					</p>
					{#if n.response_to_comments_url}
						<a class="btn" href={n.response_to_comments_url}>{t('notice.rtc')}</a>
					{/if}
				{:else if n.comment_deadline}
					<h2 class="label">
						{phase === 'closed' ? t('notice.closed.on', { date: '' }) : t('notice.due')}
					</h2>
					<p class="big">{formatDate(n.comment_deadline, data.lang)}</p>
					{#if left !== null && left >= 0}<p class="left">{leftText(left)}</p>{/if}
				{:else}
					<p class="big">{t('notice.no.deadline')}</p>
				{/if}
				{#if phase === 'open' || phase === 'hearing' || phase === 'tbd'}
					<div class="actions">
						<a class="btn btn-primary" href="{base}/comment">✍️ {t('notice.write')}</a>
						<a class="btn" href="{base}/comment?kind=hearing">🎤 {t('notice.hearing.ask')}</a>
						{#if n.comment_url}
							<a class="btn" href={n.comment_url} rel="noopener noreferrer" target="_blank">
								{t('notice.agency.form')} ↗
							</a>
						{/if}
					</div>
				{/if}
				{#if plain.hearing}<p class="hearing">🗓️ {plain.hearing}</p>{/if}
			</section>

			<section class="card" aria-labelledby="wants-h">
				<h2 id="wants-h">{t('notice.wants')}</h2>
				<p>{plain.stage}</p>
				<h3>{plain.permit_name}</h3>
				<p>{plain.permit_about}</p>
				{#if plain.ej}<p class="notice-box warn">{plain.ej}</p>{/if}
				<details>
					<summary>{t('notice.agency.words')}</summary>
					<p class="quote">“{n.title}”</p>
					{#if n.description}<p class="quote">{n.description}</p>{/if}
				</details>
			</section>

			<section class="card" aria-labelledby="release-h">
				<h2 id="release-h">{t('notice.release')}</h2>
				{#if plain.pollutants.length}
					<ul class="pollutants">
						{#each plain.pollutants as p (p.code)}
							<li>
								<h3>
									{p.name}
									<span class="code">{p.code === 'PM2.5' || p.code === 'PM10' ? '' : p.code}</span>
								</h3>
								<p>{p.about}</p>
								{#if p.amount}<p class="amount">{p.amount}</p>{/if}
							</li>
						{/each}
					</ul>
				{/if}
				{#if plain.pollutants_missing}<p class="notice-box warn">{plain.pollutants_missing}</p>{/if}
			</section>

			<section class="card" aria-labelledby="near-h">
				<h2 id="near-h">{t('notice.nearby')}</h2>
				{#if located}
					<Map
						label={t('notice.map.label')}
						facility={{ lon: n.lon!, lat: n.lat!, name: n.facility_name }}
						ring={precise ? METERS_PER_MILE : null}
						schools={n.schools}
						height="400px"
					/>
					{#if precise}
						<ul class="legend small" aria-hidden="true">
							<li><span class="dot facility"></span>{t('legend.facility')}</li>
							<li><span class="dot school"></span>{t('legend.school')}</li>
							<li><span class="dash"></span>{t('legend.mile')}</li>
						</ul>
					{/if}
				{/if}
				{#if n.precision === 'county'}
					<p class="notice-box warn small">
						{t('notice.location.county', { county: n.county_name ?? n.county ?? '' })}
					</p>
				{:else if !located}
					<p class="notice-box warn small">{t('notice.location.none')}</p>
				{/if}
				{#if precise}
					<h3>{t('notice.mile')}</h3>
					<p>
						{#if n.population !== null}
							👪 {t('notice.people', { n: number(roughCount(n.population), data.lang) })}
						{:else}
							<span class="muted">{t('notice.people.nodata')}</span>
						{/if}
					</p>
					<h3>{t('notice.schools')} ({n.schools.length})</h3>
					{#if n.schools.length}
						<ul class="schools">
							{#each n.schools as s (s.name + s.lat)}
								<li>
									<span>🏫 {s.name}</span><span class="muted">
										{t('notice.distance', { n: miles(s.distance_m, data.lang) })}
									</span>
								</li>
							{/each}
						</ul>
					{:else}
						<p class="muted">
							{n.schools_loaded ? t('notice.schools.none') : t('notice.schools.nodata')}
						</p>
					{/if}
					{#if n.location_source}
						<p class="small muted">
							{t('notice.location.approx', {
								source: sourceName[n.location_source] ?? n.location_source
							})}
						</p>
					{/if}
				{/if}
			</section>

			{#if plain.how_to_comment.length || n.files_location}
				<section class="card" aria-labelledby="how-h">
					<h2 id="how-h">{t('notice.how')}</h2>
					{#if plain.deadline}<p><strong>{plain.deadline}</strong></p>{/if}
					<ul>
						{#each plain.how_to_comment as line (line)}<li>{line}</li>{/each}
					</ul>
					{#if n.files_location}<p><strong>{t('notice.files')}:</strong> {n.files_location}</p>{/if}
				</section>
			{/if}

			{#if n.events.length}
				<section class="card" aria-labelledby="time-h">
					<h2 id="time-h">{t('notice.timeline')}</h2>
					<ol class="timeline">
						{#each n.events as e, i (i)}
							<li>
								<strong>{t(`event.${e.kind}` as Key)}</strong>
								{#if e.happened_on}<span class="muted">
										· {formatDate(e.happened_on, data.lang, 'short')}
									</span>{/if}
							</li>
						{/each}
						{#if n.comment_deadline && phase !== 'final'}
							<li class:future={phase !== 'closed'}>
								<strong>{t('event.deadline')}</strong>
								<span class="muted"> · {formatDate(n.comment_deadline, data.lang, 'short')}</span>
							</li>
						{/if}
						{#if phase !== 'final'}
							<li class="future">
								<strong>{t('event.final')}</strong> <span class="muted">· …</span>
							</li>
						{/if}
					</ol>
				</section>
			{/if}
		</div>

		<aside class="side stack">
			<section class="card facts">
				<dl>
					<dt>{t('notice.facility')}</dt>
					<dd>{n.facility_name}</dd>
					{#if where}<dt>{t('notice.address')}</dt>
						<dd>{where}</dd>{/if}
					{#if n.location_note && n.location_note !== n.address}<dd class="small muted">
							{n.location_note}
						</dd>{/if}
					{#if n.permit_number}<dt>{t('notice.permit.number')}</dt>
						<dd>{n.permit_number}</dd>{/if}
					<dt>{t('notice.agency')}</dt>
					<dd>{n.agency}</dd>
					{#if n.contact_name || n.contact_phone || n.contact_email}
						<dt>{t('notice.contact')}</dt>
						<dd>
							{#if n.contact_name}{n.contact_name}<br />{/if}
							{#if n.contact_phone}<a href="tel:{n.contact_phone.replace(/[^\d+]/g, '')}">
									{n.contact_phone}
								</a><br />{/if}
							{#if n.contact_email}<a href="mailto:{n.contact_email}">{n.contact_email}</a>{/if}
						</dd>
					{/if}
				</dl>
				<p class="small">
					<a href={n.source_url} rel="noopener noreferrer" target="_blank">
						{t('notice.source')} ↗
					</a>
				</p>
				{#if n.documents.length}
					<h3>{t('notice.documents')}</h3>
					<ul class="docs small">
						{#each n.documents as d (d.url)}
							<li><a href={d.url} rel="noopener noreferrer" target="_blank">{d.title} ↗</a></li>
						{/each}
					</ul>
				{/if}
				<p class="small muted">
					{t('notice.checked', { date: formatTimestamp(n.last_seen_at, data.lang) })}
				</p>
				<button class="btn btn-small" type="button" onclick={share}>
					🔗 {copied ? t('notice.copied') : t('notice.share')}
				</button>
			</section>
			{#if area}
				<SubscribeForm lang={data.lang} {t} {area} countyFips={null} result={form} />
			{/if}
		</aside>
	</div>
</article>

<style>
	.top {
		background: var(--card);
		border-bottom: 1px solid var(--line);
		padding: 1.6rem 0 1.4rem;
	}

	.crumbs {
		margin: 0 0 0.6rem;
	}

	.title-row {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
		margin-bottom: 0.6rem;
	}

	h1 {
		font-size: clamp(1.7rem, 3.6vw, 2.5rem);
		max-width: 28ch;
	}

	.where {
		color: var(--muted);
		margin: 0;
		font-size: 1.05rem;
	}

	.layout {
		display: grid;
		grid-template-columns: minmax(0, 1.7fr) minmax(280px, 1fr);
		gap: 1.25rem;
		margin-top: 1.25rem;
		align-items: start;
	}

	.deadline {
		border-left: 6px solid #f2b33d;
	}

	.deadline .label {
		margin: 0;
		font-weight: 700;
		color: var(--muted);
		text-transform: uppercase;
		font-size: 0.85rem;
		letter-spacing: 0.04em;
	}

	.deadline .big {
		font-size: 1.6rem;
		font-weight: 800;
		margin: 0.1rem 0;
		line-height: 1.25;
	}

	.deadline .left {
		color: #7a4a00;
		font-weight: 700;
		margin: 0 0 1rem;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
	}

	.hearing {
		margin: 1rem 0 0;
	}

	.quote {
		font-style: italic;
		color: var(--muted);
	}

	details summary {
		cursor: pointer;
		font-weight: 650;
		color: var(--brand);
	}

	.pollutants {
		list-style: none;
		padding: 0;
		margin: 0 0 1rem;
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
		gap: 0.75rem;
	}

	.pollutants li {
		border: 1px solid var(--line);
		border-radius: 12px;
		padding: 0.85rem 1rem;
		background: #fbfaf6;
	}

	.pollutants h3 {
		margin: 0 0 0.3rem;
	}

	.pollutants p {
		margin: 0;
		font-size: 0.95rem;
	}

	.code {
		font-size: 0.8rem;
		color: var(--faint);
		font-weight: 600;
	}

	.amount {
		margin-top: 0.5rem !important;
		font-weight: 700;
	}

	.legend {
		display: flex;
		gap: 1.2rem;
		list-style: none;
		padding: 0;
		margin: 0.6rem 0 1rem;
		color: var(--muted);
	}

	.legend li {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.dot {
		width: 12px;
		height: 12px;
		border-radius: 50%;
		border: 2px solid #fff;
		box-shadow: 0 0 0 1px #9aa;
	}

	.dot.facility {
		background: #a3261c;
	}

	.dot.school {
		background: #2856c4;
	}

	.dash {
		width: 22px;
		border-top: 3px dashed #a3261c;
	}

	.schools {
		list-style: none;
		padding: 0;
		margin: 0 0 1rem;
		display: grid;
		gap: 0.35rem;
	}

	.schools li {
		display: flex;
		justify-content: space-between;
		gap: 1rem;
		border-bottom: 1px dashed var(--line);
		padding-bottom: 0.35rem;
	}

	.timeline {
		list-style: none;
		padding: 0;
		margin: 0;
		border-left: 3px solid var(--brand);
	}

	.timeline li {
		position: relative;
		padding: 0 0 0.9rem 1.1rem;
	}

	.timeline li::before {
		content: '';
		position: absolute;
		left: -8px;
		top: 0.35rem;
		width: 13px;
		height: 13px;
		border-radius: 50%;
		background: var(--brand);
	}

	.timeline li.future::before {
		background: #fff;
		border: 3px solid var(--brand);
	}

	.facts dl {
		margin: 0 0 1rem;
	}

	.facts dt {
		font-size: 0.8rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--faint);
		margin-top: 0.75rem;
	}

	.facts dd {
		margin: 0.1rem 0 0;
	}

	.docs {
		padding-left: 1.1rem;
	}

	@media (max-width: 900px) {
		.layout {
			grid-template-columns: 1fr;
		}
	}
</style>
