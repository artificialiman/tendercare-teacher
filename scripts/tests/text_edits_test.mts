// Run:  npx tsx scripts/tests/text_edits_test.mts
// Report comments and bios written on a phone: kept on the device across a
// reload, carried in the hand-in file with their own checksum, accepted by
// the office inbox check, and merged by scripts/scores/ingest.py (the same
// checksum computed in Python). No browser, no network.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { createHash } from 'node:crypto';
import { join } from 'node:path';

class FakeStorage {
	data = new Map<string, string>();
	getItem(k: string) { return this.data.has(k) ? this.data.get(k)! : null; }
	setItem(k: string, v: string) { this.data.set(k, String(v)); }
	removeItem(k: string) { this.data.delete(k); }
	key(i: number) { return [...this.data.keys()][i] ?? null; }
	get length() { return this.data.size; }
}

const storage = new FakeStorage();
(globalThis as any).localStorage = storage;
const td = await import('../../src/lib/teacherData.ts');
let n = 0;
const fresh = async () => import(`../../src/lib/textEdits.ts?run=${++n}`);

const [a, b] = td.students;
const T = td.currentTerm.id;
const COMMENT = 'Adébáyọ̀ works steadily — keep it up.';
let passed = 0;
const test = async (name: string, fn: () => Promise<void>) => { await fn(); passed++; console.log('  ok  ', name); };

await test('a comment and a bio are saved on the phone and survive a reload', async () => {
	const te = await fresh();
	assert.equal(te.setTeacherRemark(a.id, T, `  ${COMMENT}  `), null);
	assert.equal(te.setBioText(b.id, 'Captain of the debate club.\n\n\n\nLikes chemistry.'), null);
	const again = await fresh();
	assert.equal(again.remarkEdit(a.id, T)?.teacher_remark, COMMENT);
	assert.equal(again.getBioEdits()[0].bio, 'Captain of the debate club.\n\nLikes chemistry.');
	assert.equal(td.students.find((s) => s.id === b.id)?.bio, 'Captain of the debate club.\n\nLikes chemistry.');
});

await test('an over-long comment is cut to the limit', async () => {
	const te = await fresh();
	te.setTeacherRemark(a.id, '2026-2027-T2', 'x'.repeat(900));
	assert.equal(te.remarkEdit(a.id, '2026-2027-T2')?.teacher_remark.length, te.MAX_REMARK);
	te.setTeacherRemark(a.id, '2026-2027-T2', ''); // back to automatic, still recorded
	assert.equal(te.remarkEdit(a.id, '2026-2027-T2')?.teacher_remark, '');
});

const hi = await import('../../src/lib/handIn.ts');
const hand = await hi.buildHandIn();

await test('the hand-in carries comments and bios with their own checksum', async () => {
	assert.equal(hand.remarks?.length, 2);
	assert.equal(hand.bios?.length, 1);
	assert.equal(hand.remarks?.find((r) => r.term_id === T)?.student_name, a.full_name);
	assert.ok(/^[0-9a-f]{64}$/.test(hand.text_checksum ?? ''));
	assert.equal(hi.handInEntries(hand), hand.edits.length + 3);
	assert.equal((await hi.readScoresFile(JSON.stringify(hand))).ok, true);
	const bad = structuredClone(hand);
	bad.remarks![0].teacher_remark = 'changed on the way';
	assert.equal((await hi.readScoresFile(JSON.stringify(bad))).ok, false);
});

const inbox = await import('../../src/lib/server/inbox.ts');

await test('the office inbox accepts it, and accepts comments with no scores', async () => {
	const ok = inbox.checkScoresFile(JSON.parse(JSON.stringify(hand)));
	assert.equal(ok.ok, true, ok.problem);
	assert.equal(ok.entries, hi.handInEntries(hand));
	const bad = structuredClone(hand);
	bad.bios![0].bio = 'changed';
	assert.equal(inbox.checkScoresFile(bad).ok, false);
	const commentsOnly = { ...structuredClone(hand), edits: [], checksum: createHash('sha256').update('[]').digest('hex') };
	const c = inbox.checkScoresFile(commentsOnly);
	assert.equal(c.ok, true, c.problem);
	assert.equal(c.entries, 3);
	const nothing = { ...commentsOnly, remarks: [], bios: [], text_checksum: createHash('sha256').update('{"remarks":[],"bios":[]}').digest('hex') };
	assert.equal(inbox.checkScoresFile(nothing).ok, false);
});

await test('ingest.py merges them: same checksum in Python, comment and bio written', async () => {
	const dir = mkdtempSync(join(tmpdir(), 'tc-text-'));
	const file = join(dir, 'hand.json');
	writeFileSync(file, JSON.stringify(hand, null, 1));
	const out = execFileSync('python3', ['scripts/scores/ingest.py', file], {
		env: { ...process.env, TENDERCARE_SCORES_DIR: dir }, encoding: 'utf8'
	});
	// The T2 comment is refused: that term does not exist in this build yet.
	assert.match(out, /comments applied 1, bios applied 1/);
	assert.match(out, /REJECT .* comment 2026-2027-T2: unknown term/);
	const ov = JSON.parse(readFileSync(join(dir, 'remark_overrides.json'), 'utf8'));
	assert.equal(ov.terms[T][a.id].teacher_remark, COMMENT);
	assert.equal(ov.terms['2026-2027-T2'], undefined);
	const roster = JSON.parse(readFileSync(join(dir, 'students.json'), 'utf8'));
	assert.equal(roster.students.find((s: any) => s.id === b.id).bio, 'Captain of the debate club.\n\nLikes chemistry.');
	// The same file again changes nothing.
	const again = execFileSync('python3', ['scripts/scores/ingest.py', file], {
		env: { ...process.env, TENDERCARE_SCORES_DIR: dir }, encoding: 'utf8'
	});
	assert.match(again, /comments applied 0, bios applied 0/);
	// A file whose comments were altered is refused whole.
	const bad = structuredClone(hand);
	bad.remarks![0].teacher_remark = 'altered';
	writeFileSync(join(dir, 'bad.json'), JSON.stringify(bad));
	let refused = false;
	try {
		execFileSync('python3', ['scripts/scores/ingest.py', join(dir, 'bad.json')], { env: { ...process.env, TENDERCARE_SCORES_DIR: dir }, encoding: 'utf8' });
	} catch (e: any) {
		refused = /COMMENTS CHECKSUM MISMATCH/.test(e.stdout);
	}
	assert.ok(refused);
	// A later "use the automatic comment" replaces the teacher's comment with an empty one.
	const te = await import('../../src/lib/textEdits.ts'); // the same copy handIn.ts uses
	te.setTeacherRemark(a.id, T, '', new Date(Date.now() + 1000).toISOString());
	const later = await hi.buildHandIn();
	writeFileSync(join(dir, 'later.json'), JSON.stringify(later));
	execFileSync('python3', ['scripts/scores/ingest.py', join(dir, 'later.json')], { env: { ...process.env, TENDERCARE_SCORES_DIR: dir }, encoding: 'utf8' });
	assert.equal(JSON.parse(readFileSync(join(dir, 'remark_overrides.json'), 'utf8')).terms[T][a.id].teacher_remark, '');
});

console.log(`\n${passed} passed`);
