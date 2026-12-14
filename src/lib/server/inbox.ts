// ============================================================================
// The office inbox: a teacher's "Hand in to the office" lands here.
//
// The server never touches the school record. It only checks that the file is
// whole and well-formed, then commits it to inbox/pending/ in this repository.
// The office looks at it in the admin app (Inbox page) and approves or rejects
// it; an approved file is merged by scripts/scores/ingest.py in the release
// workflow (.github/workflows/release.yml), exactly as the tech team did by
// hand. No database is involved.
// ============================================================================

import { createHash } from 'node:crypto';

/** A scores file is a few KB per sheet; anything near this is not a real hand-in. */
export const MAX_BYTES = 400_000;
const MAX_EDITS = 6000;

export interface InboxCheck {
	ok: boolean;
	problem?: string;
	/** Name the file is stored under in inbox/pending/. */
	name?: string;
	entries?: number;
}

const ID = /^[A-Za-z0-9._-]{1,64}$/;

function slug(s: unknown, fallback: string): string {
	const v = String(s ?? '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40);
	return v || fallback;
}

function stamp(d: Date): string {
	const p = (n: number) => String(n).padStart(2, '0');
	return `${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}-${p(d.getUTCHours())}${p(d.getUTCMinutes())}${p(d.getUTCSeconds())}`;
}

function sha256Hex(text: string): string {
	return createHash('sha256').update(text).digest('hex');
}

function score(v: unknown): boolean {
	return v === undefined || v === null || (typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 100);
}

/**
 * Checks a scores file exactly as the phone made it (handIn.ts buildHandIn).
 * The checksum is SHA-256 of JSON.stringify(edits) -- the same string the
 * phone hashed, so a file cut short or altered on the way is refused whole.
 */
export function checkScoresFile(body: unknown, now: Date = new Date()): InboxCheck {
	const f = body as Record<string, unknown> | null;
	if (!f || typeof f !== 'object') return { ok: false, problem: 'Not a scores file.' };
	if (f.format !== 'tendercare-scores' || f.version !== 1) return { ok: false, problem: 'Not a Tendercare scores file.' };
	if (typeof f.termId !== 'string' || !/^\d{4}-\d{4}-T[123]$/.test(f.termId)) return { ok: false, problem: 'The file has no term.' };
	const edits = f.edits;
	if (!Array.isArray(edits)) return { ok: false, problem: 'The file holds no scores.' };
	const text = checkText(f);
	if (typeof text === 'string') return { ok: false, problem: text };
	if (edits.length === 0 && text === 0) return { ok: false, problem: 'The file holds no scores or comments.' };
	if (edits.length > MAX_EDITS) return { ok: false, problem: 'The file holds more scores than any one phone could type.' };
	if (typeof f.checksum !== 'string' || sha256Hex(JSON.stringify(edits)) !== f.checksum)
		return { ok: false, problem: 'The file was damaged on the way. Nothing was handed in; please try again.' };
	for (const e of edits as Record<string, unknown>[]) {
		if (!e || typeof e !== 'object') return { ok: false, problem: 'The file has an unreadable entry.' };
		if (!ID.test(String(e.student_id)) || !ID.test(String(e.subject_id)) || !ID.test(String(e.term_id)))
			return { ok: false, problem: 'The file has an entry with no student or subject.' };
		if (!score(e.ca) || !score(e.exam)) return { ok: false, problem: 'The file has a score outside 0 to 100.' };
	}
	const teacher = (f.teacher ?? {}) as Record<string, unknown>;
	const name = `${stamp(now)}-scores-${slug(teacher.name, 'teacher')}-${slug(f.device, 'phone').slice(0, 12)}.json`;
	return { ok: true, name, entries: edits.length + text };
}

const MAX_TEXT_ENTRIES = 2000;
const TERM = /^\d{4}-\d{4}-T[123]$/;

/**
 * Comments and bios ride in the same file (textEdits.ts). Their checksum is
 * SHA-256 of JSON.stringify({ remarks, bios }), as the phone made it.
 * Returns how many there are, or what is wrong.
 */
function checkText(f: Record<string, unknown>): number | string {
	if (f.remarks === undefined && f.bios === undefined && f.text_checksum === undefined) return 0;
	const remarks = f.remarks ?? [];
	const bios = f.bios ?? [];
	if (!Array.isArray(remarks) || !Array.isArray(bios)) return 'The comments in the file cannot be read.';
	if (remarks.length + bios.length > MAX_TEXT_ENTRIES) return 'The file holds more comments than one phone could write.';
	if (typeof f.text_checksum !== 'string' || sha256Hex(JSON.stringify({ remarks, bios })) !== f.text_checksum)
		return 'The comments were damaged on the way. Nothing was handed in; please try again.';
	for (const r of remarks as Record<string, unknown>[]) {
		if (!r || !ID.test(String(r.student_id)) || !TERM.test(String(r.term_id)) || typeof r.teacher_remark !== 'string' || r.teacher_remark.length > 400)
			return 'The file has a comment with no student, or one that is too long.';
	}
	for (const b of bios as Record<string, unknown>[]) {
		if (!b || !ID.test(String(b.student_id)) || typeof b.bio !== 'string' || b.bio.length > 600)
			return 'The file has a bio with no student, or one that is too long.';
	}
	return remarks.length + bios.length;
}

export interface GitHubTarget {
	token: string;
	repo: string; // owner/name
	branch: string;
}

/** Commits one file into inbox/pending/ through GitHub's contents API. */
export async function commitToInbox(t: GitHubTarget, name: string, text: string, message: string): Promise<string> {
	const path = `inbox/pending/${name}`;
	const res = await fetch(`https://api.github.com/repos/${t.repo}/contents/${path}`, {
		method: 'PUT',
		headers: {
			authorization: `Bearer ${t.token}`,
			accept: 'application/vnd.github+json',
			'x-github-api-version': '2022-11-28',
			'content-type': 'application/json',
			'user-agent': 'tendercare-teacher-inbox'
		},
		body: JSON.stringify({ message, branch: t.branch, content: Buffer.from(text, 'utf8').toString('base64') })
	});
	if (!res.ok) throw new Error(`GitHub refused the hand-in (${res.status})`);
	return path;
}
