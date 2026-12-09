import tailwindcss from '@tailwindcss/vite';
import cesium from 'vite-plugin-cesium';
import react from '@vitejs/plugin-react';
import path from 'path';
import {defineConfig, loadEnv} from 'vite';

export default defineConfig(({mode}) => {
  // کلید فقط در سمت سرور (پراکسی توسعه) مصرف می‌شود و هرگز وارد باندل فرانت‌اند نمی‌شود.
  // نام متغیرها با پیشوند ARA_ تا با متغیرهای سراسری ANTHROPIC_* (مثل ابزارهای Claude Code) تداخل نکنند.
  const env = loadEnv(mode, process.cwd(), '');
  const apiProxyTarget = env.ARA_API_PROXY_TARGET || 'http://localhost:4001';

  return {
    plugins: [react(), tailwindcss(), cesium()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    optimizeDeps: {
      include: [
        'react-iran-maps',
        '@deck.gl/core',
        '@deck.gl/layers',
        '@deck.gl/react',
        '@deck.gl/aggregation-layers',
        '@deck.gl/geo-layers',
        'prop-types',
        'react-is',
      ],
    },
    server: {
      // HMR is disabled in AI Studio via DISABLE_HMR env var.
      // Do not modify—file watching is disabled to prevent flickering during agent edits.
      hmr: process.env.DISABLE_HMR !== 'true',
      // Disable file watching when DISABLE_HMR is true to save CPU during agent edits;
      // otherwise ignore noisy dirs (desktop DB/logs and build output) to avoid reload storms.
      watch:
        process.env.DISABLE_HMR === 'true'
          ? null
          : { ignored: ['**/.freebuff/**', '**/dist/**', '**/services/mahalat-engine/data/**'] },
      proxy: {
        // Backend سینک مرکز آمار (داده‌های سنگین: LFS / سرشماری خرد)
        '/api/sci': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // موتور قطعی و گردش‌کار گونه‌شناسی محلات؛ همان backend ماژولار اجرا می‌شود.
        '/api/typology': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // مسیر تصمیم‌یار: اجرای الگوریتم در سمت سرور
        '/api/decision-support': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // هستهٔ محاسبات kernel (سرویس Python پشت Express)
        '/api/kernel': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // پراکسی داده‌های خارجی (رفع CORS)
        '/api/external-data': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // دروازهٔ عمومی منابع (P0): منیفست + کانکتور + کش سرورمحور
        '/api/sources': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // کشف و ثبت متادیتای تصاویر ماهواره‌ای از کاتالوگ‌های STAC.
        '/api/satellite': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // توکن توسعهٔ محلی برای رابط کاربری (بدون صفحهٔ ورود)
        '/api/auth': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // سرویس هوش مصنوعی از مسیر سرور (کلید و انتخاب مدل فقط در سرور؛ نام مدل از پاسخ حذف می‌شود)
        '/api/ai': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
        // موتور تحلیلی رصدخانه محلات (سرویس پایتون NeighborScope)
        '/mahat': {
          target: env.ARA_MAHALAT_PROXY_TARGET || 'http://127.0.0.1:8010',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/mahat/, ''),
        },
      },
    },
  };
});
