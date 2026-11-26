import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

// Vite injects `crossorigin` on <link rel="stylesheet"> in production builds.
// For same-origin assets this switches the stylesheet fetch to CORS mode,
// which requires Access-Control-Allow-Origin response headers. Local and
// same-origin serving setups (including Python http.server) do not emit them,
// so the browser receives HTTP 200 but refuses to apply the stylesheet.
// This plugin strips the unnecessary `crossorigin` from stylesheet links so
// the build output works with normal same-origin serving without hand-editing
// dist/index.html after every build.
export default defineConfig({
  plugins: [
    react(),
    {
      name: "remove-stylesheet-crossorigin",
      enforce: "post",
      transformIndexHtml(html) {
        return html.replace(/rel="stylesheet"\s+crossorigin/g, 'rel="stylesheet"')
      },
    },
  ],
  build: {
    outDir: "dist",
    assetsDir: "assets",
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: process.env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8000",
        changeOrigin: false,
      },
    },
  },
})
