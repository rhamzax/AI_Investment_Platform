import path from "path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pin Turbopack to this folder — otherwise it picks the repo root and
  // watches backend/venv and testing_scripts too.
  turbopack: {
    root: path.join(__dirname),
  },
  // The Docker image (see Dockerfile) sets this to get a self-contained
  // .next/standalone server with only the node_modules files it needs.
  // Regular builds (local, Jenkins Build/Test stages) keep using `next start`.
  output: process.env.NEXT_OUTPUT_STANDALONE === "1" ? "standalone" : undefined,
  // Moved from vercel.json (M0-22). No CSP yet: it needs testing against Supabase and the charts.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
