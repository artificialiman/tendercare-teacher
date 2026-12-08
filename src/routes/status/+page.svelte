<script lang="ts">
	import { termStatus, type SubjectState } from '$lib/scores';
	import { currentTerm } from '$lib/teacherData';
	import { officeRev, officeSync } from '$lib/localState';

	// Read-only for every teacher. Two parts, both offline:
	//  1. the office's charts (static/office/status/*.png, fetched fresh when online, made by scripts/scores/analytics_pngs.py)
	//  2. a plain list worked out on this device from the scores in the app.

	// Recomputed whenever a newer office release reaches this device.
	const status = $derived.by(() => {
		void $officeRev;
		return termStatus(currentTerm.id);
	});
	const charts = [
		{ src: '/office/status/0_at_a_glance.png', alt: 'Results status at a glance' },
		{ src: '/office/status/1_completion_by_class.png', alt: 'How far each class arm has got' },
		{ src: '/office/status/2_status_matrix.png', alt: 'Which subjects are in, class arm by class arm' },
		{ src: '/office/status/3_subject_averages.png', alt: 'Average result per subject' },
		{ src: '/office/status/4_subject_summary.png', alt: 'Average, highest and lowest result per subject' },
		{ src: '/office/status/5_best_per_arm.png', alt: 'Best students per class arm' },
		{ src: '/office/status/6_best_per_class.png', alt: 'Best students per class' },
		{ src: '/office/status/7_best_per_department.png', alt: 'Best students per department' },
		{ src: '/office/status/8_best_per_subject.png', alt: 'Best students per subject' }
	];
	const WORD: Record<SubjectState, string> = {
		complete: 'Complete (67%+ of students on the sheet)',
		'exam-partial': 'Exams partly in',
		'ca-only': 'CA in, exam to come',
		none: 'Not in yet'
	};
	const group = (c: ReturnType<typeof termStatus>[number], st: SubjectState) => c.subjects.filter((s) => s.state === st);
</script>

<svelte:head>
	<title>Result Completion Status · Tendercare Teacher</title>
</svelte:head>

<main class="page">
	<a class="back" href="/">&larr; Dashboard</a>
	<h1>Result Completion Status</h1>
	<p class="sub">
		{currentTerm.academic_year} · Term {currentTerm.term_number} · read-only. Scores the office entered from the paper
		record sheets cannot be changed in Score Entry; to correct one, tell the office.
		{$officeSync.ok ? 'Up to date with the office.' : $officeSync.ok === false ? 'Offline: showing the last update received.' : 'Checking for office updates…'}
	</p>

	<h2>Charts</h2>
	{#each charts as c (c.src)}
		<a class="chart" href={c.src} target="_blank" rel="noopener"><img src={`${c.src}?r=${$officeSync.seq}`} alt={c.alt} loading="lazy" /></a>
	{/each}

	<h2>Class by class</h2>
	{#each status as c (c.classId)}
		<section class="cls">
			<h3>{c.label} <span>{c.size} students</span></h3>
			{#each ['complete', 'exam-partial', 'ca-only', 'none'] as const as st}
				{@const list = group(c, st)}
				{#if list.length}
					<p class="line {st}">
						<b>{WORD[st]}:</b>
						{list.map((s) => (st === 'none' ? s.subject.name : `${s.subject.name} (${st === 'ca-only' ? s.ca : s.both}/${c.size})`)).join(', ')}
					</p>
				{/if}
			{/each}
		</section>
	{/each}
</main>

<style>
	.page { max-width: 900px; margin: 0 auto; padding: 16px; font-family: var(--font-sans); color: #2a2233; background: var(--color-cream); min-height: 100dvh; }
	.back { color: #3a1a5c; font-weight: 600; text-decoration: none; }
	h1 { margin: 10px 0 4px; font-size: 1.35rem; color: #3a1a5c; }
	.sub { margin: 0 0 16px; font-size: 0.85rem; opacity: 0.75; }
	h2 { font-size: 1rem; margin: 20px 0 8px; color: #3a1a5c; }
	.chart { display: block; margin-bottom: 10px; }
	.chart img { width: 100%; height: auto; display: block; border: 1px solid #e6dcc8; border-radius: 8px; background: #fbf8f2; }
	.cls { border-top: 1px solid #e6dcc8; padding: 8px 0; }
	h3 { margin: 0 0 4px; font-size: 0.95rem; }
	h3 span { font-weight: 400; font-size: 0.8rem; opacity: 0.65; }
	.line { margin: 2px 0; font-size: 0.85rem; line-height: 1.45; }
	.line.complete b { color: #1e7a46; }
	.line.exam-partial b { color: #5b2d8e; }
	.line.ca-only b { color: #8a6a00; }
	.line.none { opacity: 0.65; }
</style>
