// ============================================================================
// Words a teacher writes on this phone: the class teacher's comment on a
// report sheet, and a student's bio.
//
// Kept in their own record (tc_text_edits), apart from the roster record, for
// the same reason typed scores are: the roster record is dropped whenever a new
// build of the app ships, and these words must survive that until the office
// has them. Each entry carries the time it was written, so the same comment
// written on two phones resolves to the newest one -- on the phone, in a
// restored file, and in the office release (scripts/scores/ingest.py).
//
// Nothing here goes to the portal by itself. The words ride in the next
// hand-in; the office reads them in the admin Inbox and approves them; the
// release writes them into the repository:
//   comments -> scripts/report-pipeline/remark_overrides.json
//   bios     -> scripts/roster/students.json (field "bio")
// ============================================================================

import { students } from './teacherData';

const KEY = 'tc_text_edits';

/** Longest class teacher's comment kept (characters). Report sheets have room for about this much. */
export const MAX_REMARK = 400;
/** Longest bio kept (characters). */
export const MAX_BIO = 600;

export interface RemarkEdit {
	student_id: string;
	term_id: string;
	/** The class teacher's comment as written. Empty = go back to the automatic comment. */
	teacher_remark: string;
	at: string;
}

export interface BioEdit {
	student_id: string;
	/** Empty = no bio. */
	bio: string;
	at: string;
}

interface TextRecord {
	remarks: RemarkEdit[];
	bios: BioEdit[];
}

const remarkEdits = new Map<string, RemarkEdit>();
const bioEdits = new Map<string, BioEdit>();
const rKey = (student: string, term: string) => `${student}|${term}`;

const ID = /^[A-Za-z0-9._-]{1,64}$/;
const TERM = /^\d{4}-\d{4}-T[123]$/;

/** Collapses runs of spaces and trims; keeps paragraph breaks in a bio. */
export function cleanText(s: string, max: number): string {
	return s
		.replace(/\r\n?/g, '\n')
		.split('\n')
		.map((l) => l.replace(/[ \t]+/g, ' ').trim())
		.join('\n')
		.replace(/\n{3,}/g, '\n\n')
		.trim()
		.slice(0, max);
}

function sanitizeRemark(x: any): RemarkEdit | null {
	if (!x || typeof x !== 'object') return null;
	if (!ID.test(String(x.student_id)) || !TERM.test(String(x.term_id))) return null;
	if (typeof x.teacher_remark !== 'string' || typeof x.at !== 'string') return null;
	return { student_id: x.student_id, term_id: x.term_id, teacher_remark: cleanText(x.teacher_remark, MAX_REMARK), at: x.at };
}

function sanitizeBio(x: any): BioEdit | null {
	if (!x || typeof x !== 'object') return null;
	if (!ID.test(String(x.student_id))) return null;
	if (typeof x.bio !== 'string' || typeof x.at !== 'string') return null;
	return { student_id: x.student_id, bio: cleanText(x.bio, MAX_BIO), at: x.at };
}

function hasStorage(): boolean {
	try {
		return typeof localStorage !== 'undefined';
	} catch {
		return false;
	}
}

function read(): TextRecord | null {
	if (!hasStorage()) return null;
	for (const k of [KEY, `${KEY}_bak`]) {
		const raw = localStorage.getItem(k);
		if (!raw) continue;
		try {
			return JSON.parse(raw);
		} catch {
			try {
				if (!localStorage.getItem(`${KEY}_corrupt`)) localStorage.setItem(`${KEY}_corrupt`, raw);
			} catch {
				/* nothing more can be done */
			}
		}
	}
	return null;
}

/** Saves and reads back. Returns an error message, or null when the phone kept it. */
function save(): string | null {
	if (!hasStorage()) return 'This browser cannot save on the phone';
	const json = JSON.stringify({ remarks: [...remarkEdits.values()], bios: [...bioEdits.values()] } satisfies TextRecord);
	try {
		const prev = localStorage.getItem(KEY);
		if (prev) {
			try {
				localStorage.setItem(`${KEY}_bak`, prev);
			} catch {
				/* the real write is still tried */
			}
		}
		localStorage.setItem(KEY, json);
		if (localStorage.getItem(KEY) !== json) return 'The phone did not keep the saved words';
		return null;
	} catch (e) {
		const name = (e as { name?: string })?.name;
		return name === 'QuotaExceededError' ? 'This phone is out of storage space for the app' : 'Saving on this phone failed';
	}
}

/** Lays saved bios over the shipped roster, so a bio written here shows after a new build ships. */
function applyBios(): void {
	const byId = new Map(students.map((s) => [s.id, s]));
	for (const b of bioEdits.values()) {
		const s = byId.get(b.student_id);
		if (s) s.bio = b.bio || null;
	}
}

function load(): void {
	const rec = read();
	if (!rec) return;
	for (const r of Array.isArray(rec.remarks) ? rec.remarks : []) {
		const e = sanitizeRemark(r);
		if (e) remarkEdits.set(rKey(e.student_id, e.term_id), e);
	}
	for (const b of Array.isArray(rec.bios) ? rec.bios : []) {
		const e = sanitizeBio(b);
		if (e) bioEdits.set(e.student_id, e);
	}
	applyBios();
}

load();

export function getRemarkEdits(): RemarkEdit[] {
	return [...remarkEdits.values()].map((e) => ({ ...e }));
}

export function getBioEdits(): BioEdit[] {
	return [...bioEdits.values()].map((e) => ({ ...e }));
}

/** The comment written on this phone for a student and term, if any. */
export function remarkEdit(studentId: string, termId: string): RemarkEdit | undefined {
	return remarkEdits.get(rKey(studentId, termId));
}

/** Records the class teacher's comment. Empty text means "use the automatic comment". */
export function setTeacherRemark(studentId: string, termId: string, text: string, at = new Date().toISOString()): string | null {
	remarkEdits.set(rKey(studentId, termId), { student_id: studentId, term_id: termId, teacher_remark: cleanText(text, MAX_REMARK), at });
	return save();
}

/** Records a student's bio. Empty text clears it. */
export function setBioText(studentId: string, text: string, at = new Date().toISOString()): string | null {
	const e: BioEdit = { student_id: studentId, bio: cleanText(text, MAX_BIO), at };
	bioEdits.set(studentId, e);
	applyBios();
	return save();
}

/** A student erased for good takes their comments and bio with them. */
export function forgetTextEditsFor(studentId: string): void {
	let changed = bioEdits.delete(studentId);
	for (const [k, e] of remarkEdits) {
		if (e.student_id === studentId) {
			remarkEdits.delete(k);
			changed = true;
		}
	}
	if (changed) save();
}

/** Number of comments and bios written after the given time ('' = all). */
export function textChangesSince(since: string): number {
	let n = 0;
	for (const e of remarkEdits.values()) if (e.at > since) n++;
	for (const e of bioEdits.values()) if (e.at > since) n++;
	return n;
}

/** Folds comments and bios from a restored file into this phone; newest written wins. */
export function mergeTextEdits(remarks: unknown, bios: unknown): { applied: number; error: string | null } {
	let applied = 0;
	for (const raw of Array.isArray(remarks) ? remarks : []) {
		const e = sanitizeRemark(raw);
		if (!e) continue;
		const cur = remarkEdits.get(rKey(e.student_id, e.term_id));
		if (cur && cur.at >= e.at) continue;
		remarkEdits.set(rKey(e.student_id, e.term_id), e);
		applied++;
	}
	for (const raw of Array.isArray(bios) ? bios : []) {
		const e = sanitizeBio(raw);
		if (!e) continue;
		const cur = bioEdits.get(e.student_id);
		if (cur && cur.at >= e.at) continue;
		bioEdits.set(e.student_id, e);
		applied++;
	}
	if (applied === 0) return { applied, error: null };
	applyBios();
	return { applied, error: save() };
}
