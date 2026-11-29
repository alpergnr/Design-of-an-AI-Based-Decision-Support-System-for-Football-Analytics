import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { existsSync } from 'node:fs';
import { spawn } from 'node:child_process';

let squadApiProcess;
const projectRoot = fileURLToPath(new URL('../../../', import.meta.url));
async function startSquadAPI() {
  try {
    const response = await fetch('http://127.0.0.1:4174/api/health', { signal: AbortSignal.timeout(1000) });
    const status = await response.json();
    if (status.kind === 'saha-squad-local-v1') return;
    process.stderr.write('4174 portu başka bir hizmet tarafından kullanılıyor.\n');
    return;
  } catch { /* No existing local computation server. */ }
  const python = path.join(projectRoot, '.venv-models', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
  if (!existsSync(python) || !existsSync(path.join(projectRoot, 'data/processed/squad_pool_2024_2025.json'))) {
    process.stderr.write('Kadro hesabı için Python model ortamını ve oyuncu havuzunu hazırlayın. README dosyasındaki adımları izleyin.\n');
    return;
  }
  squadApiProcess = spawn(python, [path.join(projectRoot, 'scripts/serve_squad_api.py')], { cwd: projectRoot, stdio: 'inherit', windowsHide: true });
  squadApiProcess.on('error', () => process.stderr.write('Yerel kadro hesaplama hizmeti başlatılamadı.\n'));
}

const root = path.resolve(fileURLToPath(new URL('./dist/', import.meta.url)));
const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml' };
const server = http.createServer(async (request, response) => {
  try {
    const pathname = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
    const relative = pathname === '/' ? 'index.html' : pathname.replace(/^\/+/, '');
    const target = path.resolve(root, relative);
    if (target !== root && !target.startsWith(root + path.sep)) {
      response.writeHead(403).end(); return;
    }
    const payload = await readFile(target);
    response.writeHead(200, { 'Content-Type': types[path.extname(target)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
    response.end(payload);
  } catch {
    response.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }).end('Dosya bulunamadı.');
  }
});
server.listen(4173, '127.0.0.1', () => process.stdout.write('Local: http://127.0.0.1:4173\n'));
startSquadAPI();
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => { squadApiProcess?.kill(); server.close(() => process.exit(0)); });
