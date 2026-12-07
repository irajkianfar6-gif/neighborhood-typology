import assert from 'node:assert/strict';
import type { AddressInfo } from 'node:net';
import test from 'node:test';
import express from 'express';
import { authMiddleware, loadAuthConfig } from './auth';

const VIEWER = 'viewer-token-0123456789';
const ADMIN = 'admin-token-0123456789';
const ENV = { ARA_API_TOKENS: `${VIEWER}:viewer,${ADMIN}:admin` } as NodeJS.ProcessEnv;

function buildApp(env: NodeJS.ProcessEnv = ENV) {
  const app = express();
  app.use(authMiddleware(loadAuthConfig(env)));
  app.get('/api/health', (_req, res) => { res.json({ ok: true }); });
  app.get('/api/decision-support/registry', (_req, res) => { res.json({ ok: true }); });
  app.post('/api/decision-support/survey', (req, res) => {
    res.json({ role: (req as { araRole?: string }).araRole });
  });
  app.post('/api/decision-support/ingestion/:id/approve', (req, res) => {
    res.json({ role: (req as { araRole?: string }).araRole });
  });
  app.post('/api/ai/complete', (_req, res) => { res.json({ ok: true }); });
  return app;
}

async function listen(app: express.Express) {
  const server = app.listen(0, '127.0.0.1');
  await new Promise((r) => server.once('listening', r));
  return { server, base: `http://127.0.0.1:${(server.address() as AddressInfo).port}` };
}

test('anonymous role defaults to viewer, not admin', () => {
  assert.equal(loadAuthConfig({} as NodeJS.ProcessEnv).anonRole, 'viewer');
  assert.equal(loadAuthConfig({ ARA_ANON_ROLE: 'none' } as NodeJS.ProcessEnv).anonRole, 'none');
  // توکن‌ها نقش ناشناس را بالا نمی‌برند
  assert.equal(loadAuthConfig(ENV).anonRole, 'viewer');
  assert.equal(loadAuthConfig(ENV).tokens.size, 2);
});

test('tokens shorter than 16 chars are ignored', () => {
  assert.equal(loadAuthConfig({ ARA_API_TOKENS: 'short:admin' } as NodeJS.ProcessEnv).tokens.size, 0);
});

test('anonymous can read but cannot write or reach AI routes', async (t) => {
  const { server, base } = await listen(buildApp());
  t.after(() => server.close());

  assert.equal((await fetch(`${base}/api/health`)).status, 200);
  assert.equal((await fetch(`${base}/api/decision-support/registry`)).status, 200);

  const write = await fetch(`${base}/api/decision-support/survey`, { method: 'POST' });
  assert.equal(write.status, 401);
  assert.equal((await write.json()).requiredRole, 'analyst');

  assert.equal((await fetch(`${base}/api/ai/complete`, { method: 'POST' })).status, 401);
});

test('invalid token is rejected with 401', async (t) => {
  const { server, base } = await listen(buildApp());
  t.after(() => server.close());
  const r = await fetch(`${base}/api/health`, { headers: { Authorization: 'Bearer wrong-token-value' } });
  assert.equal(r.status, 401);
  assert.equal((await r.json()).error, 'invalid_token');
});

test('viewer token can read but gets 403 on write', async (t) => {
  const { server, base } = await listen(buildApp());
  t.after(() => server.close());
  const auth = { Authorization: `Bearer ${VIEWER}` };

  assert.equal((await fetch(`${base}/api/decision-support/registry`, { headers: auth })).status, 200);
  const write = await fetch(`${base}/api/decision-support/survey`, { method: 'POST', headers: auth });
  assert.equal(write.status, 403);
});

test('admin token can write and approve', async (t) => {
  const { server, base } = await listen(buildApp());
  t.after(() => server.close());
  const auth = { Authorization: `Bearer ${ADMIN}` };

  const survey = await fetch(`${base}/api/decision-support/survey`, { method: 'POST', headers: auth });
  assert.equal(survey.status, 200);
  assert.equal((await survey.json()).role, 'admin');

  assert.equal((await fetch(`${base}/api/decision-support/ingestion/b1/approve`, { method: 'POST', headers: auth })).status, 200);
  assert.equal((await fetch(`${base}/api/ai/complete`, { method: 'POST', headers: auth })).status, 200);
});

test('X-API-Token header works as an alternative', async (t) => {
  const { server, base } = await listen(buildApp());
  t.after(() => server.close());
  assert.equal((await fetch(`${base}/api/decision-support/survey`, { method: 'POST', headers: { 'X-API-Token': ADMIN } })).status, 200);
});

test('ARA_AUTH_ENFORCE=0 restores open access (dev only)', async (t) => {
  const { server, base } = await listen(buildApp({ ...ENV, ARA_AUTH_ENFORCE: '0' } as NodeJS.ProcessEnv));
  t.after(() => server.close());
  assert.equal((await fetch(`${base}/api/decision-support/survey`, { method: 'POST' })).status, 200);
  assert.equal((await fetch(`${base}/api/ai/complete`, { method: 'POST' })).status, 200);
});
