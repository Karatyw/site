import { defineConfig, loadEnv } from "vite";
export default defineConfig(({command,mode}) => {
  const env = loadEnv(mode,process.cwd(),"VITE_");
  if (command === "build") {
    const value = process.env.VITE_API_BASE || env.VITE_API_BASE;
    let url;
    try { url = new URL(value); } catch { throw new Error("Set VITE_API_BASE to the backend origin"); }
    const local = ["localhost","127.0.0.1"].includes(url.hostname);
    if ((url.protocol !== "https:" && !(local && url.protocol === "http:")) ||
        url.username || url.password || url.pathname !== "/" || url.search || url.hash) {
      throw new Error("VITE_API_BASE must be an HTTPS origin (HTTP only for localhost)");
    }
  }
  return {server:{port:5173}};
});
