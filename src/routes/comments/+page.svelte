<script lang="ts">
	import { onMount } from 'svelte';
	import { classes, students, currentTerm } from '$lib/teacherData';
	import { getProfile } from '$lib/teacherIdentity';

	// This term's report comments, to read and download.
	//
	// The comments are automatic (scripts/report-pipeline/comments.py): the
	// class teacher's comment from the student's average against the class,
	// their strong subjects and the change from last term; the principal's from
	// the term average. Nobody edits them here. They come from
	// /office/remarks.json, fetched when this page opens and kept by the app for
	// offline use, and download as a CSV file that opens in Excel or Sheets.
	// The file holds names and comments only, no student IDs.

	interface OfficeRemarks {
		format: 'tendercare-office-remarks';
		term_id: string;
		published_at: string;
		remarks: Record<string, [string, string | null]>;
	}

	const profile = getProfile();
	const mine = new Set(profile?.classTeacherIds ?? []);
	const classList = [...classes].sort((a, b) => Number(mine.has(b.id)) - Number(mine.has(a.id)) || a.sort_order - b.sort_order);
	const classLabel = new Map(classes.map((c) => [c.id, c.label]));
	const classOrder = new Map(classes.map((c) => [c.id, c.sort_order]));

	let classId = $state(classList[0]?.id ?? '');
	let office = $state<OfficeRemarks | null>(null);
	let loadProblem = $state<string | null>(null);

	const termId = $derived(office?.term_id ?? currentTerm.id);
	const termWords = (id: string) => {
		const m = /^(\d{4})-(\d{4})-T([123])$/.exec(id);
		return m ? `${['First', 'Second', 'Third'][Number(m[3]) - 1]} term ${m[1]}/${m[2]}` : id;
	};

	interface Row {
		classId: string;
		name: string;
		teacher: string | null;
		principal: string | null;
	}

	function rowsFor(ids: Set<string> | null): Row[] {
		return students
			.filter((s) => s.active && (!ids || ids.has(s.class_id)))
			.sort(
				(a, b) =>
					(classOrder.get(a.class_id) ?? 0) - (classOrder.get(b.class_id) ?? 0) || a.full_name.localeCompare(b.full_name)
			)
			.map((s) => {
				const o = office?.remarks[s.id];
				return { classId: s.class_id, name: s.full_name, teacher: o?.[0] ?? null, principal: o?.[1] ?? null };
			});
	}

	const rows = $derived(office ? rowsFor(new Set([classId])) : []);

	onMount(async () => {
		try {
			const r = await fetch('/office/remarks.json');
			if (!r.ok) throw new Error();
			const body = (await r.json()) as OfficeRemarks;
			if (body?.format !== 'tendercare-office-remarks' || typeof body.remarks !== 'object') throw new Error();
			office = body;
		} catch {
			loadProblem = 'The comments could not be loaded. Open this page once with a connection; after that it works offline.';
		}
	});

	const cell = (v: string | null) => `"${(v ?? '').replace(/"/g, '""')}"`;

	/** Saves the rows as a CSV file on the phone. */
	function download(list: Row[], what: string) {
		const lines = [
			['Class', 'Student', "Class teacher's comment", "Principal's comment"].map(cell).join(','),
			...list.map((r) => [classLabel.get(r.classId) ?? r.classId, r.name, r.teacher, r.principal].map(cell).join(','))
		];
		// The leading BOM makes Excel read the names as UTF-8.
		const blob = new Blob(['﻿' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = `report-comments-${what}-${termId}.csv`.replace(/[^A-Za-z0-9._-]+/g, '-');
		document.body.appendChild(a);
		a.click();
		a.remove();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}
</script>

<svelte:head>
	<title>Report Comments · Tendercare Teacher</title>
</svelte:head>

<main class="page">
	<a class="back" href="/">&larr; Dashboard</a>
	<h1>Report Comments</h1>
	<p class="sub">
		{termWords(termId)}. The comments printed on each report sheet. They are written automatically from each student's
		averages and strong subjects.
	</p>

	<label class="pick">
		Class
		<select bind:value={classId}>
			{#each classList as c (c.id)}
				<option value={c.id}>{c.label}{mine.has(c.id) ? ' (your class)' : ''}</option>
			{/each}
		</select>
	</label>

	{#if loadProblem}
		<p class="problem">{loadProblem}</p>
	{:else if !office}
		<p class="sub">Loading the comments…</p>
	{:else}
		<div class="actions">
			<button class="primary" onclick={() => download(rows, classLabel.get(classId) ?? classId)} disabled={!rows.length}>
				Download {classLabel.get(classId) ?? classId} (CSV)
			</button>
			<button onclick={() => download(rowsFor(null), 'all-classes')}>Download all classes (CSV)</button>
		</div>
	{/if}

	{#each rows as r (r.name + r.classId)}
		<section class="row">
			<h3>{r.name}</h3>
			{#if r.teacher}
				<p class="comment"><b>Class teacher:</b> {r.teacher}</p>
				{#if r.principal}<p class="principal"><b>Principal:</b> {r.principal}</p>{/if}
			{:else}
				<p class="state">No comment yet: this student's scores for the term are not in.</p>
			{/if}
		</section>
	{/each}
</main>

<style>
	.page { max-width: 900px; margin: 0 auto; padding: 16px; font-family: var(--font-sans); color: #2a2233; background: var(--color-cream); min-height: 100dvh; }
	.back { color: #3a1a5c; font-weight: 600; text-decoration: none; }
	h1 { margin: 10px 0 4px; font-size: 1.35rem; color: #3a1a5c; }
	.sub { margin: 0 0 16px; font-size: 0.85rem; opacity: 0.75; }
	.pick { display: flex; gap: 8px; align-items: center; font-weight: 600; margin-bottom: 12px; }
	select { font: inherit; padding: 6px 8px; border: 1px solid #e6dcc8; border-radius: 6px; background: #fbf8f2; }
	.row { border-top: 1px solid #e6dcc8; padding: 10px 0; }
	h3 { margin: 0 0 4px; font-size: 0.95rem; }
	.comment { margin: 0 0 4px; line-height: 1.45; }
	.state { margin: 0; font-size: 0.78rem; opacity: 0.65; }
	.principal { margin: 6px 0 0; font-size: 0.82rem; opacity: 0.8; }
	.actions { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
	button { font: inherit; font-size: 0.85rem; padding: 6px 12px; border: 1px solid #cdbfa6; border-radius: 6px; background: #fbf8f2; color: #3a1a5c; cursor: pointer; }
	button.primary { background: #3a1a5c; color: #fff; border-color: #3a1a5c; }
	button:disabled { opacity: 0.5; cursor: default; }
	.problem { color: #a12a2a; font-size: 0.85rem; }
</style>
