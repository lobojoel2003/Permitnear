<script lang="ts">
	import { untrack } from 'svelte';
	import { formatDate } from '#lib/format.ts';
	import { prefix, translator, type Key, type Lang } from '#lib/i18n.ts';
	import {
		buildLetter,
		mailto,
		type Concern,
		type Connection,
		type LetterKind
	} from '#lib/letter.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const t = $derived(translator(data.lang));
	const n = $derived(data.notice);

	let kind: LetterKind = $state('comment');
	let letterLang: Lang = $state('en');
	let name = $state('');
	let address = $state('');
	let email = $state('');
	let phone = $state('');
	let org = $state('');
	let connections: Connection[] = $state(['live']);
	let concerns: Concern[] = $state(['health', 'children', 'cumulative']);
	let pollutants: string[] = $state([]);
	let story = $state('');
	let copied = $state(false);

	// Start from the notice: its pollutants, and ask for amounts when the notice lists none.
	$effect.pre(() => {
		const notice = data.notice;
		const requested = data.kind as LetterKind;
		untrack(() => {
			kind = requested;
			pollutants = notice.pollutants.map((p) => p.code);
			const noAmounts = !notice.pollutants.some((p) => p.tons_per_year !== null);
			concerns = noAmounts
				? ['health', 'children', 'cumulative', 'amounts']
				: ['health', 'children', 'cumulative'];
		});
	});

	const CONNECTIONS: Connection[] = ['live', 'school', 'work', 'group'];
	const CONCERNS: Concern[] = [
		'health',
		'children',
		'cumulative',
		'amounts',
		'monitoring',
		'translation',
		'extension'
	];
	const CONCERN_KEYS: Record<Concern, Key> = {
		health: 'letter.c.health',
		children: 'letter.c.children',
		cumulative: 'letter.c.cumulative',
		amounts: 'letter.c.amounts',
		monitoring: 'letter.c.monitoring',
		translation: 'letter.c.translation',
		extension: 'letter.c.extension'
	};

	const names = $derived(
		Object.fromEntries(n.plain[letterLang].pollutants.map((p) => [p.code, p.name])) as Record<
			string,
			string
		>
	);

	const letter = $derived(
		buildLetter({
			kind,
			lang: letterLang,
			date: data.today,
			notice: {
				agency: n.agency,
				facility_name: n.facility_name,
				title: n.title,
				permit_number: n.permit_number,
				comment_address: n.comment_address,
				schools_within_mile: n.schools_loaded ? n.schools.length : null,
				pollutant_names: names
			},
			name,
			address,
			email,
			phone,
			org,
			connections,
			concerns,
			pollutants,
			story
		})
	);

	async function copy() {
		await navigator.clipboard.writeText(`${letter.subject}\n\n${letter.body}`);
		copied = true;
		setTimeout(() => (copied = false), 2000);
	}

	function download() {
		const blob = new Blob([`${letter.subject}\n\n${letter.body}`], {
			type: 'text/plain;charset=utf-8'
		});
		const link = document.createElement('a');
		link.href = URL.createObjectURL(blob);
		link.download = `${n.slug}-${kind}.txt`;
		link.click();
		URL.revokeObjectURL(link.href);
	}
</script>

<svelte:head>
	<title>{t('letter.title')} · {n.facility_name} · Permitnear</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="wrap page">
	<p class="small"><a href="{prefix(data.lang)}/permits/{n.slug}">← {t('letter.back')}</a></p>
	<h1>{t('letter.title')}</h1>
	<p class="lead muted">{t('letter.lead')}</p>

	<div class="layout">
		<form class="card stack" onsubmit={(e) => e.preventDefault()}>
			<fieldset>
				<legend>{t('letter.kind')}</legend>
				<div class="segmented">
					<label>
						<input type="radio" bind:group={kind} value="comment" /><span>
							{t('letter.kind.comment')}
						</span>
					</label>
					<label>
						<input type="radio" bind:group={kind} value="hearing" /><span>
							{t('letter.kind.hearing')}
						</span>
					</label>
				</div>
			</fieldset>

			<fieldset>
				<legend>{t('letter.you')}</legend>
				<div class="field">
					<label for="name">{t('letter.name')}</label><input
						id="name"
						autocomplete="name"
						bind:value={name}
					/>
				</div>
				<div class="field">
					<label for="addr">
						{t('letter.address')} <span class="hint">{t('letter.address.help')}</span>
					</label>
					<input id="addr" autocomplete="street-address" bind:value={address} />
				</div>
				<div class="two">
					<div class="field">
						<label for="em">{t('letter.email')}</label><input
							id="em"
							type="email"
							autocomplete="email"
							bind:value={email}
						/>
					</div>
					<div class="field">
						<label for="ph">{t('letter.phone')}</label><input
							id="ph"
							type="tel"
							autocomplete="tel"
							bind:value={phone}
						/>
					</div>
				</div>
				<div class="field">
					<label for="org">{t('letter.org')}</label><input
						id="org"
						autocomplete="organization"
						bind:value={org}
					/>
				</div>
			</fieldset>

			<fieldset>
				<legend>{t('letter.connection')}</legend>
				{#each CONNECTIONS as c (c)}
					<label class="check">
						<input type="checkbox" bind:group={connections} value={c} /><span>
							{t(`letter.conn.${c}` as Key)}
						</span>
					</label>
				{/each}
			</fieldset>

			<fieldset>
				<legend>{t('letter.concerns')}</legend>
				{#each CONCERNS as c (c)}
					<label class="check">
						<input type="checkbox" bind:group={concerns} value={c} /><span>
							{t(CONCERN_KEYS[c])}
						</span>
					</label>
				{/each}
			</fieldset>

			{#if n.plain[data.lang].pollutants.length}
				<fieldset>
					<legend>{t('letter.c.pollutants')}</legend>
					{#each n.plain[data.lang].pollutants as p (p.code)}
						<label class="check">
							<input type="checkbox" bind:group={pollutants} value={p.code} /><span>{p.name}</span>
						</label>
					{/each}
				</fieldset>
			{/if}

			<div class="field">
				<label for="story">
					{t('letter.story')} <span class="hint">{t('letter.story.help')}</span>
				</label>
				<textarea id="story" bind:value={story} maxlength="3000"></textarea>
			</div>

			<div class="field">
				<label for="ll">{t('letter.lang')} <span class="hint">{t('letter.lang.help')}</span></label>
				<select id="ll" bind:value={letterLang}>
					<option value="en">English</option>
					<option value="es">Español</option>
				</select>
			</div>
		</form>

		<section class="preview card" aria-labelledby="preview-h">
			<h2 id="preview-h">{t('letter.preview')}</h2>
			<p class="subject"><strong>{letter.subject}</strong></p>
			<pre aria-live="polite">{letter.body}</pre>
			<div class="actions">
				<button class="btn btn-primary" type="button" onclick={copy}>
					📋 {copied ? t('letter.copied') : t('letter.copy')}
				</button>
				<button class="btn" type="button" onclick={download}>⬇️ {t('letter.download')}</button>
				{#if n.comment_email}
					<a class="btn" href={mailto(n.comment_email, letter)}>✉️ {t('letter.email.open')}</a>
				{/if}
			</div>
			<div class="send small">
				{#if n.comment_email}
					<p>
						<strong>{t('letter.send.to')}:</strong>
						<a href="mailto:{n.comment_email}">{n.comment_email}</a>
						{#if n.comment_deadline}{t('letter.send.by', {
								date: formatDate(n.comment_deadline, data.lang)
							})}{/if}
					</p>
				{/if}
				{#if n.comment_url}
					<p>
						<a href={n.comment_url} rel="noopener noreferrer" target="_blank">
							{n.comment_email ? t('letter.send.online') : t('notice.agency.form')} ↗
						</a>
					</p>
				{/if}
				{#if n.comment_address}<p class="muted">{n.comment_address}</p>{/if}
			</div>
			<p class="small muted">🔒 {t('letter.privacy')}</p>
		</section>
	</div>
</div>

<style>
	.page {
		padding-top: 1.5rem;
	}

	.lead {
		max-width: 70ch;
	}

	.layout {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr);
		gap: 1.25rem;
		align-items: start;
	}

	.two {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.8rem;
	}

	.preview {
		position: sticky;
		top: 80px;
	}

	.subject {
		margin-bottom: 0.5rem;
	}

	pre {
		white-space: pre-wrap;
		font: 0.95rem/1.55 var(--font);
		background: #fbfaf6;
		border: 1px solid var(--line);
		border-radius: 10px;
		padding: 1rem 1.1rem;
		max-height: 60vh;
		overflow: auto;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin: 1rem 0;
	}

	.send p {
		margin: 0 0 0.4rem;
	}

	@media (max-width: 900px) {
		.layout,
		.two {
			grid-template-columns: 1fr;
		}

		.preview {
			position: static;
		}
	}
</style>
