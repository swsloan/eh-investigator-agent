import { execFile } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const ROOT = path.resolve(import.meta.dirname, '..');
const PUBLIC_ROOT = path.join(ROOT, 'public');
// The only app assets reports use; see rewriteRootRelativePublicUrls.
const VENDOR_ROOT = path.join(PUBLIC_ROOT, 'vendor');
// Every launch goes through this script, never the WeasyPrint CLI: the CLI can
// limit URL schemes but not directories (#153).
const PDF_RENDERER = path.join(import.meta.dirname, 'pdf-render.py');
const RENDERER_EXIT_UNAVAILABLE = 69;
const PDF_EXPORT_TIMEOUT_MS = Number(process.env.WEASYPRINT_TIMEOUT_MS || 120_000);
const HTML_EXTS = new Set(['.html', '.htm']);
const HOMEBREW_WEASYPRINT_BINS = [
  '/opt/homebrew/bin/weasyprint',
  '/usr/local/bin/weasyprint',
];
const LOCAL_WEASYPRINT_PYTHON = path.join(ROOT, '.venv', 'bin', 'python');
export const PDF_EXPORT_STYLESHEET = `
@media print {
  img,
  svg,
  canvas,
  video {
    max-width: 100% !important;
    max-height: 9.2in !important;
    object-fit: contain !important;
  }
}
`;

export function isHtmlFile(abs) {
  return HTML_EXTS.has(path.extname(abs).toLowerCase());
}

function pdfNameFor(abs) {
  return `${path.basename(abs).replace(/\.[^.]+$/, '') || 'download'}.pdf`;
}

function tempPath(ext) {
  return path.join(os.tmpdir(), `eh-investigator-${crypto.randomUUID()}${ext}`);
}

function fileUrlFor(abs) {
  return pathToFileURL(abs).href;
}

function splitUrlSuffix(value) {
  const match = String(value || '').match(/^([^?#]*)(.*)$/);
  return { pathname: match?.[1] || '', suffix: match?.[2] || '' };
}

function publicAssetUrl(value) {
  const { pathname, suffix } = splitUrlSuffix(value);
  let decodedPath;
  try {
    decodedPath = decodeURIComponent(pathname);
  } catch {
    return `/${value}`;
  }
  const resolved = path.resolve(PUBLIC_ROOT, decodedPath);
  if (resolved !== PUBLIC_ROOT && !resolved.startsWith(`${PUBLIC_ROOT}${path.sep}`)) {
    return `/${value}`;
  }
  return `${fileUrlFor(resolved)}${suffix}`;
}

export function rewriteRootRelativePublicUrls(html) {
  return String(html || '')
    .replace(/\b(href|src)\s*=\s*(["'])\/(vendor\/[^"'<>\s]*)\2/gi, (_match, attr, quote, value) => (
      `${attr}=${quote}${publicAssetUrl(value)}${quote}`
    ))
    .replace(/url\(\s*(["']?)\/(vendor\/[^"')\s]+)\1\s*\)/gi, (_match, quote, value) => (
      `url(${quote}${publicAssetUrl(value)}${quote})`
    ));
}

function baseUrlFor(abs) {
  return fileUrlFor(`${path.dirname(abs)}${path.sep}`);
}

function buildRendererArgs({ input, stylesheet, baseUrl, reportDir }, out) {
  return [
    PDF_RENDERER,
    '--base-url', baseUrl,
    '--stylesheet', stylesheet,
    '--allow-dir', reportDir,
    '--allow-dir', VENDOR_ROOT,
    input,
    out,
  ];
}

function findExecutable(name) {
  const candidates = name.includes(path.sep)
    ? [path.resolve(name)]
    : (process.env.PATH || '').split(path.delimiter).filter(Boolean).map((dir) => path.join(dir, name));
  return candidates.find((file) => {
    try {
      fs.accessSync(file, fs.constants.X_OK);
      return fs.statSync(file).isFile();
    } catch {
      return false;
    }
  }) || null;
}

function isPythonName(file) {
  return /^python[\d.]*$/.test(path.basename(file || ''));
}

// The Python behind an installed `weasyprint` command, so the renderer script can
// run in the same environment. Returns null when `file` is not a Python script.
export function pythonForWeasyPrint(file) {
  if (isPythonName(file)) return file;
  const [first = '', second = ''] = fs.readFileSync(file, 'latin1').slice(0, 4096).split(/\r?\n/);
  if (!first.startsWith('#!')) return null;
  // pip writes this form when the interpreter path has spaces or is very long.
  const trampoline = second.match(/^'''exec' (?:"([^"]+)"|(\S+)) "\$0" "\$@"/);
  const [command, arg] = first.slice(2).trim().split(/\s+/);
  const python = trampoline?.[1] || trampoline?.[2]
    || (path.basename(command) === 'env' ? arg : command);
  return isPythonName(python) ? Buffer.from(python, 'latin1').toString('utf8') : null;
}

function rendererPythons() {
  const override = process.env.WEASYPRINT_BIN;
  if (override) {
    const file = findExecutable(override);
    if (!file) return [];
    const python = pythonForWeasyPrint(file);
    if (!python) throw unsupportedWeasyPrintBinError();
    return [python];
  }
  const installed = [...HOMEBREW_WEASYPRINT_BINS, LOCAL_WEASYPRINT_PYTHON, 'weasyprint']
    .map(findExecutable)
    .filter(Boolean)
    .map(pythonForWeasyPrint)
    .filter(Boolean);
  return [...new Set([...installed, 'python3'])];
}

function preparePdfInput(abs) {
  const input = tempPath('.html');
  const stylesheet = tempPath('.css');
  const html = rewriteRootRelativePublicUrls(fs.readFileSync(abs, 'utf8'));
  fs.writeFileSync(input, html, { mode: 0o600 });
  fs.writeFileSync(stylesheet, PDF_EXPORT_STYLESHEET, { mode: 0o600 });
  return {
    input,
    stylesheet,
    baseUrl: baseUrlFor(abs),
    reportDir: path.dirname(abs),
    cleanup() {
      fs.rmSync(input, { force: true });
      fs.rmSync(stylesheet, { force: true });
    },
  };
}

function runPdfCommand(file, args, abs) {
  return new Promise((resolve, reject) => {
    execFile(file, args, {
      cwd: path.dirname(abs),
      timeout: PDF_EXPORT_TIMEOUT_MS,
      maxBuffer: 1024 * 1024,
    }, (err, stdout, stderr) => {
      if (!err) return resolve();
      err.stdout = stdout;
      err.stderr = stderr;
      reject(err);
    });
  });
}

function missingWeasyPrintError() {
  const err = new Error(
    'WeasyPrint 68 or later is not installed. Install it with Homebrew or run `npm run setup:python`, then restart the server.'
  );
  err.statusCode = 503;
  return err;
}

function unsupportedWeasyPrintBinError() {
  const err = new Error(
    'WEASYPRINT_BIN must be a pip- or Homebrew-installed `weasyprint` command, or the Python interpreter that has WeasyPrint installed.'
  );
  err.statusCode = 503;
  return err;
}

function isMissingWeasyPrint(err) {
  return err.code === 'ENOENT' || err.code === RENDERER_EXIT_UNAVAILABLE;
}

export async function renderPdf(abs, out, { runCommand = runPdfCommand } = {}) {
  const pythons = rendererPythons();
  const prepared = preparePdfInput(abs);
  const args = buildRendererArgs(prepared, out);

  try {
    for (const python of pythons) {
      try {
        await runCommand(python, args, abs);
        return;
      } catch (err) {
        if (isMissingWeasyPrint(err)) continue;
        err.statusCode = err.killed ? 504 : 500;
        throw err;
      }
    }
  } finally {
    prepared.cleanup();
  }
  throw missingWeasyPrintError();
}

export async function sendPdf(res, abs, { sessionId = '' } = {}) {
  if (!isHtmlFile(abs)) {
    return res.status(400).json({ error: 'PDF export is only available for HTML files.' });
  }

  const out = path.join(os.tmpdir(), `eh-investigator-${crypto.randomUUID()}.pdf`);
  try {
    await renderPdf(abs, out);
    res.download(out, pdfNameFor(abs), (err) => {
      fs.rm(out, { force: true }, () => {});
      if (err && !res.headersSent) {
        res.status(500).json({ error: 'Could not send generated PDF.' });
      }
    });
  } catch (err) {
    fs.rm(out, { force: true }, () => {});
    const status = err.statusCode || 500;
    const detail = (err.stderr || err.message || '').trim().split('\n').slice(-3).join(' ');
    const id = sessionId ? sessionId.slice(0, 8) : 'unknown';
    console.error(`[pdf:${id}]`, detail || err.message);
    res.status(status).json({
      error: status === 503
        ? err.message
        : `PDF export failed${detail ? `: ${detail}` : '.'}`,
    });
  }
}
