import { execSync } from "node:child_process";
import { defineConfig, type Plugin } from "vite";
import vue from "@vitejs/plugin-vue";
import { transform } from "esbuild";

function getAppVersion(): string {
  try {
    return execSync("git describe --tags --always --dirty", {
      encoding: "utf-8",
      stdio: ["ignore", "pipe", "ignore"],
    }).trim();
  } catch {
    return "dev";
  }
}

function minifyVendor(): Plugin {
  return {
    name: "minify-vendor",
    async renderChunk(code, chunk) {
      if (chunk.name !== "vendor") return null;
      const res = await transform(code, { minifyIdentifiers: false, minifySyntax: true });
      return { code: res.code, map: null };
    },
  };
}

export default defineConfig({
  define: {
    __APP_VERSION__: JSON.stringify(getAppVersion()),
    __VUE_OPTIONS_API__: false,
    __VUE_PROD_DEVTOOLS__: false,
    __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: false,
  },
  plugins: [vue({ template: { compilerOptions: { hoistStatic: false } } }), minifyVendor()],
  build: {
    minify: false,
    rollupOptions: {
      output: {
        minifyInternalExports: false,
        entryFileNames: "assets/[name].js",
        chunkFileNames: "assets/[name].js",
        assetFileNames: "assets/[name][extname]",
        manualChunks(id) {
          if (id.includes("node_modules")) {
            return "vendor";
          }
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8080",
    },
  },
});
