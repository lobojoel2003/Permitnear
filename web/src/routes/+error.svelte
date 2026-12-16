<script lang="ts">
	import { page } from '$app/state';
	import { translator } from '#lib/i18n.ts';

	const lang = $derived(page.url.pathname.startsWith('/es') ? 'es' : 'en');
	const t = $derived(translator(lang));
</script>

<svelte:head><title>{t('error.title')} · Permitnear</title></svelte:head>

<div class="narrow" style="padding: 4rem 0">
	<h1>{page.status === 404 ? t('error.notfound') : t('error.title')}</h1>
	<p class="muted">{page.error?.message}</p>
	<p><a class="btn btn-primary" href={lang === 'es' ? '/es' : '/'}>{t('error.home')}</a></p>
</div>
