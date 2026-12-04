import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  if (mode === "production" && !env.VITE_API_URL) {
    throw new Error("Set VITE_API_URL to the HTTPS backend URL before building");
  }
  return { plugins:[react()], server:{ proxy:{"/api":"http://127.0.0.1:8000","/health":"http://127.0.0.1:8000"} }};
});
