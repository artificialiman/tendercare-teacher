// "Read with Claude": a class teacher photographs a record sheet in their own
// free Claude app, sends the prompt below with it, and pastes Claude's answer
// here. Nothing is sent anywhere by this file; it only builds the prompt and
// checks the pasted answer against this class's roster before anything is
// written to the sheet. Pure functions, no app imports, so they can be tested.

export interface RosterName {
	id: string;
	full_name: string;
}

export type Flag =
	| 'no-match'
	| 'two-match'
	| 'twice'
	| 'ca-high'
	| 'exam-high'
	| 'not-number'
	| 'total'
	| 'unsure';

export const FLAG_TEXT: Record<Flag, string> = {
	'no-match': 'No student on this class list has that name',
	'two-match': 'Two students on the class list fit that name',
	twice: 'This student appears on two lines',
	'ca-high': 'CA is above the maximum',
	'exam-high': 'Exam is above the maximum',
	'not-number': 'A mark is not a number',
	total: 'CA + Exam does not equal the total written on the sheet',
	unsure: 'Claude could not read part of this line clearly'
};

export interface PastedRow {
	line: number;
	written: string;
	studentId: string | null;
	ca: number | null;
	exam: number | null;
	total: number | null;
	flags: Flag[];
}

export function claudePrompt(o: {
	classLabel: string;
	subjectName: string;
	maxCA: number;
	maxExam: number;
	names: string[];
}): string {
	return [
		`This photo is a Tendercare record sheet: ${o.subjectName}, ${o.classLabel}.`,
		`CA is out of ${o.maxCA} and Exam is out of ${o.maxExam}.`,
		'Read every student line and reply with CSV only, nothing before or after it, in exactly this form:',
		'row,name,ca,exam,total,unsure',
		'Rules:',
		'- One line per student, in the order on the sheet; row is the S/N number.',
		'- name: use the exact spelling from the class list below for the student the handwriting matches.',
		'- ca, exam, total: the number written, or leave empty if that box is empty.',
		'- A mark written beside a different line than its name: give it to the line it is level with, and put yes in unsure.',
		'- unsure: yes if any part of the line is hard to read, otherwise no.',
		'- Do not guess a missing mark and do not work out a total that is not written.',
		'Class list:',
		...o.names.map((n) => `- ${n}`)
	].join('\n');
}

function tokens(s: string): string[] {
	return s
		.toLowerCase()
		.normalize('NFKD')
		.replace(/[^a-z\s-]/g, ' ')
		.split(/[\s-]+/)
		.filter((t) => t.length > 1);
}

function near(a: string, b: string): boolean {
	if (a === b) return true;
	if (Math.min(a.length, b.length) < 4 || Math.abs(a.length - b.length) > 1) return false;
	// one letter added, removed or changed
	let i = 0,
		j = 0,
		edits = 0;
	while (i < a.length && j < b.length) {
		if (a[i] === b[j]) {
			i++;
			j++;
			continue;
		}
		if (++edits > 1) return false;
		if (a.length > b.length) i++;
		else if (b.length > a.length) j++;
		else {
			i++;
			j++;
		}
	}
	return edits + (a.length - i) + (b.length - j) <= 1;
}

/** The roster student whose name shares the most words with what was written. */
export function matchName(written: string, roster: RosterName[]): { id: string | null; flag?: Flag } {
	const w = tokens(written);
	if (w.length === 0) return { id: null, flag: 'no-match' };
	let best = 0;
	let ids: string[] = [];
	for (const s of roster) {
		const r = tokens(s.full_name);
		const score = r.filter((t) => w.some((x) => near(x, t))).length;
		if (score > best) {
			best = score;
			ids = [s.id];
		} else if (score === best && score > 0) ids.push(s.id);
	}
	if (best === 0) return { id: null, flag: 'no-match' };
	if (ids.length > 1) return { id: null, flag: 'two-match' };
	return { id: ids[0] };
}

function mark(cell: string | undefined): { v: number | null; bad: boolean } {
	const t = (cell ?? '').trim();
	if (t === '' || t === '-') return { v: null, bad: false };
	if (!/^\d{1,3}(\.\d+)?$/.test(t)) return { v: null, bad: true };
	return { v: Number(t), bad: false };
}

function splitLine(line: string): string[] {
	const sep = line.includes('\t') ? '\t' : line.includes(';') && !line.includes(',') ? ';' : ',';
	const out: string[] = [];
	let cur = '',
		q = false;
	for (const ch of line) {
		if (ch === '"') q = !q;
		else if (ch === sep && !q) {
			out.push(cur);
			cur = '';
		} else cur += ch;
	}
	out.push(cur);
	return out.map((c) => c.trim());
}

/** Reads Claude's pasted CSV and checks each line against the class roster. */
export function readPasted(text: string, roster: RosterName[], maxCA: number, maxExam: number): PastedRow[] {
	const lines = text
		.split(/\r?\n/)
		.map((l) => l.trim())
		.filter((l) => l && !l.startsWith('```'));
	const rows: PastedRow[] = [];
	for (const [n, l] of lines.entries()) {
		const c = splitLine(l);
		if (/^(row|s\/?n)$/i.test(c[0]) || /^name$/i.test(c[1] ?? '')) continue; // header
		if (c.length < 3) continue;
		const written = c[1] ?? '';
		const m = matchName(written, roster);
		const ca = mark(c[2]);
		const exam = mark(c[3]);
		const total = mark(c[4]);
		const flags: Flag[] = [];
		if (m.flag) flags.push(m.flag);
		if (ca.bad || exam.bad || total.bad) flags.push('not-number');
		if (ca.v !== null && ca.v > maxCA) flags.push('ca-high');
		if (exam.v !== null && exam.v > maxExam) flags.push('exam-high');
		if (total.v !== null && ca.v !== null && exam.v !== null && Math.abs(ca.v + exam.v - total.v) > 0.01) flags.push('total');
		if (/^y/i.test(c[5] ?? '')) flags.push('unsure');
		rows.push({ line: n + 1, written, studentId: m.id, ca: ca.v, exam: exam.v, total: total.v, flags });
	}
	const seen = new Map<string, PastedRow>();
	for (const r of rows) {
		if (!r.studentId) continue;
		const first = seen.get(r.studentId);
		if (first) {
			if (!first.flags.includes('twice')) first.flags.push('twice');
			r.flags.push('twice');
		} else seen.set(r.studentId, r);
	}
	return rows;
}

/** Flags that stop a line from going into the sheet until the teacher fixes it. */
export const BLOCKING: Flag[] = ['no-match', 'two-match', 'twice', 'ca-high', 'exam-high', 'not-number'];
