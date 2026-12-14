import { cpSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
const api = (process.env.API_URL || '').replace(/\/+$/, '');
if (!api) { console.error('https://timetrack-api.NAME.workers.dev'); process.exit(1); }
rmSync('dist', { recursive: true, force: true });
cpSync('public', 'dist', { recursive: true });
const f = 'dist/index.html';
writeFileSync(f, readFileSync(f, 'utf8').replace('__API_URL__', api));