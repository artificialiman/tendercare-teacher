<script lang="ts">
	// Read a photographed record sheet with the teacher's own free Claude app,
	// then paste the answer here. The lines are checked against this class's
	// roster; nothing goes into the sheet until the teacher presses "Put into sheet".
	import { claudePrompt, readPasted, BLOCKING, FLAG_TEXT, type PastedRow, type RosterName } from '$lib/pasteSheet';

	interface Props {
		roster: RosterName[];
		classLabel: string;
		subjectName: string;
		maxCA: number;
		maxExam: number;
		onApply: (rows: { studentId: string; ca: number | null; exam: number | null }[]) => Promise<void>;
	}
	let { roster, classLabel, subjectName, maxCA, maxExam, onApply }: Props = $props();

	let open = $state(false);
	let text = $state('');
	let copied = $state(false);
	let rows = $state<PastedRow[]>([]);
	let applying = $state(false);
	let doneNote = $state('');

	const prompt = $derived(
		claudePrompt({ classLabel, subjectName, maxCA, maxExam, names: roster.map((s) => s.full_name) })
	);
	const nameOf = (id: string | null) => roster.find((s) => s.id === id)?.full_name ?? '';
	const blocked = (r: PastedRow) => !r.studentId || r.flags.some((f) => BLOCKING.includes(f));
	const ready = $derived(rows.filter((r) => !blocked(r)));
	const toFix = $derived(rows.filter(blocked));

	async function copyPrompt() {
		try {
			await navigator.clipboard.writeText(prompt);
			copied = true;
			setTimeout(() => (copied = false), 2500);
		} catch {
			copied = false;
		}
	}

	function check() {
		doneNote = '';
		rows = readPasted(text, roster, maxCA, maxExam);
	}

	function pick(r: PastedRow, id: string) {
		r.studentId = id || null;
		r.flags = r.flags.filter((f) => f !== 'no-match' && f !== 'two-match');
		for (const x of rows) x.flags = x.flags.filter((f) => f !== 'twice');
		const count = new Map<string, number>();
		for (const x of rows) if (x.studentId) count.set(x.studentId, (count.get(x.studentId) ?? 0) + 1);
		for (const x of rows) if (x.studentId && (count.get(x.studentId) ?? 0) > 1) x.flags.push('twice');
		rows = [...rows];
	}

	function setMark(r: PastedRow, field: 'ca' | 'exam', v: string) {
		const n = v.trim() === '' ? null : Number(v);
		r[field] = n !== null && Number.isFinite(n) ? n : null;
		const high = field === 'ca' ? 'ca-high' : 'exam-high';
		const max = field === 'ca' ? maxCA : maxExam;
		r.flags = r.flags.filter((f) => f !== high && f !== 'not-number' && f !== 'total' && f !== 'unsure');
		if (r[field] !== null && (r[field] as number) > max) r.flags.push(high);
		rows = [...rows];
	}

	async function apply() {
		applying = true;
		try {
			await onApply(ready.map((r) => ({ studentId: r.studentId!, ca: r.ca, exam: r.exam })));
			doneNote = `${ready.length} students put into the sheet.${toFix.length ? ` ${toFix.length} lines still need a fix.` : ''}`;
			rows = toFix;
		} finally {
			applying = false;
		}
	}
</script>

<section class="paste">
	<button class="paste-toggle" type="button" onclick={() => (open = !open)}>
		{open ? 'Close' : 'Read a sheet photo with Claude'}
	</button>

	{#if open}
		<ol class="steps">
			<li>
				<button class="btn" type="button" onclick={copyPrompt}>{copied ? 'Copied' : 'Copy the prompt'}</button>
				It holds this class list, so Claude spells each name the way the roster does.
			</li>
			<li>Open the Claude app, attach a clear photo of the whole sheet, paste the prompt and send.</li>
			<li>Copy Claude's whole answer and paste it below.</li>
		</ol>

		<textarea bind:value={text} rows="6" placeholder="row,name,ca,exam,total,unsure"></textarea>
		<button class="btn" type="button" onclick={check} disabled={!text.trim()}>Check against the class list</button>

		{#if rows.length}
			<p class="summary">{ready.length} ready · {toFix.length} need a fix. Lines marked in amber: look at the photo before you put them in.</p>
			<div class="wrap">
				<table>
					<thead><tr><th>On the sheet</th><th>Student</th><th>CA</th><th>Exam</th><th></th></tr></thead>
					<tbody>
						{#each rows as r (r.line)}
							<tr class:bad={blocked(r)} class:warn={!blocked(r) && r.flags.length > 0}>
								<td>{r.written}</td>
								<td>
									<select value={r.studentId ?? ''} onchange={(e) => pick(r, e.currentTarget.value)}>
										<option value="">Choose a student</option>
										{#each roster as s (s.id)}<option value={s.id}>{s.full_name}</option>{/each}
									</select>
								</td>
								<td><input inputmode="numeric" value={r.ca ?? ''} onchange={(e) => setMark(r, 'ca', e.currentTarget.value)} /></td>
								<td><input inputmode="numeric" value={r.exam ?? ''} onchange={(e) => setMark(r, 'exam', e.currentTarget.value)} /></td>
								<td class="why">{r.flags.map((f) => FLAG_TEXT[f]).join('. ')}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
			<button class="btn" type="button" onclick={apply} disabled={applying || ready.length === 0}>
				Put {ready.length} into the sheet
			</button>
		{/if}
		{#if doneNote}<p class="summary">{doneNote}</p>{/if}
	{/if}
</section>

<style>
	.paste {
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
		margin: 0.75rem 0;
	}
	.paste-toggle {
		align-self: flex-start;
		background: transparent;
		border: 1px solid var(--color-purple-light, #b9a3d6);
		color: var(--color-purple-deep, #3a1a5c);
		border-radius: 8px;
		padding: 0.5rem 0.9rem;
		font-weight: 600;
		cursor: pointer;
	}
	.steps {
		margin: 0;
		padding-left: 1.2rem;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
		font-size: 0.9rem;
	}
	textarea {
		width: 100%;
		font-family: ui-monospace, monospace;
		font-size: 0.85rem;
		padding: 0.5rem;
		border: 1px solid #ddd;
		border-radius: 8px;
	}
	.btn {
		align-self: flex-start;
		padding: 0.5rem 0.9rem;
		border: 0;
		border-radius: 8px;
		background: var(--color-purple-deep, #3a1a5c);
		color: #fff;
		font-weight: 600;
		cursor: pointer;
	}
	.btn:disabled {
		opacity: 0.4;
		cursor: not-allowed;
	}
	.summary {
		margin: 0;
		font-size: 0.85rem;
	}
	.wrap {
		overflow-x: auto;
	}
	table {
		border-collapse: collapse;
		width: 100%;
		font-size: 0.85rem;
	}
	th,
	td {
		text-align: left;
		padding: 0.3rem 0.4rem;
		border-bottom: 1px solid #eee;
		vertical-align: top;
	}
	td input {
		width: 3.5rem;
	}
	tr.bad {
		background: #fdecec;
	}
	tr.warn {
		background: #fff6dd;
	}
	.why {
		font-size: 0.75rem;
		color: #6b4a00;
	}
</style>
