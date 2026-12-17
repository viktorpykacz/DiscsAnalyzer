// Zlecenie zadania dla Antigravity CLI (agy, Gemini) w osobnym git worktree. Zasady: docs/orkiestracja.md
// node tools/zlec-gemini.mjs --zadanie T1 --opis tools/zlecenia/T1.md --pliki "tests/test_utils.py"
//   [--model gemini-4-carbon-high] [--poprawki 1] [--limit 30m] [--min-limit 15]
// node tools/zlec-gemini.mjs --zadanie T1 --sprzataj   (po odbiorze)
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, cpSync, writeFileSync, appendFileSync, rmSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, basename } from 'node:path';

const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) =>
    a.startsWith('--') ? [...acc, [a.slice(2), all[i + 1]?.startsWith('--') || all[i + 1] === undefined ? 'tak' : all[i + 1]]] : acc, []));
const fail = msg => { console.error('BŁĄD: ' + msg); process.exit(1); };
for (const k of args.sprzataj ? ['zadanie'] : ['zadanie', 'opis', 'pliki']) if (!args[k]) fail(`brak --${k}`);
if (!/^[\w.-]+$/.test(args.zadanie)) fail('nazwa zadania: tylko litery, cyfry, kropka, myślnik');

// Python z wyjściem UTF-8 i bez __pycache__ w worktree - wynik czyta skrypt
const env = { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONDONTWRITEBYTECODE: '1', PYTHONUTF8: '1' };
const run = (cmd, argv, opts = {}) => {
    const r = spawnSync(cmd, argv, { encoding: 'utf8', maxBuffer: 64 << 20, shell: false, env, ...opts });
    return { code: r.status ?? 1, out: (r.stdout || '') + (r.stderr || ''), error: r.error };
};
const git = (cwd, ...a) => run('git', ['-c', 'safe.directory=*', '-C', cwd, ...a]);
const root = git('.', 'rev-parse', '--show-toplevel').out.trim().replace(/\//g, '\\');
if (!root) fail('to nie jest repozytorium git');

// Po odbiorze: --sprzataj usuwa worktree i gałąź. Piaskownica agy zostawia w nich blokadę usuwania (ACL), stąd icacls.
if (args.sprzataj) {
    const wt = join(homedir(), '.agy-worktrees', basename(root), args.zadanie), meta = join(root, '.git', 'worktrees', args.zadanie);
    for (const d of [wt, meta]) if (existsSync(d)) { run('icacls', [d, '/reset', '/T', '/C', '/Q']); run('attrib', ['-R', join(d, '*'), '/S', '/D']); }
    console.log(git(root, 'worktree', 'remove', '--force', wt).out.trim() || 'worktree usunięty');
    if (existsSync(wt)) rmSync(wt, { recursive: true, force: true });
    if (existsSync(meta)) rmSync(meta, { recursive: true, force: true });
    git(root, 'worktree', 'prune');
    console.log(git(root, 'branch', '-D', `agy/${args.zadanie}`).out.trim());
    process.exit(0);
}

const model = args.model || 'gemini-4-carbon-high', minLimit = +(args['min-limit'] || 15), retries = +(args.poprawki ?? 1);
const allowed = args.pliki.split(',').map(s => s.trim().replace(/\\/g, '/')).filter(Boolean);
const globRe = g => new RegExp('^' + g.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*\*/g, '\u0000').replace(/\*/g, '[^/]*').replace(/\u0000/g, '.*') + '$', 'i');
const isAllowed = f => allowed.some(g => globRe(g).test(f));

// Pliki, w których spotyka się cała aplikacja albo od których zależy, co zostanie usunięte z dysku użytkownika, zmienia tylko Claude.
const claudeOnly = [
    /^(CLAUDE|AGENTS|GEMINI)\.md$/i, /^\.cursorrules$/i, /^\.github\//i, /^\.gitignore$/i, /^docs\/orkiestracja\.md$/i, /^tools\//i,
    /^requirements\.txt$/i, /^run\.bat$/i,
    /^disc_analyzer\/scanner\.py$/i, /^disc_analyzer\/ui\/main_window\.py$/i
];
const forbidden = allowed.filter(f => claudeOnly.some(re => re.test(f)));
if (forbidden.length) fail(`tych plików nie zleca się wykonawcy (docs/orkiestracja.md): ${forbidden.join(', ')}`);

// Funkcje usuwające pliki użytkownika: plik wolno zlecić, ale te funkcje muszą zostać bez zmian.
const protectedFns = {
    'disc_analyzer/utils.py': ['move_to_recycle_bin', 'open_in_explorer'],
    'disc_analyzer/ui/tree_view.py': ['_handle_context_delete'],
    'disc_analyzer/ui/top_files_view.py': ['_handle_context_delete']
};
// Treść funkcji `def name` aż do następnej linii z wcięciem nie większym niż `def` (wg wcięć, bez parsowania Pythona).
const fnBody = (src, name) => {
    const lines = src.replace(/\r\n/g, '\n').split('\n');
    const i = lines.findIndex(l => new RegExp(`^\\s*def ${name}\\(`).test(l));
    if (i < 0) return null;
    const indent = lines[i].match(/^\s*/)[0].length, body = [lines[i]];
    for (let j = i + 1; j < lines.length; j++) {
        const l = lines[j];
        if (l.trim() && l.match(/^\s*/)[0].length <= indent) break;
        body.push(l);
    }
    return body.join('\n').trimEnd();
};
// Nowe wywołania usuwania w kodzie aplikacji (nie w testach) też oddaje się Claude.
const deletionCall = /\b(send2trash|os\.(remove|unlink|rmdir|removedirs)|shutil\.(rmtree|move)|Path\([^)]*\)\.(unlink|rmdir)|\.unlink\(|\.rmdir\()/;

// 1. Limit Gemini
const usage = run('agy', ['usage'], { timeout: 30000 }).out;
const left = [...usage.matchAll(/Gemini Models\s+(?:Weekly|Five Hour) Limit Remaining\s+(\d+)%/g)].map(m => +m[1]);
if (!left.length) fail('nie udało się odczytać limitu z „agy usage”:\n' + usage.slice(0, 400));
if (Math.min(...left) < minLimit) fail(`limit Gemini: zostało ${Math.min(...left)}%, próg ${minLimit}%`);

// 2. Worktree z ostatniego commita
const cfgPath = join(root, '.venv', 'pyvenv.cfg'), sitePackages = join(root, '.venv', 'Lib', 'site-packages');
if (!existsSync(cfgPath) || !existsSync(sitePackages)) fail(`brak ${join(root, '.venv')} (utwórz .venv w głównym folderze)`);
const basePython = join(readFileSync(cfgPath, 'utf8').match(/^home\s*=\s*(.+)$/m)?.[1].trim() ?? '', 'python.exe');
if (!existsSync(basePython)) fail(`brak bazowego interpretera z pyvenv.cfg: ${basePython}`);
const base = git(root, 'rev-parse', 'HEAD').out.trim(), branch = `agy/${args.zadanie}`;
const dirty = git(root, 'status', '--porcelain', '--untracked-files=no').out.trim();
if (dirty) console.log('UWAGA: niezatwierdzone zmiany w głównym folderze nie trafią do worktree.');
const home = join(homedir(), '.agy-worktrees', basename(root)); mkdirSync(home, { recursive: true });
const wt = join(home, args.zadanie), log = wt + '.zapis.txt', report = wt + '.raport.md';
if (existsSync(wt)) fail(`worktree już istnieje: ${wt}`);
const add = git(root, 'worktree', 'add', '-b', branch, wt, base);
if (add.code) fail(add.out);

// Własne .venv w worktree (ignorowane przez git), bo piaskownica agy nie wpuszcza do .venv głównego folderu, a sieci na pip nie ma:
// venv z bazowego Pythona + kopia pakietów z .venv głównego folderu (bez pip).
const venv = run(basePython, ['-m', 'venv', '--without-pip', join(wt, '.venv')], { timeout: 5 * 60000 });
if (venv.code) fail('nie udało się utworzyć .venv w worktree:\n' + venv.out.slice(-1500));
for (const e of readdirSync(sitePackages)) if (!/^(pip|_distutils_hack|distutils-precedence\.pth)/i.test(e))
    cpSync(join(sitePackages, e), join(wt, '.venv', 'Lib', 'site-packages', e), { recursive: true });
const python = join(wt, '.venv', 'Scripts', 'python.exe');

// 3. Praca wykonawcy
const rules = readFileSync(join(root, 'tools/agy/zasady-zlecenia.md'), 'utf8');
const task = readFileSync(join(root, args.opis), 'utf8');
// agy dopuszcza polecenia tylko w dokładnym brzmieniu; dostęp poza worktree wyłączony na czas zlecenia
const testCmd = '.venv\\Scripts\\python.exe -m unittest discover -s tests';
const commands = [testCmd, 'git status', 'git diff'];
const settings = JSON.stringify({ allowNonWorkspaceAccess: false, permissions: { allow: commands.map(c => `command(${c})`) } });
const files = `\n\n## Pliki, które wolno zmienić\n${allowed.map(f => '- `' + f + '`').join('\n')}\n\n## Polecenia, które możesz uruchomić (dokładnie w tym brzmieniu, inne zostaną odrzucone)\n${commands.map(c => '- `' + c + '`').join('\n')}\n`;
const agy = (prompt, cont) => {
    const a = ['-p', prompt, '--mode', 'accept-edits', '--sandbox', '--model', model, '--print-timeout', args.limit || '30m', '--settings', settings, ...(cont ? ['--continue'] : [])];
    const t0 = Date.now(), r = run('agy', a, { cwd: wt, timeout: 45 * 60000 });
    appendFileSync(log, `\n===== ${new Date().toISOString()} (${Math.round((Date.now() - t0) / 1000)} s, kod ${r.code})\n${prompt}\n----- odpowiedź\n${r.out}\n`);
    return r.out.trim();
};

// Sprawdzenie robi skrypt: lista plików, chronione funkcje, testy (wynik z wyjścia unittest, nie z deklaracji).
const checks = () => {
    git(wt, 'add', '-A');
    const changed = git(wt, 'diff', '--cached', '--name-only', base).out.split('\n').filter(Boolean);
    const guarded = [];
    for (const [file, names] of Object.entries(protectedFns)) {
        if (!changed.includes(file)) continue;
            const before = git(wt, 'show', `${base}:${file}`).out, path = join(wt, file), after = existsSync(path) ? readFileSync(path, 'utf8') : '';
        for (const n of names) if (fnBody(before, n) !== fnBody(after, n)) guarded.push(`${file}: ${n}`);
    }
    const added = git(wt, 'diff', '--cached', '-U0', base, '--', 'disc_analyzer', 'app.py').out.split('\n')
        .filter(l => l.startsWith('+') && !l.startsWith('+++') && deletionCall.test(l));
    for (const l of added) guarded.push('nowe usuwanie: ' + l.slice(1).trim());

    const t = run(python, ['-m', 'unittest', 'discover', '-s', 'tests', '-v'], { cwd: wt, timeout: 15 * 60000 });
    t.out = t.out.replace(/\r/g, '');
    const ran = +(t.out.match(/^Ran (\d+) tests?/m)?.[1] ?? NaN);
    const summary = t.out.match(/^(OK|FAILED)\b(.*)$/m);
    const count = k => +(summary?.[2].match(new RegExp(`${k}=(\\d+)`))?.[1] ?? 0);
    const bad = summary ? count('failures') + count('errors') : NaN;
    const failed = [...t.out.matchAll(/^(\w+) \(([\w.]+)\)[^\n]*\.\.\. (FAIL|ERROR)$/gm)].map(m => `${m[2]} ${m[3]}`)
        .concat([...t.out.matchAll(/^(FAIL|ERROR): (\S+) \(([\w.]+)\)/gm)].map(m => `${m[3]} ${m[1]}`))
        .filter((v, i, a) => a.indexOf(v) === i).slice(0, 15);
    const tail = t.out.split('\n').filter(l => /^(FAIL|ERROR):|Error:|Error\b.*:|assert|File ".*", line \d+/.test(l))
        .map(l => l.replace(wt, '').trim()).slice(0, 40).join('\n');
    return { changed, outside: changed.filter(f => !isAllowed(f)), guarded, ran, pass: ran - (bad || 0), fail: bad, failed, tail: summary ? tail : t.out.slice(-1500) };
};
const broken = c => !(c.fail === 0) || !(c.ran > 0);

let answer = agy(rules + '\n\n' + task + files), c = checks();
for (let i = 0; i < retries && broken(c) && !c.outside.length && !c.guarded.length; i++) {
    answer = agy(`Sprawdzenie po Twojej pracy nie przeszło. Popraw tylko pliki z listy i zakończ raportem.\n\nNieudane testy:\n${c.failed.join('\n') || 'brak'}\n\n${c.tail}`, true);
    c = checks();
}

// 4. Commit na gałęzi wykonawcy i raport
const ok = !c.outside.length && !c.guarded.length && !broken(c) && c.changed.length > 0;
if (c.changed.length) git(wt, '-c', 'user.name=Antigravity (Gemini)', '-c', 'user.email=agy@localhost', 'commit', '-q', '--no-verify', '-m', `agy ${args.zadanie}: ${ok ? 'do odbioru' : 'NIEUDANE'}`);
const summary = [
    `# Zlecenie ${args.zadanie}: ${ok ? 'DO ODBIORU' : 'NIEUDANE'}`,
    `gałąź ${branch}, worktree ${wt}, model ${model}`,
    `zmienione pliki: ${c.changed.join(', ') || 'brak'}`,
    ...(c.outside.length ? [`POZA LISTĄ: ${c.outside.join(', ')}`] : []),
    ...(c.guarded.length ? [`CHRONIONE (usuwanie): ${c.guarded.join('; ')}`] : []),
    `testy: ${c.ran} uruchomionych, ${c.pass} przechodzi, ${c.fail} nie` + (c.failed.length ? ` (${c.failed.join('; ')})` : ''),
    `odbiór: git diff main...${branch}`,
    '', '## Raport wykonawcy', answer.split('\n').slice(-25).join('\n').slice(0, 3000)
].join('\n');
writeFileSync(report, summary);
console.log(summary + `\n\npełny zapis: ${log}`);
process.exit(ok ? 0 : 2);
