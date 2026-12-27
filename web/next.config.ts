import type { NextConfig } from "next";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

// The browser only talks to this site. /api/... is passed on to FastAPI.
const config: NextConfig = {
  rewrites: async () => [{ source: "/api/:path*", destination: `${API_URL}/:path*` }],
};

export default config;
