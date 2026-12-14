import { json, type RequestHandler } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import { checkScoresFile, commitToInbox, MAX_BYTES } from '$lib/server/inbox';

export const prerender = false;

// POST /api/inbox -- body: a scores file exactly as handIn.ts builds it.
// Settings (Vercel environment variables, never in the repo):
//   INBOX_GITHUB_TOKEN  fine-grained token: Contents read/write on this repository only
//   INBOX_REPO          owner/name, default artificialiman/tendercare-teacher
//   INBOX_BRANCH        default main
//   HANDIN_CODE         optional staff code; when set, phones must send it
export const POST: RequestHandler = async ({ request }) => {
	if (!env.INBOX_GITHUB_TOKEN) return json({ ok: false, problem: 'The office inbox is not switched on yet. Use Send scores file instead.' }, { status: 503 });
	if (env.HANDIN_CODE && request.headers.get('x-handin-code')?.trim() !== env.HANDIN_CODE.trim())
		return json({ ok: false, problem: 'Wrong staff code.', needsCode: true }, { status: 403 });

	const text = await request.text();
	if (text.length > MAX_BYTES) return json({ ok: false, problem: 'The file is too large to be a scores file.' }, { status: 413 });
	let body: unknown;
	try {
		body = JSON.parse(text);
	} catch {
		return json({ ok: false, problem: 'The file was damaged on the way. Please try again.' }, { status: 400 });
	}
	const check = checkScoresFile(body);
	if (!check.ok || !check.name) return json({ ok: false, problem: check.problem }, { status: 400 });

	const who = String((body as { teacher?: { name?: string } }).teacher?.name ?? 'a teacher').slice(0, 60);
	try {
		const path = await commitToInbox(
			{ token: env.INBOX_GITHUB_TOKEN, repo: env.INBOX_REPO || 'artificialiman/tendercare-teacher', branch: env.INBOX_BRANCH || 'main' },
			check.name,
			JSON.stringify(body, null, 1) + '\n',
			`Inbox: scores handed in by ${who} (${check.entries} entries)`
		);
		return json({ ok: true, path, entries: check.entries });
	} catch (e) {
		return json({ ok: false, problem: (e as Error).message + '. Nothing was handed in; please try again.' }, { status: 502 });
	}
};
