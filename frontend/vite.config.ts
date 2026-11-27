import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

// 开发态代理目标后端：统一入口 py Flask（:18081，SERVER_PORT 可调）
const backend =
  process.env.VITE_BACKEND_URL || `http://127.0.0.1:${process.env.VITE_BACKEND_PORT || 18081}`;

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(__dirname, "src") },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/uploads": { target: backend, changeOrigin: true },
      "/ws": { target: backend, ws: true, changeOrigin: true },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    rollupOptions: {
      output: {
        // 功能切片的入口是 features/<名>/index.ts，按功能名命名 chunk，便于排查体积
        chunkFileNames: (chunk) => {
          const match = chunk.facadeModuleId?.match(/features\/([^/]+)\/index\.ts$/)
          return `assets/${match ? match[1] : "[name]"}-[hash].js`
        },
      },
    },
  },
});
