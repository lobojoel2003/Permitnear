<script lang="ts">
	import Map from './Map.svelte';
	import type { Lang, Translate } from '#lib/i18n.ts';
	import { prefix } from '#lib/i18n.ts';
	import type { Area, NoticeSummary } from '#lib/types.ts';

	interface Props {
		lang: Lang;
		t: Translate;
		area?: Area | null;
		notices?: NoticeSummary[];
		countyFips?: string | null;
	}

	let {
		lang,
		t,
		area = $bindable(null),
		notices = $bindable([]),
		countyFips = $bindable(null)
	}: Props = $props();

	const RADII = [
		{ miles: 0.5, meters: 805 },
		{ miles: 1, meters: 1609 },
		{ miles: 2, meters: 3219 },
		{ miles: 3, meters: 4828 },
		{ miles: 5, meters: 8047 }
	];

	let query = $state('');
	let radius = $state(1609);
	let place: { lat: number; lon: number; label: string } | null = $state(null);
	let searching = $state(false);
	let message = $state('');
	let drawing = $state(false);
	let draftPoints = $state(0);
	let map: { finish(): void; undo(): void; clear(): void } | undefined = $state();
	let loading = $state(false);

	async function find(event: SubmitEvent) {
		event.preventDefault();
		if (query.trim().length < 5) return;
		searching = true;
		message = '';
		try {
			const response = await fetch(`/api/geocode?q=${encodeURIComponent(query)}`);
			if (!response.ok) {
				message = t('area.notfound');
				return;
			}
			const found = (await response.json()) as {
				lat: number;
				lon: number;
				label: string;
				county_fips: string | null;
			};
			place = found;
			countyFips = found.county_fips;
			drawing = false;
			setRadius(radius);
		} catch {
			message = t('area.notfound');
		} finally {
			searching = false;
		}
	}

	function setRadius(meters: number) {
		radius = meters;
		if (place) {
			area = {
				kind: 'radius',
				lat: place.lat,
				lon: place.lon,
				radius_m: meters,
				place: place.label
			};
			void refresh();
		}
	}

	function startDrawing() {
		drawing = true;
		area = null;
		notices = [];
		countyFips = null;
		map?.clear();
	}

	function drawn(ring: [number, number][]) {
		drawing = false;
		area = { kind: 'polygon', ring };
		void refresh();
	}

	async function refresh() {
		if (!area) return;
		loading = true;
		try {
			const response = await fetch('/api/area', {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ area })
			});
			notices = response.ok
				? ((await response.json()) as { notices: NoticeSummary[] }).notices
				: [];
		} finally {
			loading = false;
		}
	}

	const radiusMiles = $derived(RADII.find((r) => r.meters === radius)?.miles ?? 1);
</script>

<div class="picker">
	<form class="search" onsubmit={find} role="search">
		<div class="field grow">
			<label for="address">{t('area.address')}</label>
			<input
				id="address"
				type="search"
				autocomplete="street-address"
				placeholder={t('area.address.placeholder')}
				bind:value={query}
			/>
		</div>
		<button class="btn btn-primary" type="submit" disabled={searching}>
			{searching ? t('area.finding') : t('area.find')}
		</button>
	</form>
	{#if message}<p class="notice-box warn small" role="alert">{message}</p>{/if}

	<div class="controls">
		<fieldset>
			<legend class="visually-hidden">{t('area.radius')}</legend>
			<div class="segmented" role="radiogroup" aria-label={t('area.radius')}>
				{#each RADII as r (r.meters)}
					<label>
						<input
							type="radio"
							name="radius"
							value={r.meters}
							checked={radius === r.meters && area?.kind !== 'polygon'}
							onchange={() => setRadius(r.meters)}
						/>
						<span>{t('area.miles', { n: r.miles })}</span>
					</label>
				{/each}
			</div>
		</fieldset>
		<span class="muted">{t('area.or')}</span>
		<button class="btn btn-small" type="button" onclick={startDrawing} aria-pressed={drawing}>
			✏️ {t('area.draw')}
		</button>
	</div>

	{#if drawing}
		<div class="notice-box small draw" aria-live="polite">
			<span>{t('area.draw.help')}</span>
			<span class="draw-actions">
				<button
					class="btn btn-small"
					type="button"
					onclick={() => map?.undo()}
					disabled={!draftPoints}
				>
					{t('area.draw.undo')}
				</button>
				<button
					class="btn btn-small"
					type="button"
					onclick={() => map?.clear()}
					disabled={!draftPoints}
				>
					{t('area.draw.clear')}
				</button>
				<button
					class="btn btn-small btn-primary"
					type="button"
					onclick={() => map?.finish()}
					disabled={draftPoints < 3}
				>
					{t('area.draw.finish')}
				</button>
			</span>
		</div>
	{/if}

	<Map
		bind:this={map}
		label={t('area.map')}
		{area}
		{notices}
		{drawing}
		noticeHref={(slug) => `${prefix(lang)}/permits/${slug}`}
		onDrawn={drawn}
		onDrawingChange={(n: number) => {
			draftPoints = n;
		}}
		height="440px"
	/>

	{#if area}
		<p class="selected small" aria-live="polite">
			{t('area.selected', {
				area:
					area.kind === 'polygon'
						? t('area.drawn').toLowerCase()
						: t('area.radius.label', { n: radiusMiles, place: place?.label ?? '' })
			})}
			{#if loading}…{/if}
		</p>
	{/if}
</div>

<style>
	.picker {
		display: grid;
		gap: 0.85rem;
	}

	.search {
		display: flex;
		gap: 0.6rem;
		align-items: flex-end;
	}

	.grow {
		flex: 1;
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		gap: 0.75rem;
		align-items: center;
	}

	.draw {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 0.6rem;
		align-items: center;
	}

	.draw-actions {
		display: flex;
		gap: 0.4rem;
	}

	.selected {
		margin: 0;
		color: var(--muted);
		font-weight: 600;
	}

	@media (max-width: 560px) {
		.search {
			flex-direction: column;
			align-items: stretch;
		}
	}
</style>
