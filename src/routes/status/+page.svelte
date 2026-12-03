<script lang="ts">
	import Crest from '$lib/components/Crest.svelte';
	import { termStatus, listTerms, type SubjectState } from '$lib/scores';
	import { currentTerm } from '$lib/teacherData';

	// Read-only, for every teacher: which CA is in the system, which results are
	// complete (CA and exam), and what is still to come -- for the whole school.

	const terms = listTerms();
	let termId = $state(currentTerm.id);
	const status = $derived(termStatus(termId));

	const LABEL: Record<SubjectState, string> = {
		complete: 'Complete',
		'exam-partial': 'Exams partly in',
		'ca-only': 'Exam to come',
		none: 'Not in yet'
	};

	const count = (st: SubjectState) => status.reduce((n, c) => n + c.subjects.filter((s) => s.state === st).length, 0);
	const totals = $derived({
		complete: count('complete'),
		partial: count('exam-partial'),
		caOnly: count('ca-only'),
		none: count('none')
	});
	let onlyLeft = $state(false);
</script>

<svelte:head>
	<title>Results status · Tendercare Teacher</title>
</svelte:head>

<div class="st-page">
	<header class="st-header">
		<a class="st-back" href="/">&larr; Dashboard</a>
		<Crest size="2.1rem" style="color:var(--color-purple-light)" />
		<div class="st-titles">
			<h1>Results status</h1>
			<p>Read-only · every class and subject, as held in the system</p>
		</div>
		<label class="st-term">
			<span>Term</span>
			<select bind:value={termId}>
				{#each terms as t (t.id)}
					<option value={t.id}>{t.academic_year} · Term {t.term_number}{t.is_current ? ' (current)' : ''}</option>
				{/each}
			</select>
		</label>
	</header>

	<section class="st-summary">
		<div class="pill complete"><b>{totals.complete}</b> complete</div>
		<div class="pill exam-partial"><b>{totals.partial}</b> exams partly in</div>
		<div class="pill ca-only"><b>{totals.caOnly}</b> CA in, exam to come</div>
		<div class="pill none"><b>{totals.none}</b> not in yet</div>
		<label class="st-filter"><input type="checkbox" bind:checked={onlyLeft} /> Show only what is left</label>
	</section>
	<p class="st-note">
		Counts are students with a score out of the class size. 🔒 Scores the office entered from the paper record
		sheets are read-only in Score Entry; to correct one, tell the office. CRS counts are lower where students take IRS.
	</p>

	<div class="st-grid">
		{#each status as c (c.classId)}
			{@const done = c.subjects.filter((s) => s.state === 'complete').length}
			{@const rows = onlyLeft ? c.subjects.filter((s) => s.state !== 'complete') : c.subjects}
			<article class="st-card">
				<div class="st-card-head">
					<h2>{c.label}</h2>
					<span>{done}/{c.subjects.length} complete · {c.size} students</span>
				</div>
				<div class="st-bar"><i style="width:{c.subjects.length ? (100 * done) / c.subjects.length : 0}%"></i></div>
				<ul>
					{#each rows as s (s.subject.id)}
						<li class={s.state}>
							<span class="dot"></span>
							<span class="name">{s.subject.name}</span>
							<span class="state">{LABEL[s.state]}</span>
							<span class="num">{s.state === 'none' ? '—' : s.state === 'ca-only' ? `CA ${s.ca}/${c.size}` : `${s.both}/${c.size}`}</span>
						</li>
					{:else}
						<li class="complete"><span class="dot"></span><span class="name">Everything is in</span></li>
					{/each}
				</ul>
			</article>
		{/each}
	</div>
</div>

<style>
	.st-page { min-height: 100dvh; padding: var(--space-5); background: var(--color-cream); font-family: var(--font-sans); color: var(--color-ink, #1f1630); }
	.st-header { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-4); margin-bottom: var(--space-4); }
	.st-back { font-weight: 600; text-decoration: none; color: var(--color-purple-deep); }
	.st-titles h1 { margin: 0; font-size: 1.4rem; }
	.st-titles p { margin: 0; font-size: 0.85rem; opacity: 0.75; }
	.st-term { margin-left: auto; display: flex; flex-direction: column; font-size: 0.75rem; gap: 2px; }
	.st-term select { padding: 6px 8px; border-radius: 8px; border: 1px solid #d8cde6; background: #fff; }
	.st-summary { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 6px; }
	.pill { padding: 6px 12px; border-radius: 999px; font-size: 0.85rem; background: #fff; border: 1px solid #e6dcc8; }
	.pill b { font-size: 1rem; margin-right: 2px; }
	.st-filter { margin-left: auto; font-size: 0.85rem; display: flex; gap: 6px; align-items: center; }
	.st-note { margin: 0 0 var(--space-4); font-size: 0.8rem; opacity: 0.8; max-width: 70ch; }
	.st-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }
	.st-card { background: #fff; border: 1px solid #e6dcc8; border-radius: 10px; padding: 10px 12px; }
	.st-card-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
	.st-card-head h2 { margin: 0; font-size: 1rem; color: var(--color-purple-deep); }
	.st-card-head span { font-size: 0.75rem; opacity: 0.7; }
	.st-bar { height: 5px; background: #eee5d3; border-radius: 3px; margin: 6px 0 8px; }
	.st-bar i { display: block; height: 100%; background: #1e7a46; border-radius: 3px; }
	ul { list-style: none; margin: 0; padding: 0; }
	li { display: grid; grid-template-columns: 10px 1fr auto auto; gap: 8px; align-items: center; padding: 4px 0; border-bottom: 1px dotted #eee5d3; font-size: 0.82rem; }
	.dot { width: 8px; height: 8px; border-radius: 50%; }
	.state { font-size: 0.72rem; opacity: 0.8; white-space: nowrap; }
	.num { font-variant-numeric: tabular-nums; font-size: 0.78rem; min-width: 56px; text-align: right; }
	.complete .dot, .pill.complete { background: #1e7a46; }
	.pill.complete { color: #fff; border-color: #1e7a46; }
	.exam-partial .dot { background: #5b2d8e; }
	.pill.exam-partial { border-color: #5b2d8e; color: #5b2d8e; }
	.ca-only .dot { background: #d9a400; }
	.pill.ca-only { border-color: #d9a400; color: #7a5c00; }
	.none .dot { background: transparent; border: 1.5px solid #b9aec4; }
	li.none { color: #8a7f92; }
	.pill.none { color: #8a7f92; }
</style>
