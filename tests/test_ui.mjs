// Vitesses lisibles de web/ui.js : seules les vraies vitesses changent, jamais un nombre seul (bug de la custom5)
import fs from 'node:fs';
const l = fs.readFileSync(new URL('../web/ui.js', import.meta.url), 'utf8').match(/^function speed.*$/m)[0];
const speed = new Function(l + ' return speed;')();
const T = { '10Full': '10 Mb/s', '100Half': '100 Mb/s Half', '1000Full': '1 Gb/s', '2.5G Full': '2.5 Gb/s', '10GFull': '10 Gb/s', '10G Full': '10 Gb/s' };
for (const x of ['0', '1', '20', '4662', '53.10', '226', '12. 5', '6', 'Auto', 'Link Down', '-', '']) T[x] = x;
let ko = 0; for (const [a, b] of Object.entries(T)) if (speed(a) !== b) { ko++; console.log('ECHEC', a, '->', speed(a), 'attendu', b); }
console.log(Object.keys(T).length + ' contrôles, ' + ko + ' échec(s)'); process.exit(ko ? 1 : 0);
