<script lang="ts">
	import '$lib/styles/tendercare.css';
	import favicon from '$lib/assets/favicon.svg';
	import { onMount } from 'svelte';
	import { startOfficeSync } from '$lib/localState';

	let { children } = $props();

	// A box being typed in: never reload under it.
	const typing = () => {
		const el = document.activeElement;
		return !!el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT');
	};

	onMount(() => {
		startOfficeSync();
		if (!('serviceWorker' in navigator)) return;
		const hadController = !!navigator.serviceWorker.controller;
		// A new version took over: move this page onto it as soon as nobody is typing.
		navigator.serviceWorker.addEventListener('controllerchange', () => {
			if (!hadController) return; // first install, already on the newest files
			const go = () => {
				if (typing()) return false;
				location.reload();
				return true;
			};
			if (go()) return;
			document.addEventListener('focusout', () => setTimeout(go, 300));
			document.addEventListener('visibilitychange', () => document.visibilityState === 'hidden' && go());
		});
		navigator.serviceWorker
			.register('/service-worker.js')
			.then((reg) => {
				reg.waiting?.postMessage('SKIP_WAITING'); // an update stuck from the older rule
				const look = () => void reg.update().catch(() => {});
				document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && look());
				window.addEventListener('online', look);
				setInterval(look, 10 * 60 * 1000);
			})
			.catch(() => {
				// Registration failing (e.g. unsupported browser) shouldn't
				// break the app -- it just means no offline app-shell caching.
			});
	});
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
	<link rel="manifest" href="/manifest.json" />
	<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png" />
	<meta name="theme-color" content="#3A1A5C" />
</svelte:head>

{@render children()}
