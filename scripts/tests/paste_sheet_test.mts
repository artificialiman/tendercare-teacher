import { readPasted, claudePrompt } from '../../src/lib/pasteSheet.ts';
const roster = [
 ['TCH-2025-280','Emmanuel Annabel'],['TCH-2025-299','Sanyaolu Kehinde'],['TCH-2025-300','Sanyaolu Taiwo'],
 ['TCH-2025-284','Itama Daniel'],['TCH-2025-279','Eke Erica'],['TCH-2026-113','Audu Vanessa'],['TCH-2025-302','Sunny Mary']
].map(([id, full_name]) => ({ id, full_name }));
const pasted = `\`\`\`
row,name,ca,exam,total,unsure
1,Emmanuel Annabel,22,46,68,no
2,Sanyaolu Kehinde Daniel,28,52,80,no
3,Itama Danial,20,37,,no
4,Eke Erica,22,45,60,no
5,Sanyaolu,22,,,yes
6,Audu Vanesa,19,48,,no
7,Sunny Mary,35,,,no
8,Okoro Bright,10,20,,no
9,Eke Erica,11,,,no
\`\`\``;
for (const r of readPasted(pasted, roster, 30, 70)) console.log(r.line, r.written.padEnd(26), r.studentId, r.ca, r.exam, r.flags.join(' '));
console.log(claudePrompt({ classLabel: 'SS3 Sci', subjectName: 'Agriculture', maxCA: 30, maxExam: 70, names: ['A B'] }).split('\n').length, 'prompt lines');
