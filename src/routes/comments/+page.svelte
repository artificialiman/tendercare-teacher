<script lang="ts">
	import { onMount } from 'svelte';
	import { classes, students, currentTerm } from '$lib/teacherData';
	import { getProfile } from '$lib/teacherIdentity';
	import { remarkEdit, setTeacherRemark, MAX_REMARK } from '$lib/textEdits';

	// The class teacher's comment on each report sheet.
	//
	// The report pipeline writes an automatic comment for every student
	// (scripts/report-pipeline/comments.py). Here a class teacher reads them and
	// writes their own where they want to. What they write is saved on this
	// phone, goes to the office with the next hand-in, and replaces the
	// automatic comment once the office approves it. The comments themselves
	// come from /office/remarks.json, fetched only when this page opens.

	interface OfficeRemarks {
		format: 'tendercare-office-remarks';
		term_id: string;
		published_at: string;
		remarks: Record<string, [string, string | null, string | null]>;
	}

	const profile = getProfile();
	const mine = new Set(profile?.classTeacherIds ?? []);
	const classList = [...classes].sort((a, b) => Number(mine.has(b.id)) - Number(mine.has(a.id)) || a.sort_order - b.sort_order);

	let classId = $state(classList[0]?.id ?? '');
	let office = $state<OfficeRemarks | null>(null);
	let loadProblem = $state<string | null>(null);
	let editing = $state<string | null>(null);
	let draft = $state('');
	let saveProblem = $state<string | null>(null);
	let rev = $state(0); // redraw after a save

	const termId = $derived(office?.term_id ?? currentTerm.id);
	const termWords = (id: string) => {
		const m = /^(\d{4})-(\d{4})-T([123])$/.exec(id);
		return m ? `${['First', 'Second', 'Third'][Number(m[3]) - 1]} term ${m[1]}/${m[2]}` : id;
	};

	const rows = $derived.by(() => {
		void rev;
		return students
			.filter((s) => s.class_id === classId && s.active)
			.sort((a, b) => a.full_name.localeCompare(b.full_name))
			.map((s) => {
				const o = office?.remarks[s.id];
				const own = remarkEdit(s.id, termId);
				return {
					s,
					printed: o?.[0] ?? null,
					principal: o?.[1] ?? null,
					automatic: o?.[2] ?? o?.[0] ?? null,
					officeHasOwn: !!o?.[2],
					own
				};
			});
	});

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

	function open(id: string, current: string) {
		editing = id;
		draft = current;
		saveProblem = null;
	}

	function save(id: string, text: string) {
		saveProblem = setTeacherRemark(id, termId, text);
		if (!saveProblem) {
			editing = null;
			rev++;
		}
	}
</script>

<svelte:head>
	<title>Report Comments · Tendercare Teacher</title>
</svelte:head>

<main class="page">
	<a class="back" href="/">&larr; Dashboard</a>
	<h1>Report Comments</h1>
	<p class="sub">
		{termWords(termId)}. The class teacher's comment on each report sheet. Write your own to replace the automatic one;
		it is saved on this phone, goes to the office with your next hand-in, and is printed once the office approves it.
		The principal's comment stays automatic.
	</p>

	<label class="pick">
		Class
		<select bind:value={classId} onchange={() => (editing = null)}>
			{#each classList as c (c.id)}
				<option value={c.id}>{c.label}{mine.has(c.id) ? ' (your class)' : ''}</option>
			{/each}
		</select>
	</label>

	{#if loadProblem}
		<p class="problem">{loadProblem}</p>
	{:else if !office}
		<p class="sub">Loading the comments…</p>
	{/if}

	{#each rows as r (r.s.id)}
		<section class="row">
			<h3>{r.s.full_name}</h3>
			{#if editing === r.s.id}
				<textarea rows="4" maxlength={MAX_REMARK} bind:value={draft}></textarea>
				<p class="count">{draft.length}/{MAX_REMARK}</p>
				{#if saveProblem}<p class="problem">{saveProblem}</p>{/if}
				<div class="actions">
					<button class="primary" onclick={() => save(r.s.id, draft)} disabled={!draft.trim()}>Save</button>
					<button onclick={() => (editing = null)}>Cancel</button>
				</div>
			{:else if r.own}
				<p class="comment">{r.own.teacher_remark || r.automatic || 'Automatic comment (none yet: scores not in).'}</p>
				<p class="state">
					{r.own.teacher_remark ? 'Your comment, written on this phone.' : 'Back to the automatic comment, on this phone.'}
					Goes to the office with your next hand-in.
				</p>
				<div class="actions">
					<button onclick={() => open(r.s.id, r.own?.teacher_remark || r.automatic || '')}>Edit</button>
					{#if r.own.teacher_remark}<button onclick={() => save(r.s.id, '')}>Use automatic comment</button>{/if}
				</div>
			{:else if r.printed}
				<p class="comment">{r.printed}</p>
				<p class="state">{r.officeHasOwn ? 'Written by a teacher and approved by the office.' : 'Automatic comment.'}</p>
				<div class="actions">
					<button onclick={() => open(r.s.id, r.printed ?? '')}>Edit</button>
					{#if r.officeHasOwn}<button onclick={() => save(r.s.id, '')}>Use automatic comment</button>{/if}
				</div>
			{:else}
				<p class="state">No comment yet: this student's scores for the term are not in. A comment you write now is printed once they are.</p>
				<div class="actions"><button onclick={() => open(r.s.id, '')}>Write a comment</button></div>
			{/if}
			{#if r.principal && editing !== r.s.id}
				<p class="principal"><b>Principal:</b> {r.principal}</p>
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
	.state, .count { margin: 0 0 6px; font-size: 0.78rem; opacity: 0.65; }
	.principal { margin: 6px 0 0; font-size: 0.82rem; opacity: 0.8; }
	textarea { width: 100%; box-sizing: border-box; font: inherit; padding: 8px; border: 1px solid #cdbfa6; border-radius: 6px; }
	.actions { display: flex; gap: 8px; flex-wrap: wrap; }
	button { font: inherit; font-size: 0.85rem; padding: 6px 12px; border: 1px solid #cdbfa6; border-radius: 6px; background: #fbf8f2; color: #3a1a5c; cursor: pointer; }
	button.primary { background: #3a1a5c; color: #fff; border-color: #3a1a5c; }
	button:disabled { opacity: 0.5; cursor: default; }
	.problem { color: #a12a2a; font-size: 0.85rem; }
</style>
