'use strict';

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = __dirname;
const PORT = Number(process.env.PORT) || 8080;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.ico': 'image/x-icon',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.mp4': 'video/mp4',
  '.pdf': 'application/pdf',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.py': 'text/x-python; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

const driveRedirects = new Map();

function loadManifestRedirects(relManifest) {
  try {
    const raw = fs.readFileSync(path.join(ROOT, relManifest), 'utf8');
    const items = JSON.parse(raw);
    for (const it of items) {
      if (it && it.local && it.driveUrl) {
        const key = '/opo-website/' + String(it.local).replace(/^\/+/, '');
        driveRedirects.set(key, it.driveUrl);
      }
    }
  } catch (err) {
    console.warn('Could not load redirect manifest:', relManifest, err.message);
  }
}

loadManifestRedirects('opo-website/textbooks_manifest.json');
loadManifestRedirects('opo-website/showcase_manifest.json');

const server = http.createServer((req, res) => {
  const reqUrl = new URL(req.url || '/', `http://${req.headers.host || 'localhost'}`);
  let pathname;
  try {
    pathname = decodeURIComponent(reqUrl.pathname);
  } catch {
    res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Bad Request');
    return;
  }

  // Health / convenience routes
  if (pathname === '/' || pathname === '/index.html') {
    res.writeHead(302, { Location: '/opo-website/index.html' });
    res.end();
    return;
  }
  if (pathname === '/opo' || pathname === '/opo/') {
    res.writeHead(302, { Location: '/opo-website/index.html' });
    res.end();
    return;
  }
  if (pathname === '/omni' || pathname === '/omni/') {
    res.writeHead(302, { Location: '/omni-agent/index.html' });
    res.end();
    return;
  }
  if (pathname === '/opo-website' || pathname === '/opo-website/') {
    res.writeHead(302, { Location: '/opo-website/index.html' });
    res.end();
    return;
  }
  if (pathname === '/omni-agent' || pathname === '/omni-agent/') {
    res.writeHead(302, { Location: '/omni-agent/index.html' });
    res.end();
    return;
  }

  // Heavy PDFs & 1080p MP4s redirect directly to Google Drive
  if (driveRedirects.has(pathname)) {
    res.writeHead(302, { Location: driveRedirects.get(pathname) });
    res.end();
    return;
  }

  const normalized = path.posix.normalize(pathname);
  if (normalized.includes('..') || normalized.startsWith('/server.js') || normalized.startsWith('/package.json')) {
    res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Forbidden');
    return;
  }

  let filePath = path.join(ROOT, normalized);
  if (!filePath.startsWith(ROOT + path.sep)) {
    res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Forbidden');
    return;
  }

  fs.stat(filePath, (err, stat) => {
    if (err) {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('Not Found');
      return;
    }
    if (stat.isDirectory()) {
      filePath = path.join(filePath, 'index.html');
      fs.stat(filePath, (err2, stat2) => {
        if (err2 || !stat2.isFile()) {
          res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Not Found');
          return;
        }
        sendFile(req, res, filePath, stat2);
      });
      return;
    }
    sendFile(req, res, filePath, stat);
  });
});

function sendFile(req, res, filePath, stat) {
  const ext = path.extname(filePath).toLowerCase();
  const contentType = MIME[ext] || 'application/octet-stream';
  const cacheControl =
    ext === '.html' || ext === '.js' || ext === '.css' || ext === '.json'
      ? 'public, max-age=300'
      : 'public, max-age=86400';

  const range = req.headers.range;
  if (range && ext === '.mp4') {
    const match = /^bytes=(\d+)-(\d*)$/.exec(range);
    if (match) {
      const start = Number(match[1]);
      const end = match[2] ? Math.min(Number(match[2]), stat.size - 1) : stat.size - 1;
      if (start >= stat.size || start > end) {
        res.writeHead(416, { 'Content-Range': `bytes */${stat.size}` });
        res.end();
        return;
      }
      res.writeHead(206, {
        'Content-Type': contentType,
        'Content-Range': `bytes ${start}-${end}/${stat.size}`,
        'Accept-Ranges': 'bytes',
        'Content-Length': end - start + 1,
        'Cache-Control': cacheControl,
      });
      if (req.method === 'HEAD') {
        res.end();
        return;
      }
      fs.createReadStream(filePath, { start, end }).pipe(res);
      return;
    }
  }

  res.writeHead(200, {
    'Content-Type': contentType,
    'Content-Length': stat.size,
    'Accept-Ranges': ext === '.mp4' ? 'bytes' : 'none',
    'Cache-Control': cacheControl,
    'X-Content-Type-Options': 'nosniff',
  });
  if (req.method === 'HEAD') {
    res.end();
    return;
  }
  fs.createReadStream(filePath).pipe(res);
}

server.listen(PORT, '0.0.0.0', () => {
  console.log(`OPO & Omni server listening on 0.0.0.0:${PORT} (${driveRedirects.size} Drive redirects loaded)`);
});
