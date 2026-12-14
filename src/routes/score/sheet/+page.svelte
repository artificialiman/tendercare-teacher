<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { listRoster, getCurrentTermId, type Student } from '$lib/roster';
	import { subjects as allSubjects, classes as allClasses, terms } from '$lib/teacherData';
	import { listScores, saveScore, saveScores, nigerianGrade, type ScoreEntry } from '$lib/scores';
	import { saveStatus, requestPersistentStorage, isOfficeLocked, officeRev } from '$lib/localState';
	import { getActiveStaffId, listMyAssignments, type Assignment } from '$lib/teacherIdentity';
	import Crest from '$lib/components/Crest.svelte';
	import PasteFromClaude from '$lib/components/PasteFromClaude.svelte';

	const subjectId = page.url.searchParams.get('subject') ?? '';
	const classId = page.url.searchParams.get('class') ?? '';

	/**
	 * Max marks are editable and remembered on this device (one setting for all
	 * sheets here), so a teacher doesn't have to re-enter them every time and
	 * two sheets on one phone can't quietly disagree. They are not stored with
	 * the scores. Defaults match the manual-shell reference (30 CA / 70 Exam).
	 * Changing them never rewrites a saved score; any saved score above a new
	 * maximum is marked in red so it can be corrected.
	 */
	const MAX_KEY = 'tc_sheet_max';
	function savedMax(): { ca: number; exam: number } {
		try {
			const m = JSON.parse(localStorage.getItem(MAX_KEY) ?? 'null');
			if (m && m.ca > 0 && m.exam > 0) return { ca: Number(m.ca), exam: Number(m.exam) };
		} catch {
			/* use the defaults */
		}
		return { ca: 30, exam: 70 };
	}
	const initialMax = savedMax();
	let maxCA = $state(initialMax.ca);
	let maxExam = $state(initialMax.exam);
	$effect(() => {
		if (!(maxCA > 0) || !(maxExam > 0)) return;
		try {
			localStorage.setItem(MAX_KEY, JSON.stringify({ ca: maxCA, exam: maxExam }));
		} catch {
			/* remembering the maximums is a convenience only */
		}
	});

	let loading = $state(true);
	let error = $state('');
	let subjectName = $state('');
	let classLabel = $state('');
	let termId = $state<string | null>(null);
	let termLabel = $state('');

	// This teacher's other subjects in the same class — the always-visible
	// subject rail, so scores can't silently go into the wrong subject.
	let siblingAssignments = $state<Assignment[]>([]);

	let students = $state<Student[]>([]);
	let scoresByStudent = $state<Map<string, ScoreEntry>>(new Map());
	let editValues = $state<Map<string, { ca: string; exam: string }>>(new Map());
	let savingCell = $state<string | null>(null); // `${studentId}:${field}`
	// Cells whose typed value was refused (not a number, negative, or above the max).
	let refusedCells = $state<Set<string>>(new Set());
	let activeRow = $state<number | null>(null);
	let activeField = $state<'ca' | 'exam' | null>(null);

	onMount(async () => {
		const staffId = getActiveStaffId();
		if (!staffId) {
			goto('/');
			return;
		}

		if (!subjectId || !classId) {
			error = 'Missing subject or class — go back and pick both.';
			loading = false;
			return;
		}
		try {
			const mine = await listMyAssignments(staffId);
			if (!mine.some((a) => a.subject_id === subjectId && a.class_id === classId)) {
				error = "That subject and class isn't assigned to you.";
				loading = false;
				return;
			}
			siblingAssignments = mine.filter((a) => a.class_id === classId);
		} catch (e) {
			error = e instanceof Error ? e.message : 'Failed to verify your assignment';
			loading = false;
			return;
		}
		await load();
		void requestPersistentStorage();
	});

	async function load() {
		loading = true;
		error = '';
		try {
			const [roster, tId] = await Promise.all([listRoster(classId), getCurrentTermId()]);
			const subj = allSubjects.find((x) => x.id === subjectId);
			const cls = allClasses.find((x) => x.id === classId);
			const term = terms.find((t) => t.is_current);
			subjectName = subj?.name ?? subjectId;
			classLabel = cls?.label ?? classId;
			students = roster.filter((s) => s.active);
			termId = tId;
			termLabel = term ? `${term.academic_year} · Term ${term.term_number}` : '';

			if (termId) {
				scoresByStudent = await listScores(
					students.map((s) => s.id),
					subjectId,
					termId
				);
			}
			editValues = new Map(
				students.map((s) => {
					const existing = scoresByStudent.get(s.id);
					return [
						s.id,
						{
							ca: existing?.ca != null ? String(existing.ca) : '',
							exam: existing?.exam != null ? String(existing.exam) : ''
						}
					];
				})
			);
		} catch (e) {
			error = e instanceof Error ? e.message : 'Failed to load sheet';
		} finally {
			loading = false;
		}
	}

	// A newer office release arrived while this sheet is open: put the office's
	// values into its read-only cells. Cells the teacher can type in are not touched.
	let seenRev = $officeRev;
	$effect(() => {
		const rev = $officeRev;
		if (rev === seenRev || !termId || loading) return;
		seenRev = rev;
		void (async () => {
			const fresh = await listScores(students.map((s) => s.id), subjectId, termId!);
			const next = new Map(editValues);
			for (const st of students) {
				const cur = next.get(st.id) ?? { ca: '', exam: '' };
				const f = fresh.get(st.id);
				const v = { ...cur };
				if (locked(st.id, 'ca')) v.ca = f?.ca != null ? String(f.ca) : '';
				if (locked(st.id, 'exam')) v.exam = f?.exam != null ? String(f.exam) : '';
				next.set(st.id, v);
			}
			scoresByStudent = fresh;
			editValues = next;
		})();
	});

	const maxFor = (field: 'ca' | 'exam') => (field === 'ca' ? maxCA : maxExam);

	/** Typed text that cannot be saved as it stands: not a number, negative, or above the maximum. */
	const locked = (studentId: string, field: 'ca' | 'exam') => !!termId && isOfficeLocked(studentId, subjectId, termId, field);
	const lockedCount = $derived(students.reduce((n, s) => n + (locked(s.id, 'ca') ? 1 : 0) + (locked(s.id, 'exam') ? 1 : 0), 0));

	function isInvalid(studentId: string, field: 'ca' | 'exam'): boolean {
		if (locked(studentId, field)) return false; // office scores keep the paper sheet's own maximum
		const raw = editValues.get(studentId)?.[field] ?? '';
		if (raw === '') return false;
		const n = Number(raw);
		return Number.isNaN(n) || n < 0 || n > maxFor(field);
	}

	function totalFor(studentId: string): number | null {
		const v = editValues.get(studentId);
		if (!v) return null;
		if (isInvalid(studentId, 'ca') || isInvalid(studentId, 'exam')) return null;
		const ca = v.ca === '' ? null : Number(v.ca);
		const exam = v.exam === '' ? null : Number(v.exam);
		if (ca === null || exam === null) return null;
		return ca + exam;
	}

	function markRefused(key: string, refused: boolean) {
		const next = new Set(refusedCells);
		refused ? next.add(key) : next.delete(key);
		refusedCells = next;
	}

	async function handleBlur(studentId: string, field: 'ca' | 'exam') {
		if (!termId) return;
		if (locked(studentId, field)) return; // read-only: entered by the office from the record sheet
		const v = editValues.get(studentId);
		if (!v) return;
		const raw = v[field].trim();
		const key = `${studentId}:${field}`;
		const label = field === 'ca' ? 'CA' : 'Exam';
		const who = students.find((x) => x.id === studentId)?.full_name ?? studentId;
		const saved = scoresByStudent.get(studentId)?.[field] ?? null;

		// Never change what was typed: a value that can't be saved is flagged for
		// the teacher to correct, not silently clamped to something else.
		if (raw !== '' && isInvalid(studentId, field)) {
			markRefused(key, true);
			error = `${who}: ${label} must be a number from 0 to ${maxFor(field)}. Not saved.`;
			return;
		}
		markRefused(key, false);
		if (error.startsWith(`${who}:`)) error = '';

		// An empty cell means "no score" -- saved as a real blank, so deleting a
		// wrong score really removes it (it used to reappear on reload).
		const value = raw === '' ? null : Number(raw);
		if (value === saved) return; // nothing changed

		savingCell = key;
		try {
			await saveScore(studentId, subjectId, termId, field, value);
			const existing = scoresByStudent.get(studentId) ?? { student_id: studentId, ca: null, exam: null };
			scoresByStudent.set(studentId, { ...existing, [field]: value });
			scoresByStudent = new Map(scoresByStudent);
		} catch (e) {
			error = e instanceof Error ? e.message : 'Failed to save score';
		} finally {
			savingCell = null;
		}
	}

	function updateValue(studentId: string, field: 'ca' | 'exam', value: string) {
		const v = editValues.get(studentId) ?? { ca: '', exam: '' };
		v[field] = value;
		editValues.set(studentId, { ...v });
		editValues = new Map(editValues);
		if (refusedCells.has(`${studentId}:${field}`)) markRefused(`${studentId}:${field}`, false);
	}

	async function handleClearAll() {
		if (!termId) return;
		if (!confirm(`Clear every CA and Exam score on this sheet for ${classLabel}? This can't be undone.`)) return;
		error = '';
		try {
			// Blanks, not zeros: a zero is a real score and would count as "done".
			// One save to the device for the whole sheet.
			const changes = students.flatMap((s) => {
				const e = scoresByStudent.get(s.id);
				return [
					...(e?.ca != null ? [{ student_id: s.id, subject_id: subjectId, term_id: termId!, field: 'ca' as const, value: null }] : []),
					...(e?.exam != null ? [{ student_id: s.id, subject_id: subjectId, term_id: termId!, field: 'exam' as const, value: null }] : [])
				];
			});
			if (changes.length > 0) await saveScores(changes);
			refusedCells = new Set();
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : 'Failed to clear scores';
		}
	}

	// Lines read from a sheet photo with Claude and checked by the teacher.
	// Office-locked fields are skipped by recordScoreChanges, as for typing.
	async function applyPasted(rows: { studentId: string; ca: number | null; exam: number | null }[]) {
		if (!termId) return;
		const changes = rows.flatMap((r) => [
			...(r.ca !== null ? [{ student_id: r.studentId, subject_id: subjectId, term_id: termId!, field: 'ca' as const, value: r.ca }] : []),
			...(r.exam !== null ? [{ student_id: r.studentId, subject_id: subjectId, term_id: termId!, field: 'exam' as const, value: r.exam }] : [])
		]);
		if (changes.length > 0) await saveScores(changes);
		await load();
	}

	const totals = $derived(students.map((s) => totalFor(s.id)).filter((t): t is number => t !== null));
	const average = $derived(totals.length ? totals.reduce((a, b) => a + b, 0) / totals.length : 0);
	const highest = $derived(totals.length ? Math.max(...totals) : 0);
	const lowest = $derived(totals.length ? Math.min(...totals) : 0);
</script>

<svelte:head>
	<title>{subjectName || 'Score Entry'} — {classLabel} — Tendercare Teacher Dashboard</title>
</svelte:head>

<div class="sheet-page">
	<Crest class="sheet-watermark" />

	<header class="page-header">
		<div>
			<span class="subject-pill">{loading ? '—' : subjectName}</span>
			<h1>{loading ? 'Loading…' : classLabel}</h1>
			<p class="term-note">{termLabel || 'No current term set'}</p>
		</div>
		<a class="back-button" href="/score">&larr; Change assignment</a>
	</header>

	{#if siblingAssignments.length > 0}
		<nav class="subject-rail" aria-label="Your subjects in this class">
			{#each siblingAssignments as a (a.subject_id)}
				<a
					class="subject-chip"
					class:is-active={a.subject_id === subjectId}
					href={`/score/sheet?subject=${a.subject_id}&class=${encodeURIComponent(classId)}`}
					data-sveltekit-reload>{a.subject_name}</a
				>
			{/each}
		</nav>
	{/if}

	{#if error}
		<div class="page-error" role="alert">{error}</div>
	{/if}

	{#if loading}
		<p class="loading-note">Loading sheet…</p>
	{:else if !termId}
		<p class="empty-note">No current term is set — scores can't be recorded until one is.</p>
	{:else if students.length === 0}
		<p class="empty-note">No active students in {classLabel}.</p>
	{:else}
	<div class="sheet-card">
		<div class="sheet-toolbar">
			<div>
				<div class="sheet-toolbar-title">{classLabel} Broadsheet</div>
				<div class="sheet-toolbar-meta">
					Max CA
					<input type="number" min="0" class="max-input" bind:value={maxCA} />
					· Max Exam
					<input type="number" min="0" class="max-input" bind:value={maxExam} />
				</div>
			</div>
			<button class="btn-secondary" onclick={handleClearAll}>Clear all</button>
		</div>

		{#if lockedCount > 0}
			<p class="office-note">🔒 {lockedCount} score{lockedCount === 1 ? '' : 's'} on this sheet came from the paper record sheet and are read-only here. To correct one, tell the office.</p>
		{/if}
		<div class="sheet-stats">
			<div class="sheet-stat"><span class="stat-label">Students</span><span class="stat-value">{students.length}</span></div>
			<div class="sheet-stat"><span class="stat-label">Average</span><span class="stat-value">{average.toFixed(1)}</span></div>
			<div class="sheet-stat"><span class="stat-label">Highest</span><span class="stat-value">{highest}</span></div>
			<div class="sheet-stat"><span class="stat-label">Lowest</span><span class="stat-value">{lowest}</span></div>
		</div>

		<PasteFromClaude
			roster={students.map((s) => ({ id: s.id, full_name: s.full_name }))}
			{classLabel}
			{subjectName}
			{maxCA}
			{maxExam}
			onApply={applyPasted}
		/>

		<div class="sheet-table-wrap">
		<table class="score-sheet">
			<thead>
				<tr>
					<th>ID</th>
					<th>Name</th>
					<th class:col-active={activeField === 'ca'}>CA <span class="max-note">({maxCA})</span></th>
					<th class:col-active={activeField === 'exam'}>Exam <span class="max-note">({maxExam})</span></th>
					<th>Total</th>
					<th>Grade</th>
				</tr>
			</thead>
			<tbody>
				{#each students as s, i (s.id)}
					{@const total = totalFor(s.id)}
					<tr
						class:row-active={activeRow === i}
						onfocusin={() => (activeRow = i)}
						onfocusout={() => {
							activeRow = null;
							activeField = null;
						}}
					>
						<td class="id-cell">{s.id}</td>
						<td class="name-cell">{s.full_name}</td>
						<td class="num-cell" class:cell-active={activeRow === i && activeField === 'ca'} class:col-active={activeField === 'ca' && activeRow !== i}>
							<input
								type="number"
								inputmode="decimal"
								min="0"
								max={maxCA}
								class="score-input"
								class:saving={savingCell === `${s.id}:ca`}
								class:refused={refusedCells.has(`${s.id}:ca`) || isInvalid(s.id, 'ca')}
								class:locked={locked(s.id, 'ca')}
								readonly={locked(s.id, 'ca')}
								title={locked(s.id, 'ca') ? 'Entered by the office from the record sheet — read-only' : undefined}
								value={editValues.get(s.id)?.ca ?? ''}
								oninput={(e) => updateValue(s.id, 'ca', (e.target as HTMLInputElement).value)}
								onfocus={() => (activeField = 'ca')}
								onblur={() => handleBlur(s.id, 'ca')}
							/>
						</td>
						<td class="num-cell" class:cell-active={activeRow === i && activeField === 'exam'} class:col-active={activeField === 'exam' && activeRow !== i}>
							<input
								type="number"
								inputmode="decimal"
								min="0"
								max={maxExam}
								class="score-input"
								class:saving={savingCell === `${s.id}:exam`}
								class:refused={refusedCells.has(`${s.id}:exam`) || isInvalid(s.id, 'exam')}
								class:locked={locked(s.id, 'exam')}
								readonly={locked(s.id, 'exam')}
								title={locked(s.id, 'exam') ? 'Entered by the office from the record sheet — read-only' : undefined}
								value={editValues.get(s.id)?.exam ?? ''}
								oninput={(e) => updateValue(s.id, 'exam', (e.target as HTMLInputElement).value)}
								onfocus={() => (activeField = 'exam')}
								onblur={() => handleBlur(s.id, 'exam')}
							/>
						</td>
						<td class="num-cell total-cell">{total ?? '—'}</td>
						<td class="grade-cell">
							{#if total !== null}
								<span class="grade-badge grade-{nigerianGrade(total, maxCA, maxExam).toLowerCase()}">{nigerianGrade(total, maxCA, maxExam)}</span>
							{:else}
								<span class="grade-pending">—</span>
							{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
		</div>
	</div>
	<p class="autosave-note">Each field saves automatically when you move to the next one.</p>
	{#if !$saveStatus.ok}
		<p class="save-state save-state--bad" role="alert">
			⚠ Not saved on this device: {$saveStatus.error}. Scores typed since then exist only until this page is closed — go to the dashboard and make a backup now.
		</p>
	{:else if $saveStatus.lastSavedAt}
		<p class="save-state">
			✓ Saved on this device at {new Date($saveStatus.lastSavedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}. Works without a connection.
		</p>
	{/if}
	{/if}
</div>

<style>
	.subject-rail {
		position: relative;
		z-index: 1;
		display: flex;
		gap: var(--space-2);
		flex-wrap: wrap;
		margin-bottom: var(--space-5);
	}
	.subject-chip {
		font-size: var(--text-xs);
		font-weight: 600;
		padding: 0.45rem 0.9rem;
		border-radius: var(--radius-full);
		background: var(--color-cream);
		color: var(--color-ash-dark);
		border: 1px solid var(--color-cream-deep);
		text-decoration: none;
	}
	.subject-chip.is-active {
		background: var(--color-purple);
		color: var(--color-white);
		border-color: var(--color-purple);
	}
	.sheet-page {
		position: relative;
		overflow: hidden;
		max-width: 1100px;
		margin: 0 auto;
		padding: var(--space-8) var(--space-5);
		font-family: var(--font-sans);
		background: var(--color-white);
		min-height: 100dvh;
	}
	:global(.sheet-watermark) {
		position: fixed;
		top: 50%;
		left: 50%;
		transform: translate(-50%, -50%);
		width: min(60vw, 560px);
		height: auto;
		color: var(--color-purple-deep);
		opacity: 0.035;
		pointer-events: none;
		z-index: 0;
	}
	.page-header,
	.page-error,
	.sheet-card,
	.loading-note,
	.empty-note,
	.autosave-note {
		position: relative;
		z-index: 1;
	}
	.page-header {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: var(--space-4);
		margin-bottom: var(--space-6);
		flex-wrap: wrap;
	}
	.subject-pill {
		display: inline-block;
		font-size: var(--text-xs);
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: var(--tracking-wide);
		background: var(--color-purple-ghost);
		color: var(--color-purple-deep);
		padding: 0.25rem 0.7rem;
		border-radius: var(--radius-full);
		margin-bottom: var(--space-2);
	}
	.page-header h1 {
		font-family: var(--font-serif);
		font-weight: 400;
		font-size: var(--text-2xl);
		color: var(--color-purple-deep);
		margin: 0 0 var(--space-1);
	}
	.term-note {
		font-size: var(--text-sm);
		color: var(--color-ash-dark);
		margin: 0;
	}
	.back-button {
		padding: 0.6rem 1.1rem;
		background: var(--color-white);
		border: 1px solid var(--color-cream-deep);
		border-radius: var(--radius-sm);
		color: var(--color-ink);
		font-weight: 600;
		font-size: 0.85rem;
		text-decoration: none;
		flex-shrink: 0;
	}
	.back-button:hover {
		background: var(--color-cream);
	}
	.page-error {
		background: #fdecea;
		border: 1px solid #f5c6c0;
		color: var(--color-wine);
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		margin-bottom: var(--space-5);
		font-size: var(--text-sm);
	}
	.loading-note,
	.empty-note {
		opacity: 0.6;
		font-size: var(--text-sm);
	}

	.sheet-card {
		background: var(--color-white);
		border: 1px solid var(--color-cream-deep);
		border-radius: var(--radius-lg);
		box-shadow: var(--shadow-sm);
		overflow: hidden;
	}
	.sheet-toolbar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: var(--space-3);
		padding: var(--space-4) var(--space-5);
		border-bottom: 1px solid var(--color-cream-deep);
		background: var(--color-cream);
	}
	.sheet-toolbar-title {
		font-family: var(--font-serif);
		font-weight: 600;
		font-size: var(--text-lg);
		color: var(--color-purple-deep);
	}
	.sheet-toolbar-meta {
		font-size: var(--text-xs);
		color: var(--color-ash-dark);
		margin-top: 0.2rem;
	}
	.max-input {
		width: 3.4rem;
		text-align: center;
		padding: 0.2rem 0.3rem;
		margin: 0 0.3rem;
		font-size: var(--text-xs);
		border: 1px solid var(--color-cream-deep);
		border-radius: var(--radius-sm);
		background: var(--color-white);
	}
	.btn-secondary {
		font-size: var(--text-sm);
		font-weight: 600;
		background: var(--color-white);
		color: var(--color-ink);
		padding: 0.6rem 1.1rem;
		border-radius: var(--radius-md);
		border: 1px solid var(--color-cream-deep);
		cursor: pointer;
	}
	.btn-secondary:hover {
		background: var(--color-cream-warm);
	}
	.office-note {
		margin: 0 0 10px;
		padding: 8px 12px;
		border-radius: 8px;
		background: #f3ecfa;
		color: #3a1a5c;
		font-size: 13px;
	}
	.score-input.locked {
		background: #f1ede6;
		color: #3a1a5c;
		font-weight: 600;
		cursor: not-allowed;
	}
	.sheet-stats {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 1px;
		background: var(--color-cream-deep);
		border-bottom: 1px solid var(--color-cream-deep);
	}
	.sheet-stat {
		background: var(--color-white);
		padding: var(--space-3) var(--space-4);
		text-align: center;
	}
	.stat-label {
		display: block;
		font-size: 0.68rem;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--color-ash-dark);
		margin-bottom: 0.2rem;
	}
	.stat-value {
		display: block;
		font-size: 1.35rem;
		font-weight: 700;
		color: var(--color-purple-deep);
		font-family: var(--font-serif);
	}
	.sheet-table-wrap {
		overflow-x: auto;
	}
	table.score-sheet {
		width: 100%;
		border-collapse: collapse;
		font-size: var(--text-sm);
		min-width: 620px;
	}
	thead th {
		text-align: left;
		padding: 0.9rem 1rem;
		font-size: 0.72rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-ash-dark);
		border-bottom: 2px solid var(--color-cream-deep);
		white-space: nowrap;
		background: var(--color-white);
		position: sticky;
		top: 0;
	}
	thead th.col-active {
		background: var(--color-lemon-ghost);
		color: var(--color-purple-deep);
	}
	.max-note {
		opacity: 0.5;
		font-weight: 400;
		text-transform: none;
	}
	tbody td {
		padding: 0;
		border-bottom: 1px solid var(--color-cream-deep);
	}
	.id-cell,
	.name-cell,
	.total-cell,
	.grade-cell {
		padding: 0.7rem 1rem;
	}
	.id-cell {
		font-family: var(--font-sans);
		font-size: 0.8rem;
		color: var(--color-ash-dark);
	}
	.name-cell {
		font-weight: 600;
		color: var(--color-ink);
	}
	.total-cell {
		font-weight: 700;
		font-family: var(--font-serif);
		font-size: 1.05rem;
		color: var(--color-purple-deep);
		text-align: center;
	}
	.grade-badge {
		display: inline-block;
		padding: 0.3rem 0.7rem;
		border-radius: var(--radius-full);
		font-weight: 700;
		font-size: 0.72rem;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		min-width: 2.4rem;
		text-align: center;
	}
	.grade-a1 { background: rgba(34, 197, 94, 0.15); color: #15803d; }
	.grade-b2 { background: rgba(52, 211, 153, 0.15); color: #0f766e; }
	.grade-b3 { background: rgba(59, 130, 246, 0.15); color: #1d4ed8; }
	.grade-c4 { background: rgba(96, 165, 250, 0.15); color: #1e40af; }
	.grade-c5 { background: rgba(234, 179, 8, 0.18); color: #92400e; }
	.grade-c6 { background: rgba(250, 204, 21, 0.2); color: #92400e; }
	.grade-d7 { background: rgba(249, 115, 22, 0.18); color: #9a3412; }
	.grade-e8 { background: rgba(239, 68, 68, 0.15); color: #b91c1c; }
	.grade-f9 { background: rgba(220, 38, 38, 0.18); color: #991b1b; }
	.grade-pending {
		color: var(--color-ash);
	}

	tr.row-active td {
		background: var(--color-lemon-ghost);
	}
	tr.row-active td.cell-active {
		background: #e8dfa0;
	}
	td.col-active {
		background: var(--color-lemon-ghost);
	}
	.num-cell {
		text-align: center;
		vertical-align: middle;
	}
	.score-input {
		width: 100%;
		height: 100%;
		box-sizing: border-box;
		padding: 0.7rem 0.6rem;
		border: none;
		background: transparent;
		text-align: center;
		font-family: var(--font-sans);
		font-size: var(--text-sm);
		color: var(--color-ink);
	}
	.score-input:focus {
		outline: none;
		background: var(--color-white);
		box-shadow: inset 0 0 0 2px var(--color-purple-mid);
	}
	.score-input.refused {
		border-color: var(--color-wine);
		background: #fdecea;
	}
	.save-state {
		position: relative;
		z-index: 1;
		text-align: center;
		font-size: var(--text-xs);
		color: var(--color-ash-dark);
		margin-top: var(--space-1);
	}
	.save-state--bad {
		color: var(--color-wine);
		font-weight: 600;
	}
	.score-input.saving {
		background: var(--color-purple-ghost);
	}
	.autosave-note {
		margin-top: var(--space-4);
		font-size: var(--text-xs);
		color: var(--color-ash-dark);
		text-align: center;
	}
</style>
