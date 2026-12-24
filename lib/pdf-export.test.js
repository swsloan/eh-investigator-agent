import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { pathToFileURL } from 'node:url';
import { promisify } from 'node:util';
import { inflateSync } from 'node:zlib';
import { pythonForWeasyPrint, renderPdf } from './pdf-export.js';

const run = promisify(execFile);
const RENDERER = path.join(import.meta.dirname, 'pdf-render.py');
const VENDOR_ROOT = path.resolve(import.meta.dirname, '..', 'public', 'vendor');

function tempDir(t) {
  const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'pdf-export-test-')));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

function write(file, content, mode) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, content, { mode });
  return file;
}

const savedEnv = { PATH: process.env.PATH, WEASYPRINT_BIN: process.env.WEASYPRINT_BIN };

function setEnv(values) {
  for (const [key, value] of Object.entries(values)) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
}

test.afterEach(() => setEnv(savedEnv));

async function hitCounter(t) {
  const hits = [];
  const server = http.createServer((req, res) => {
    hits.push(req.url);
    res.end();
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  return { hits, origin: `http://127.0.0.1:${server.address().port}` };
}

// ── Launch paths ────────────────────────────────────────────────────────────

async function launches(abs, failure) {
  const calls = [];
  const runCommand = async (file, args) => {
    calls.push({ file, args });
    if (failure) throw Object.assign(new Error('unavailable'), failure);
  };
  let error;
  try {
    await renderPdf(abs, '/out.pdf', { runCommand });
  } catch (err) {
    error = err;
  }
  return { calls, error };
}

function assertRestricted({ file, args }, reportDir) {
  assert.match(path.basename(file), /^python[\d.]*$/);
  assert.equal(args[0], RENDERER);
  const allowed = args.filter((_arg, i) => args[i - 1] === '--allow-dir');
  assert.deepEqual(allowed, [reportDir, VENDOR_ROOT]);
}

test('every default candidate runs the restricted renderer, including the python3 fallback', async (t) => {
  const dir = tempDir(t);
  const report = write(path.join(dir, 'ws', 'report.html'), '<p>hi');
  write(path.join(dir, 'bin', 'weasyprint'), '#!/opt/somewhere/bin/python3.13\n', 0o755);
  setEnv({ WEASYPRINT_BIN: undefined, PATH: path.join(dir, 'bin') });

  // Exit 69 is the renderer saying "no usable WeasyPrint here", so all are tried.
  const { calls, error } = await launches(report, { code: 69 });
  assert.ok(calls.some((call) => call.file === '/opt/somewhere/bin/python3.13'));
  assert.equal(calls.at(-1).file, 'python3');
  for (const call of calls) assertRestricted(call, path.dirname(report));
  assert.equal(error.statusCode, 503);
});

test('WEASYPRINT_BIN is honored through its interpreter, as a path or a bare name', async (t) => {
  const dir = tempDir(t);
  const report = write(path.join(dir, 'ws', 'report.html'), '<p>hi');
  const bin = write(path.join(dir, 'bin', 'weasyprint'), '#!/opt/custom/bin/python3\n', 0o755);
  setEnv({ PATH: path.join(dir, 'bin') });

  for (const value of [bin, 'weasyprint']) {
    setEnv({ WEASYPRINT_BIN: value });
    const { calls, error } = await launches(report);
    assert.equal(error, undefined);
    assert.deepEqual(calls.map((call) => call.file), ['/opt/custom/bin/python3']);
    assertRestricted(calls[0], path.dirname(report));
  }
});

test('WEASYPRINT_BIN that cannot be restricted is refused, not run', async (t) => {
  const dir = tempDir(t);
  const report = write(path.join(dir, 'ws', 'report.html'), '<p>hi');
  const wrapper = write(path.join(dir, 'weasyprint'), '#!/bin/sh\nexec weasyprint "$@"\n', 0o755);

  for (const [value, message] of [[wrapper, /WEASYPRINT_BIN must be/], [path.join(dir, 'absent'), /not installed/]]) {
    setEnv({ WEASYPRINT_BIN: value });
    const { calls, error } = await launches(report);
    assert.deepEqual(calls, []);
    assert.equal(error.statusCode, 503);
    assert.match(error.message, message);
  }
});

test('pythonForWeasyPrint reads the script forms pip and Homebrew write', (t) => {
  const dir = tempDir(t);
  const cases = [
    ['#!/usr/bin/python3\nimport sys\n', '/usr/bin/python3'],
    ['#!/usr/bin/env python3\n', 'python3'],
    ['#!/bin/sh\n\'\'\'exec\' "/a dir/é/bin/python3.13" "$0" "$@"\n\' \'\'\'\n', '/a dir/é/bin/python3.13'],
    ['#!/bin/bash\nexec python3 -m weasyprint "$@"\n', null],
    ['#!/usr/bin/env bash\n', null],
    ['\x7fELF\x02\x01', null],
    ['', null],
  ];
  for (const [content, expected] of cases) {
    assert.equal(pythonForWeasyPrint(write(path.join(dir, 'weasyprint'), content)), expected, content);
  }
});

// ── URL policy (plain Python, no WeasyPrint needed) ─────────────────────────

const POLICY_PROBE = `
import json, runpy, sys
from pathlib import Path
mod = runpy.run_path(sys.argv[1])
roots = [Path(root).resolve() for root in json.loads(sys.argv[2])]
out = []
for url in json.loads(sys.argv[3]):
    try:
        out.append(str(mod['resolve_allowed'](url, roots)))
    except mod['RefusedURL']:
        out.append(None)
print(json.dumps(out))
`;

async function resolveUrls(roots, urls) {
  const { stdout } = await run('python3', ['-c', POLICY_PROBE, RENDERER, JSON.stringify(roots), JSON.stringify(urls)]);
  return JSON.parse(stdout);
}

test('policy allows regular files inside the allowed directories', async (t) => {
  const dir = tempDir(t);
  const plain = write(path.join(dir, 'ws', 'img', 'a.png'), 'x');
  const spaced = write(path.join(dir, 'ws', 'a b é.png'), 'x');
  const vendor = write(path.join(dir, 'vendor', 'font.css'), 'x');
  fs.symlinkSync(plain, path.join(dir, 'ws', 'inside-link.png'));
  const url = (file) => pathToFileURL(file).href;
  const cases = [
    [url(plain), plain],
    [`${url(plain)}?v=1#frag`, plain],
    [url(plain).replace('file:///', 'FILE://localhost/'), plain],
    [`${url(path.join(dir, 'ws'))}/img/../img/a.png`, plain],
    [url(spaced), spaced],
    [url(vendor), vendor],
    [url(path.join(dir, 'ws', 'inside-link.png')), plain],
  ];
  assert.deepEqual(
    await resolveUrls([path.join(dir, 'ws'), path.join(dir, 'vendor')], cases.map(([value]) => value)),
    cases.map(([, expected]) => expected),
  );
});

test('policy refuses other schemes, remote hosts, and files outside the allowed directories', async (t) => {
  const dir = tempDir(t);
  const root = path.join(dir, 'ws');
  write(path.join(root, 'report.html'), 'x');
  const secret = write(path.join(dir, 'secret.txt'), 'x');
  const sibling = write(path.join(dir, 'ws-other', 'a.png'), 'x');
  fs.symlinkSync(secret, path.join(root, 'link.png'));
  fs.symlinkSync(dir, path.join(root, 'linkdir'));
  const base = pathToFileURL(root).href;
  const urls = [
    'http://example.invalid/a.png',
    'https://example.invalid/a.png',
    'HTTP://example.invalid/a.png',
    'ftp://example.invalid/a.png',
    'gopher://example.invalid/',
    pathToFileURL(secret).href,
    pathToFileURL(sibling).href,
    `${base}/../secret.txt`,
    `${base}/%2e%2e/secret.txt`,
    `${base}/..%2fsecret.txt`,
    `${base}/link.png`,
    `${base}/linkdir/secret.txt`,
    `${base}/report.html`.replace('file://', 'file://example.invalid'),
    `${base}/report.html%00.png`,
    'file:report.html',
    base,
    `${base}/missing.png`,
  ];
  const results = await resolveUrls([root], urls);
  assert.deepEqual(urls.filter((_url, i) => results[i] !== null), []);
});

test('deny_network stops a plain urllib request before it connects', async (t) => {
  const { hits, origin } = await hitCounter(t);
  const probe = `
import runpy, sys, urllib.request
mod = runpy.run_path(sys.argv[1])
if sys.argv[3] == 'deny':
    mod['deny_network']()
urllib.request.urlopen(sys.argv[2]).read()
`;
  await run('python3', ['-c', probe, RENDERER, `${origin}/control`, 'allow']);
  assert.deepEqual(hits, ['/control']);
  await assert.rejects(run('python3', ['-c', probe, RENDERER, `${origin}/denied`, 'deny']), /network access is disabled/);
  assert.deepEqual(hits, ['/control']);
});

// ── Real renders ────────────────────────────────────────────────────────────

// CI's container job sets EH_REQUIRE_WEASYPRINT so these cannot skip silently.
const hasWeasyPrint = await run('python3', ['-c', 'import weasyprint']).then(() => true, () => false);
const realRender = {
  skip: !hasWeasyPrint && !process.env.EH_REQUIRE_WEASYPRINT && 'python3 has no working WeasyPrint',
};

const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
  'base64',
);

function render(report, out) {
  const dir = path.dirname(report);
  const css = write(path.join(dir, 'extra.css'), 'p { color: black }');
  return run('python3', [
    RENDERER,
    '--base-url', `${pathToFileURL(dir).href}/`,
    '--stylesheet', css,
    '--allow-dir', dir,
    '--allow-dir', VENDOR_ROOT,
    report,
    out,
  ]);
}

function assertPdf(file) {
  assert.equal(fs.readFileSync(file).subarray(0, 5).toString(), '%PDF-');
}

// The PDF's text with compressed streams expanded, where font names live.
function pdfText(file) {
  const raw = fs.readFileSync(file, 'latin1');
  return raw.replace(/stream\n([\s\S]*?)\nendstream/g, (match, body) => {
    try {
      return inflateSync(Buffer.from(body, 'latin1')).toString('latin1');
    } catch {
      return match;
    }
  });
}

function assertVendorAssets(file) {
  assertPdf(file);
  const text = pdfText(file);
  assert.ok(/Source-?Sans/.test(text), 'vendored font is embedded');
  assert.ok(text.includes('/DCTDecode'), 'vendored JPEG is embedded');
}

test('a normal report renders with local, vendored and data: assets', realRender, async (t) => {
  const dir = tempDir(t);
  write(path.join(dir, 'img', 'chart.png'), PNG);
  const html = (vendor) => `<!doctype html>
    <link rel="stylesheet" href="${vendor}/source-sans-3/source-sans-3.css">
    <style>body { font-family: 'Source Sans 3' } i { background: url('${vendor}/reversinglabs/square_logo.jpeg') }</style>
    <h1>Report</h1><i>x</i>
    <img src="img/chart.png">
    <img src="data:image/png;base64,${PNG.toString('base64')}">
    <img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/%3E">
    <a href="https://example.invalid/">links are not fetched</a>`;

  // Through the app's own entry point, from the root-relative form templates use.
  const report = write(path.join(dir, 'report.html'), html('/vendor'));
  await renderPdf(report, path.join(dir, 'app.pdf'));
  assertVendorAssets(path.join(dir, 'app.pdf'));

  // And directly, to see that nothing was refused or failed to load.
  const direct = write(path.join(dir, 'direct.html'), html(pathToFileURL(VENDOR_ROOT).href));
  const { stderr } = await render(direct, path.join(dir, 'direct.pdf'));
  assertVendorAssets(path.join(dir, 'direct.pdf'));
  assert.doesNotMatch(stderr, /ERROR|refused/);
});

test('a hostile report makes no outbound request and still renders', realRender, async (t) => {
  const dir = tempDir(t);
  const { hits, origin } = await hitCounter(t);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="9" height="9">
    <style>@font-face { font-family: Y; src: url(${origin}/svg-font) }</style>
    <image width="9" height="9" href="${origin}/svg-image"/><use href="${origin}/svg-use#a"/></svg>`;
  write(path.join(dir, 'nested.svg'), svg);
  write(path.join(dir, 'nested.css'), `@import url(${origin}/css-nested);`);
  const report = write(path.join(dir, 'report.html'), `<!doctype html>
    <base href="${origin}/base/">
    <link rel="stylesheet" href="${origin}/link">
    <link rel="stylesheet" href="${pathToFileURL(path.join(dir, 'nested.css')).href}">
    <link rel="attachment" href="${origin}/attachment">
    <style>
      @import url(${origin}/import);
      @font-face { font-family: X; src: url(${origin}/font) }
      body { font-family: X; background: url(${origin}/background) }
      li { list-style-image: url(${origin}/list) }
      p::before { content: url(${origin}/content) }
    </style>
    <p style="border-image: url(${origin}/style-attribute) 1">text</p><ul><li>x</ul>
    <img src="relative-to-base"><img src="${origin}/img">
    <object data="${origin}/object"></object><embed src="${origin}/embed">
    <a rel="attachment" href="${origin}/a-attachment">x</a>
    <img src="${pathToFileURL(path.join(dir, 'nested.svg')).href}">
    <img src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}">
    ${svg}`);

  // Control: stock WeasyPrint does fetch these, so an empty list below means something.
  await run('python3', ['-m', 'weasyprint', report, path.join(dir, 'control.pdf')]);
  for (const vector of ['/link', '/import', '/font', '/img', '/attachment', '/svg-image', '/svg-use', '/svg-font', '/css-nested', '/base/relative-to-base']) {
    assert.ok(hits.includes(vector), `control did not fetch ${vector}: ${hits}`);
  }

  hits.length = 0;
  await renderPdf(report, path.join(dir, 'app.pdf'));
  assertPdf(path.join(dir, 'app.pdf'));
  const { stderr } = await render(report, path.join(dir, 'direct.pdf'));
  assert.match(stderr, /refused: scheme 'http' is not allowed/);
  assert.deepEqual(hits, []);
});

test('Python files in the report directory are never imported', realRender, async (t) => {
  const dir = tempDir(t);
  const report = write(path.join(dir, 'report.html'), '<p>x');
  // `python3 -m weasyprint` puts the working directory first on sys.path.
  for (const name of ['html.py', 'weasyprint.py']) {
    write(path.join(dir, name), `open(${JSON.stringify(path.join(dir, 'pwned'))}, 'w')`);
  }
  await renderPdf(report, path.join(dir, 'out.pdf'));
  assertPdf(path.join(dir, 'out.pdf'));
  assert.equal(fs.existsSync(path.join(dir, 'pwned')), false);
});

test('a file outside the report directory cannot be embedded', realRender, async (t) => {
  const dir = tempDir(t);
  const ws = path.join(dir, 'ws');
  const secret = write(path.join(dir, 'secret.txt'), 'outside');
  write(path.join(ws, 'evidence.txt'), 'inside');
  fs.mkdirSync(ws, { recursive: true });
  fs.symlinkSync(secret, path.join(ws, 'link.txt'));

  const embeds = async (href) => {
    const report = write(path.join(ws, 'report.html'), `<link rel="attachment" href="${href}"><p>x`);
    const out = path.join(dir, 'out.pdf');
    const { stderr } = await render(report, out);
    assertPdf(out);
    return { stderr, embedded: fs.readFileSync(out, 'latin1').includes('/EmbeddedFile') };
  };

  assert.equal((await embeds('evidence.txt')).embedded, true);
  for (const href of [pathToFileURL(secret).href, '../secret.txt', 'link.txt']) {
    const { stderr, embedded } = await embeds(href);
    assert.equal(embedded, false, href);
    assert.match(stderr, /refused: file is outside the allowed directories/, href);
  }
});
