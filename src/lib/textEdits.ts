// ============================================================================
// Student bios written on this phone.
//
// Kept in their own record (tc_text_edits), apart from the roster record, for
// the same reason typed scores are: the roster record is dropped whenever a new
// build of the app ships, and a bio must survive that until the office has it.
// Each entry carries the time it was written, so the same bio written on two
// phones resolves to the newest one -- on the phone, in a restored file, and in
// the office release (scripts/scores/ingest.py).
//
// A bio rides in the next hand-in; the office approves it in the admin Inbox;
// the release writes it to scripts/roster/students.json (field "bio").
//
// Report comments are not written here: they are automatic
// (scripts/report-pipeline/comments.py).
// ============================================================================

import { students } from './teacherData';

const KEY = 'tc_text_edits';

/** Longest bio kept (characters). */
export const MAX_BIO = 600;

export interface BioEdit {
	student_id: string;
	/** Empty = no bio. */
	bio: string;
	at: string;
}

interface TextRecord {
	bios: BioEdit[];
}

const bioEdits = new Map<string, BioEdit>();

const ID = /^[A-Za-z0-9._-]{1,64}$/;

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
	const json = JSON.stringify({ bios: [...bioEdits.values()] } satisfies TextRecord);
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
	for (const b of Array.isArray(rec.bios) ? rec.bios : []) {
		const e = sanitizeBio(b);
		if (e) bioEdits.set(e.student_id, e);
	}
	applyBios();
}

load();

export function getBioEdits(): BioEdit[] {
	return [...bioEdits.values()].map((e) => ({ ...e }));
}

/** Records a student's bio. Empty text clears it. */
export function setBioText(studentId: string, text: string, at = new Date().toISOString()): string | null {
	const e: BioEdit = { student_id: studentId, bio: cleanText(text, MAX_BIO), at };
	bioEdits.set(studentId, e);
	applyBios();
	return save();
}

/** A student erased for good takes their bio with them. */
export function forgetTextEditsFor(studentId: string): void {
	if (bioEdits.delete(studentId)) save();
}

/** Number of bios written after the given time ('' = all). */
export function textChangesSince(since: string): number {
	let n = 0;
	for (const e of bioEdits.values()) if (e.at > since) n++;
	return n;
}

/** Folds bios from a restored file into this phone; newest written wins. */
export function mergeTextEdits(bios: unknown): { applied: number; error: string | null } {
	let applied = 0;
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
