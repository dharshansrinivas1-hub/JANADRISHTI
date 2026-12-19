import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const SENSITIVE_PATH_RE = /(\/\.(env|git|vscode|idea)|\.gitignore|\.(env|py|pyc|db|sqlite|sqlite3|sql|log|bak|zip|map|pem|key|sh|command)(\?.*)?$|\/(backend|database|scripts|logs|docker|tests)(\/|$))/i;

function attachSecurityMiddleware(server, isPreview) {
  server.middlewares.use((req, res, next) => {
    const rawUrl = (req.url || '').split('?')[0];
    if (
      rawUrl.includes('..') ||
      rawUrl.includes('\0') ||
      SENSITIVE_PATH_RE.test(rawUrl) ||
      (isPreview && /^\/src(\/|$)/i.test(rawUrl))
    ) {
      res.statusCode = 403;
      res.setHeader('Content-Type', 'text/plain; charset=utf-8');
      res.setHeader('X-Content-Type-Options', 'nosniff');
      res.end('403 Forbidden');
      return;
    }

    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
    res.setHeader('X-Frame-Options', 'DENY');
    res.setHeader('Permissions-Policy', 'camera=(), geolocation=(), payment=(), usb=()');
    next();
  });
}

function janadrishtiSecurityPlugin() {
  return {
    name: 'janadrishti-security-headers',
    configureServer(server) {
      attachSecurityMiddleware(server, false);
    },
    configurePreviewServer(server) {
      attachSecurityMiddleware(server, true);
    },
  };
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    janadrishtiSecurityPlugin(),
  ],
  build: {
    sourcemap: false,
    minify: true,
    cssMinify: true,
    chunkSizeWarningLimit: 1500,
  },
})
