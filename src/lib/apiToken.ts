/**
 * تزریق توکن دسترسی در درخواست‌های API.
 *
 * سمت سرور، کاربر ناشناس فقط نقش «viewer» دارد: خواندن آزاد است ولی نوشتن،
 * تأیید داده و مسیرهای AI به توکن نیاز دارند. رابط کاربری صفحهٔ ورود ندارد،
 * بنابراین توکن یک‌بار در مرورگر ذخیره می‌شود و این ماژول آن را به‌صورت
 * خودکار به هدر `Authorization` درخواست‌های هم‌مبدأ `/api/*` اضافه می‌کند.
 *
 * روش استفاده (کنسول مرورگر، یک‌بار):
 *   araAuth.setToken('<توکن-خود>')
 * و برای پاک کردن:
 *   araAuth.clearToken()
 *
 * نکتهٔ امنیتی: توکن در localStorage ذخیره می‌شود؛ فقط روی دستگاه‌های مطمئن
 * این کار را بکنید و پس از پایان کار پاکش کنید. توکن admin را روی دستگاه
 * مشترک نگه ندارید.
 */

const STORAGE_KEY = 'ara_api_token';

export function getApiToken(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return null; // حالت خصوصی مرورگر یا دسترسی مسدود
  }
}

export function setApiToken(token: string | null): void {
  try {
    if (token && token.trim()) window.localStorage.setItem(STORAGE_KEY, token.trim());
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* بی‌صدا: نبودِ localStorage نباید برنامه را بشکند */
  }
}

export function clearApiToken(): void {
  setApiToken(null);
}

/** آیا این نشانی متعلق به API همین مبدأ است؟ */
function isSameOriginApi(url: string): boolean {
  try {
    const target = new URL(url, window.location.origin);
    return target.origin === window.location.origin && target.pathname.startsWith('/api/');
  } catch {
    return false;
  }
}

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === 'string') return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

let installed = false;

/** fetch را یک‌بار می‌پیچد تا توکن (در صورت وجود) اضافه شود. */
export function installApiTokenFetch(): void {
  if (installed || typeof window === 'undefined' || typeof window.fetch !== 'function') return;
  installed = true;

  const originalFetch = window.fetch.bind(window);

  // در اجرای محلی/پیش‌نمایش، سرور یک «توکن توسعه» می‌دهد تا رابط کاربری بدون
  // صفحهٔ ورود بتواند تحلیل و گونه‌بندی را اجرا کند. در تولید این مسیر 404 است.
  let bootstrap: Promise<void> | null = null;
  const ensureToken = (): Promise<void> => {
    if (getApiToken()) return Promise.resolve();
    if (!bootstrap) {
      bootstrap = (async () => {
        try {
          const response = await originalFetch('/api/auth/dev-token', { headers: { Accept: 'application/json' }, cache: 'no-store' });
          if (!response.ok) return;
          const payload = await response.json().catch(() => null) as { success?: boolean; data?: { token?: string } } | null;
          const token = payload?.data?.token;
          if (typeof token === 'string' && token) setApiToken(token);
        } catch {
          /* توکنی در دسترس نیست؛ درخواست مثل گذشته بدون توکن فرستاده می‌شود */
        }
      })();
    }
    return bootstrap;
  };

  window.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const api = isSameOriginApi(urlOf(input));
    if (api) await ensureToken();
    const token = getApiToken();
    if (!token || !api) return originalFetch(input, init);

    const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
    if (!headers.has('Authorization')) headers.set('Authorization', `Bearer ${token}`);
    const response = await originalFetch(input, { ...(init ?? {}), headers });

    // توکن باطل (مثلاً بازسازی سرور) → یک‌بار تازه‌سازی و تلاش دوباره
    if (response.status === 401) {
      const failure = await response.clone().json().catch(() => null) as { error?: string } | null;
      if (failure?.error === 'invalid_token') {
        setApiToken(null);
        bootstrap = null;
        await ensureToken();
        const fresh = getApiToken();
        if (fresh) {
          headers.set('Authorization', `Bearer ${fresh}`);
          return originalFetch(input, { ...(init ?? {}), headers });
        }
      }
    }
    return response;
  };

  // دسترسی راحت از کنسول مرورگر
  (window as unknown as { araAuth?: unknown }).araAuth = { setToken: setApiToken, clearToken: clearApiToken };
}

installApiTokenFetch();
