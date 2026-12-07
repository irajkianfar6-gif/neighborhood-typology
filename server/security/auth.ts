/**
 * احراز هویت و کنترل دسترسی بر پایهٔ توکن.
 *
 * مدل کار:
 * - توکن‌ها از `ARA_API_TOKENS` خوانده می‌شوند: `token:role,token2:role2`
 * - کاربر ناشناس (بدون توکن) نقش `ARA_ANON_ROLE` را می‌گیرد که پیش‌فرضش `viewer` است:
 *   یعنی خواندن داده آزاد است ولی نوشتن و مسیرهای AI بسته‌اند.
 * - قواعد مسیر (`DEFAULT_ROUTE_RULES`) واقعاً اعمال می‌شوند و نقش ناکافی
 *   با 401 (توکن ندارد/نامعتبر) یا 403 (توکن دارد ولی نقش کم است) رد می‌شود.
 *
 * برای بازگرداندن رفتار قدیمی (دسترسی کامل باز) کافی است `ARA_AUTH_ENFORCE=0`
 * را تنظیم کنید — این فقط برای توسعهٔ محلی است و در تولید نباید استفاده شود.
 */
import crypto from 'node:crypto';
import type { NextFunction, Request, Response } from 'express';

export type Role = 'none' | 'viewer' | 'analyst' | 'operator' | 'admin';
export const ROLE_RANK: Record<Role, number> = { none: -1, viewer: 0, analyst: 1, operator: 2, admin: 3 };
const VALID: Role[] = ['none', 'viewer', 'analyst', 'operator', 'admin'];

/** نقش پیش‌فرض کاربر ناشناس (بدون توکن). با `ARA_ANON_ROLE` قابل تغییر است. */
export const DEFAULT_ROLE: Role = 'viewer';

export interface AuthConfig {
  /** نگاشت اثرانگشت SHA-256 توکن → نقش (خود توکن ذخیره نمی‌شود) */
  tokens: Map<string, Role>;
  anonRole: Role;
  /** اگر false باشد، کنترل دسترسی اعمال نمی‌شود (فقط برای توسعه) */
  enforce: boolean;
}

/** اثرانگشت توکن؛ مقایسه بر پایهٔ هش، طول را یکسان و نشت زمان را کم می‌کند. */
function fingerprint(token: string): string {
  return crypto.createHash('sha256').update(token).digest('hex');
}

function asRole(value: string | undefined): Role | undefined {
  const v = (value ?? '').trim() as Role;
  return VALID.includes(v) ? v : undefined;
}

/** توکن را از هدرهای استاندارد می‌خواند: `Authorization: Bearer …` یا `X-API-Token`. */
export function extractToken(req: Request): string | undefined {
  const auth = req.header('authorization');
  if (auth) {
    const m = /^Bearer\s+(.+)$/i.exec(auth.trim());
    if (m) return m[1].trim();
  }
  const direct = req.header('x-api-token') || req.header('x-ara-token');
  return direct ? direct.trim() : undefined;
}

export function loadAuthConfig(env: NodeJS.ProcessEnv = process.env): AuthConfig {
  const tokens = new Map<string, Role>();
  for (const pair of (env.ARA_API_TOKENS ?? '').split(',').map((p) => p.trim()).filter(Boolean)) {
    const idx = pair.lastIndexOf(':');
    const token = idx > 0 ? pair.slice(0, idx) : pair;
    const role = asRole(idx > 0 ? pair.slice(idx + 1) : 'viewer') ?? 'viewer';
    // توکن کوتاه‌تر از ۱۶ نویسه پذیرفته نمی‌شود تا با حدس زدن شکسته نشود.
    if (token.length < 16) continue;
    tokens.set(fingerprint(token), role);
  }
  const anonRole = asRole(env.ARA_ANON_ROLE) ?? DEFAULT_ROLE;
  const enforce = (env.ARA_AUTH_ENFORCE ?? '1').trim() !== '0';
  return { tokens, anonRole, enforce };
}

/** ثبت یک توکن در پیکربندی (برای توکن توسعهٔ محلی که در زمان راه‌اندازی ساخته می‌شود). */
export function addToken(config: AuthConfig, token: string, role: Role): void {
  config.tokens.set(fingerprint(token), role);
}

export function resolveRole(req: Request, config: AuthConfig): { role: Role; authenticated: boolean; invalidToken: boolean } {
  const presented = extractToken(req);
  if (!presented) return { role: config.anonRole, authenticated: false, invalidToken: false };
  const role = config.tokens.get(fingerprint(presented));
  if (!role) return { role: config.anonRole, authenticated: false, invalidToken: true };
  return { role, authenticated: true, invalidToken: false };
}

export type AuthedRequest = Request & { araRole?: Role; araAuthenticated?: boolean };

/** حداقل نقش لازم برای هر مسیر؛ اولین قاعدهٔ منطبق اعمال می‌شود */
export interface RouteRule { method?: string | RegExp; path: RegExp; min: Role }

export const DEFAULT_ROUTE_RULES: RouteRule[] = [
  { path: /^\/api\/health$/, min: 'none' },
  { path: /^\/metrics$/, min: 'none' },
  // صدور توکن توسعهٔ محلی؛ خودِ مسیر فقط خارج از تولید پاسخ می‌دهد
  { path: /^\/api\/auth\/dev-token$/, min: 'none' },
  // مسیرهای AI هزینهٔ کلید را خرج می‌کنند: فقط مدیر
  { path: /^\/api\/(anthropic|ai)(\/|$)/, min: 'admin' },
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\/decision-support\/calibration/, min: 'admin' },
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\/decision-support\/ingestion\/[^/]+\/approve$/, min: 'admin' },
  // دادهٔ میدانی (پرسشنامه، ممیزی، ثبت محلی) را تحلیلگر هم می‌تواند ثبت کند
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\/decision-support\/(survey|field-audit|local-register)/, min: 'analyst' },
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\/decision-support\/(memory|interventions|experiments|ingestion|runs\/[^/]+\/learn|shadow)/, min: 'operator' },
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\/typology\/(v1\/)?runs\/[^/]+\/approve/, min: 'operator' },
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\/satellite/, min: 'operator' },
  { method: /^(POST|PUT|PATCH|DELETE)$/, path: /^\/api\//, min: 'analyst' },
  { path: /^\/api\//, min: 'viewer' },
];

export function requiredRole(method: string, pathName: string, rules: RouteRule[] = DEFAULT_ROUTE_RULES): Role {
  for (const rule of rules) {
    if (!rule.path.test(pathName)) continue;
    if (rule.method) {
      const ok = typeof rule.method === 'string' ? rule.method === method : rule.method.test(method);
      if (!ok) continue;
    }
    return rule.min;
  }
  return 'none';
}

/** میان‌افزار سراسری: نقش را تعیین و قواعد مسیر را اعمال می‌کند. */
export function authMiddleware(config: AuthConfig = loadAuthConfig(), rules: RouteRule[] = DEFAULT_ROUTE_RULES) {
  return (req: AuthedRequest, res: Response, next: NextFunction) => {
    const { role, authenticated, invalidToken } = resolveRole(req, config);
    req.araRole = role;
    req.araAuthenticated = authenticated;

    if (!config.enforce) { next(); return; }

    if (invalidToken) {
      res.status(401).json({ error: 'invalid_token', message: 'توکن ارائه‌شده معتبر نیست.' });
      return;
    }

    const min = requiredRole(req.method, req.path, rules);
    if (ROLE_RANK[role] < ROLE_RANK[min]) {
      // بدون توکن → 401 تا کلاینت بداند باید توکن بفرستد؛ با توکن ولی نقش کم → 403
      const status = authenticated ? 403 : 401;
      res.status(status).json({
        error: status === 401 ? 'unauthorized' : 'forbidden',
        message: `این مسیر به نقش «${min}» نیاز دارد.`,
        requiredRole: min,
      });
      return;
    }
    next();
  };
}

/** محدودکنندهٔ نقش برای مسیرهای پرخطر (لایهٔ دوم، مستقل از قواعد سراسری). */
export function requireRole(min: Role, config: AuthConfig = loadAuthConfig()) {
  return (req: AuthedRequest, res: Response, next: NextFunction) => {
    if (!config.enforce) { next(); return; }
    const role = req.araRole ?? config.anonRole;
    if (ROLE_RANK[role] < ROLE_RANK[min]) {
      res.status(403).json({ error: 'forbidden', requiredRole: min });
      return;
    }
    next();
  };
}

/** تعداد توکن‌های تنظیم‌شده — برای لاگ راه‌اندازی، بدون افشای مقدار. */
export function tokenCount(config: AuthConfig = loadAuthConfig()): number {
  return config.tokens.size;
}
