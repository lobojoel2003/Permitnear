<script lang="ts">
	import { formatTimestamp } from '#lib/format.ts';
	import { translator } from '#lib/i18n.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const t = $derived(translator(data.lang));
	const es = $derived(data.lang === 'es');
	const STATE_NAMES: Record<string, string> = { CO: 'Colorado', IN: 'Indiana', LA: 'Louisiana' };
</script>

<svelte:head>
	<title>{t('about.title')} · Permitnear</title>
	<meta name="description" content={t('site.description')} />
</svelte:head>

<div class="narrow page stack">
	<h1>{t('about.title')}</h1>

	{#if es}
		<p class="lead">
			Las fábricas, refinerías y plantas necesitan permisos de aire. Las agencias estatales publican
			cada borrador para comentarios del público, casi siempre por 30 días. Pero los avisos están en
			páginas dispersas, usan siglas como NOX y VOC, y rara vez llegan a los vecinos antes de que se
			venza el plazo.
		</p>
		<h2>Por qué importa</h2>
		<p>
			Una revisión de la Union of Concerned Scientists (octubre de 2026) calificó 87 avisos de
			permisos Título V de 35 estados: 11 sacaron D o E en facilidad de lectura y solo uno sacó A.
			Solo seis agencias traducían sus avisos con facilidad, y apenas 41 de los 87 avisos daban un
			correo y un teléfono de contacto.
		</p>
		<h2>Cómo funciona</h2>
		<ol>
			<li>Un programa revisa los sitios de las agencias estatales cada pocas horas.</li>
			<li>Ubica cada instalación en el mapa con datos de la EPA y de la Oficina del Censo.</li>
			<li>Escribe un resumen sencillo en inglés y en español a partir de los datos del aviso.</li>
			<li>
				Avisa por correo o mensaje de texto a quienes vigilan esa zona, y recuerda la fecha límite.
			</li>
		</ol>
		<h2>Lo que debe saber</h2>
		<ul>
			<li>
				Permitnear no es un sitio del gobierno. El aviso oficial de la agencia es el que vale.
			</li>
			<li>
				Algunas agencias no publican la dirección; en esos casos lo decimos y mostramos el condado.
			</li>
			<li>Los resúmenes salen de plantillas revisadas, no de traducción automática.</li>
		</ul>
	{:else}
		<p class="lead">
			Factories, refineries and plants need air permits. State agencies post each draft permit for
			public comment, usually for 30 days. But the notices sit on scattered agency pages, use
			abbreviations like NOX and VOC, and rarely reach the people next door before the deadline.
		</p>
		<h2>Why it matters</h2>
		<p>
			An October 2026 <a
				href="https://www.ucs.org/about/news/air-permitting-agencies-falling-short-public-participation"
			>
				Union of Concerned Scientists review
			</a>
			scored 87 Title V permit notices from 35 states: 11 scored D or E for readability and only one scored
			A. Only six agencies readily translated notices, and only 41 of the 87 notices listed a contact
			email and phone number. In Houston, a permit-alert site turned
			<a href="https://insideclimatenews.org/news/15092022/houston-air-pollution/">
				“a week of research into 15 minutes”
			</a>. Permitnear is an open-source take on that idea for every state.
		</p>
		<h2>How it works</h2>
		<ol>
			<li>A scraper for each state checks the agency's notice pages every few hours.</li>
			<li>
				It places each facility on the map using EPA's Facility Registry and the Census geocoder.
			</li>
			<li>It writes a plain summary in English and Spanish from the notice's own data.</li>
			<li>It emails or texts everyone watching that area, and reminds them before the deadline.</li>
		</ol>
		<h2>Good to know</h2>
		<ul>
			<li>Permitnear is not a government website. The agency's own notice is the official one.</li>
			<li>Some agencies give no address; when that happens we say so and show the county.</li>
			<li>Summaries come from reviewed templates, not machine translation.</li>
		</ul>
	{/if}

	<h2>{t('home.coverage')}</h2>
	<table>
		<thead>
			<tr>
				<th>{t('list.state')}</th><th>{t('notice.agency')}</th><th>{t('status.open')}</th><th>✓</th>
			</tr>
		</thead>
		<tbody>
			{#each data.states as s (s.state)}
				<tr>
					<td>{STATE_NAMES[s.state] ?? s.state}</td>
					<td>{s.agency}</td>
					<td>{s.open}</td>
					<td class="small muted">{s.last_ok ? formatTimestamp(s.last_ok, data.lang) : '—'}</td>
				</tr>
			{/each}
		</tbody>
	</table>
	<p class="small muted">{t('home.coverage.more')}</p>

	<h2>{es ? 'Código abierto' : 'Open source'}</h2>
	<p>
		{#if es}
			Los recolectores de datos están bajo la licencia Apache 2.0 y el sitio web bajo AGPL-3.0.
			Cualquier grupo puede usarlo, mejorarlo o agregar su estado.
		{:else}
			The scrapers are Apache 2.0 and the website is AGPL-3.0. Any group can run it, improve it or
			add their state.
		{/if}
		<a href={data.repo}>{t('footer.source')}</a>.
	</p>
	<p class="small muted">
		{es ? 'API pública' : 'Public API'}: <a href="/api/notices">/api/notices</a> (GeoJSON).
	</p>
</div>

<style>
	.page {
		padding: 2rem 0;
	}

	.lead {
		font-size: 1.15rem;
	}

	table {
		width: 100%;
		border-collapse: collapse;
		background: var(--card);
		border-radius: 12px;
		overflow: hidden;
		border: 1px solid var(--line);
	}

	th,
	td {
		text-align: left;
		padding: 0.6rem 0.8rem;
		border-bottom: 1px solid var(--line);
	}

	th {
		background: #f0efe8;
		font-size: 0.85rem;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}
</style>
