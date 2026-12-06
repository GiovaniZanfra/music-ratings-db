import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The repo root (one level up) has its own files; this app is self-contained.
  turbopack: { root: __dirname },
  async headers() {
    // Personal app with no login: keep it out of search engines.
    return [{ source: "/:path*", headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }] }];
  },
};

export default nextConfig;
