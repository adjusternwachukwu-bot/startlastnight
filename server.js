const http = require('http');
const fs = require('fs');
const path = require('path');

const PORT = 3500;
const HOST = '127.0.0.1'; // NEVER 0.0.0.0
const WAITLIST_FILE = path.join(__dirname, 'waitlist.json');

// Load or init waitlist
function loadWaitlist() {
    try { return JSON.parse(fs.readFileSync(WAITLIST_FILE, 'utf8')); }
    catch { return []; }
}

function saveWaitlist(list) {
    fs.writeFileSync(WAITLIST_FILE, JSON.stringify(list, null, 2));
}

const MIME = {
    '.html': 'text/html',
    '.css': 'text/css',
    '.js': 'application/javascript',
    '.json': 'application/json',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
};

const server = http.createServer((req, res) => {
    // CORS headers
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('X-Frame-Options', 'DENY');
    res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');

    // API: waitlist
    if (req.method === 'POST' && req.url === '/api/waitlist') {
        let body = '';
        req.on('data', c => { body += c; if (body.length > 1024) req.destroy(); });
        req.on('end', () => {
            try {
                const { email } = JSON.parse(body);
                if (!email || !email.includes('@') || email.length > 200) {
                    res.writeHead(400, { 'Content-Type': 'application/json' });
                    return res.end(JSON.stringify({ error: 'Valid email required' }));
                }

                const list = loadWaitlist();
                if (list.find(e => e.email === email)) {
                    res.writeHead(409, { 'Content-Type': 'application/json' });
                    return res.end(JSON.stringify({ error: 'Already on the list' }));
                }

                list.push({ email, ts: new Date().toISOString() });
                saveWaitlist(list);

                console.log(`[waitlist] +${email} (total: ${list.length})`);
                res.writeHead(200, { 'Content-Type': 'application/json' });
                res.end(JSON.stringify({ ok: true }));
            } catch {
                res.writeHead(400, { 'Content-Type': 'application/json' });
                res.end(JSON.stringify({ error: 'Invalid request' }));
            }
        });
        return;
    }

    // API: list waitlist (admin)
    if (req.method === 'GET' && req.url === '/api/waitlist') {
        const list = loadWaitlist();
        res.writeHead(200, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ count: list.length, entries: list }));
    }

    // Static files
    let filePath = req.url === '/' ? '/index.html' : req.url;
    filePath = path.join(__dirname, filePath);

    // Prevent directory traversal
    if (!filePath.startsWith(__dirname)) {
        res.writeHead(403);
        return res.end('Forbidden');
    }

    const ext = path.extname(filePath);
    const contentType = MIME[ext] || 'application/octet-stream';

    fs.readFile(filePath, (err, data) => {
        if (err) {
            res.writeHead(404, { 'Content-Type': 'text/html' });
            return res.end('<h1>404</h1>');
        }
        res.writeHead(200, { 'Content-Type': contentType });
        res.end(data);
    });
});

server.listen(PORT, HOST, () => {
    console.log(`[startlastnight] live on ${HOST}:${PORT}`);
});
