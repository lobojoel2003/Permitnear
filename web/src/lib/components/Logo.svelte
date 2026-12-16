<script lang="ts">
	let { size = 34 }: { size?: number } = $props();
</script>

<svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
	<rect width="64" height="64" rx="14" fill="#0f4c45" />
	<path d="M32 52s14-13.6 14-25a14 14 0 1 0-28 0c0 11.4 14 25 14 25z" fill="#f7f6f1" />
	<path
		d="M24 24c2.7-2.2 5.3-2.2 8 0s5.3 2.2 8 0M24 30.5c2.7-2.2 5.3-2.2 8 0s5.3 2.2 8 0"
		fill="none"
		stroke="#0f4c45"
		stroke-width="3"
		stroke-linecap="round"
	/>
</svg>
