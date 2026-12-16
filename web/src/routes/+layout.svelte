<script lang="ts">
	import '../app.css';
	import { page } from '$app/state';
	import Logo from '#lib/components/Logo.svelte';
	import { prefix, switchPath, translator } from '#lib/i18n.ts';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();
	const t = $derived(translator(data.lang));
	const other = $derived(data.lang === 'en' ? 'es' : 'en');
	const home = $derived(prefix(data.lang) || '/');
</script>

<svelte:head>
	<link
		rel="alternate"
		hreflang="en"
		href={page.url.origin + switchPath(page.url.pathname, 'en')}
	/>
	<link
		rel="alternate"
		hreflang="es"
		href={page.url.origin + switchPath(page.url.pathname, 'es')}
	/>
	<meta property="og:site_name" content="Permitnear" />
</svelte:head>

<a class="skip" href="#main">{t('nav.skip')}</a>

<header class="site">
	<div class="wrap bar">
		<a class="brand" href={home} aria-label="Permitnear">
			<Logo />
			<span>Permitnear</span>
		</a>
		<nav aria-label="Main">
			<a href="{prefix(data.lang)}/permits">{t('nav.permits')}</a>
			<a href="{prefix(data.lang)}/about">{t('nav.about')}</a>
			<a
				class="lang"
				href={switchPath(page.url.pathname, other) + page.url.search}
				hreflang={other}
				lang={other}
				aria-label={t('lang.switch.label')}
				data-sveltekit-reload
			>
				{t('lang.switch')}
			</a>
		</nav>
	</div>
</header>

<main id="main">
	{@render children()}
</main>

<footer class="site">
	<div class="wrap">
		<p>{t('footer.made')}</p>
		<p class="small">{t('footer.data')}</p>
		<p class="small">
			<a href={data.repo}>{t('footer.source')}</a> · AGPL-3.0 ·
			<span class="version">
				v{data.version}{data.build !== 'dev' ? ` (build ${data.build})` : ''}
			</span>
		</p>
	</div>
</footer>

<style>
	.skip {
		position: absolute;
		left: -999px;
		top: 0.5rem;
		background: #fff;
		padding: 0.5rem 1rem;
		border-radius: 8px;
		z-index: 10;
	}

	.skip:focus {
		left: 0.5rem;
	}

	header.site {
		background: var(--card);
		border-bottom: 1px solid var(--line);
		position: sticky;
		top: 0;
		z-index: 5;
	}

	.bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		min-height: 64px;
	}

	.brand {
		flex: none;
		display: inline-flex;
		align-items: center;
		gap: 0.55rem;
		font-weight: 800;
		font-size: 1.2rem;
		color: var(--ink);
		text-decoration: none;
		letter-spacing: -0.01em;
	}

	nav {
		display: flex;
		gap: 1.1rem;
		align-items: center;
		flex-wrap: wrap;
		justify-content: flex-end;
	}

	nav a {
		color: var(--ink);
		font-weight: 600;
		text-decoration: none;
		white-space: nowrap;
	}

	nav a:hover {
		color: var(--brand);
		text-decoration: underline;
	}

	nav .lang {
		border: 1.5px solid var(--brand);
		color: var(--brand);
		border-radius: 999px;
		padding: 0.25rem 0.8rem;
	}

	main {
		min-height: 70vh;
	}

	@media (max-width: 560px) {
		.bar {
			min-height: 56px;
			gap: 0.6rem;
		}

		.brand span {
			font-size: 1.05rem;
		}

		nav {
			gap: 0.7rem;
			font-size: 0.92rem;
			flex-wrap: nowrap;
		}

		nav .lang {
			padding: 0.2rem 0.6rem;
		}
	}

	@media (max-width: 440px) {
		/* the logo alone carries the name (it has an aria-label) */
		.brand span {
			display: none;
		}
	}

	footer.site {
		margin-top: 4rem;
		padding: 2rem 0 3rem;
		border-top: 1px solid var(--line);
		color: var(--muted);
		background: #f0efe8;
	}

	footer p {
		max-width: 70ch;
	}

	.version {
		font-variant-numeric: tabular-nums;
	}
</style>
