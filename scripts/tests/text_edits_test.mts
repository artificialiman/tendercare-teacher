// Run:  npx tsx scripts/tests/text_edits_test.mts
// Student bios written on a phone: kept on the device across a reload,
// carried in the hand-in file with their own checksum, accepted by the office
// inbox check, and merged by scripts/scores/ingest.py (the same checksum
// computed in Python). Report comments are never carried: they are automatic.
// No browser, no network.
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
const BIO = 'Adébáyọ̀ captains the debate club.\n\n\n\nLikes chemistry.';
const BIO_CLEAN = 'Adébáyọ̀ captains the debate club.\n\nLikes chemistry.';
let passed = 0;
const test = async (name: string, fn: () => Promise<void>) => { await fn(); passed++; console.log('  ok  ', name); };
const run = (file: string, dir: string) =>
	execFileSync('python3', ['scripts/scores/ingest.py', file], { env: { ...process.env, TENDERCARE_SCORES_DIR: dir }, encoding: 'utf8' });

await test('bios are saved on the phone and survive a reload', async () => {
	const te = await fresh();
	assert.equal(te.setBioText(b.id, `  ${BIO}  `), null);
	assert.equal(te.setBioText(a.id, 'x'.repeat(900)), null);
	const again = await fresh();
	assert.equal(again.getBioEdits().find((e) => e.student_id === b.id)?.bio, BIO_CLEAN);
	assert.equal(again.getBioEdits().find((e) => e.student_id === a.id)?.bio.length, te.MAX_BIO);
	assert.equal(td.students.find((s) => s.id === b.id)?.bio, BIO_CLEAN);
});

const hi = await import('../../src/lib/handIn.ts');
const hand = await hi.buildHandIn();

await test('the hand-in carries bios with their own checksum and no comments', async () => {
	assert.equal(hand.bios?.length, 2);
	assert.equal(hand.bios?.find((r) => r.student_id === b.id)?.student_name, b.full_name);
	assert.equal('remarks' in hand, false);
	assert.ok(/^[0-9a-f]{64}$/.test(hand.bio_checksum ?? ''));
	assert.equal(hi.handInEntries(hand), hand.edits.length + 2);
	assert.equal((await hi.readScoresFile(JSON.stringify(hand))).ok, true);
	const bad = structuredClone(hand);
	bad.bios![0].bio = 'changed on the way';
	assert.equal((await hi.readScoresFile(JSON.stringify(bad))).ok, false);
});

const inbox = await import('../../src/lib/server/inbox.ts');

await test('the office inbox accepts it, and accepts bios with no scores', async () => {
	const ok = inbox.checkScoresFile(JSON.parse(JSON.stringify(hand)));
	assert.equal(ok.ok, true, ok.problem);
	assert.equal(ok.entries, hi.handInEntries(hand));
	const bad = structuredClone(hand);
	bad.bios![0].bio = 'changed';
	assert.equal(inbox.checkScoresFile(bad).ok, false);
	const biosOnly = { ...structuredClone(hand), edits: [], checksum: createHash('sha256').update('[]').digest('hex') };
	const c = inbox.checkScoresFile(biosOnly);
	assert.equal(c.ok, true, c.problem);
	assert.equal(c.entries, 2);
	const nothing = { ...biosOnly, bios: [], bio_checksum: createHash('sha256').update('[]').digest('hex') };
	assert.equal(inbox.checkScoresFile(nothing).ok, false);
});

await test('ingest.py merges them with the same checksum in Python, once', async () => {
	const dir = mkdtempSync(join(tmpdir(), 'tc-text-'));
	const file = join(dir, 'hand.json');
	writeFileSync(file, JSON.stringify(hand, null, 1));
	assert.match(run(file, dir), /bios applied 2/);
	const roster = JSON.parse(readFileSync(join(dir, 'students.json'), 'utf8'));
	assert.equal(roster.students.find((s: any) => s.id === b.id).bio, BIO_CLEAN);
	assert.match(run(file, dir), /bios applied 0/);
	// A file whose bios were altered is refused whole.
	const bad = structuredClone(hand);
	bad.bios![0].bio = 'altered';
	writeFileSync(join(dir, 'bad.json'), JSON.stringify(bad));
	let refused = false;
	try {
		run(join(dir, 'bad.json'), dir);
	} catch (e: any) {
		refused = /BIOS CHECKSUM MISMATCH/.test(e.stdout);
	}
	assert.ok(refused);
	// A later empty bio clears it.
	const te = await import('../../src/lib/textEdits.ts'); // the same copy handIn.ts uses
	te.setBioText(b.id, '', new Date(Date.now() + 1000).toISOString());
	writeFileSync(join(dir, 'later.json'), JSON.stringify(await hi.buildHandIn()));
	run(join(dir, 'later.json'), dir);
	assert.equal(JSON.parse(readFileSync(join(dir, 'students.json'), 'utf8')).students.find((s: any) => s.id === b.id).bio, undefined);
});

console.log(`\n${passed} passed`);
