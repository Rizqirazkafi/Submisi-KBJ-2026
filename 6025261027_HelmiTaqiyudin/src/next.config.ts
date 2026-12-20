import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

// Recorded in /meta so every result row can be traced to exact versions.
function installedVersion(pkg: string): string {
  try {
    const file = path.join(process.cwd(), "node_modules", pkg, "package.json");
    return JSON.parse(readFileSync(file, "utf8")).version;
  } catch {
    return "unknown";
  }
}

function gitSha(): string {
  if (process.env.GIT_SHA) return process.env.GIT_SHA;
  try {
    return execSync("git rev-parse --short HEAD", { stdio: ["ignore", "pipe", "ignore"] })
      .toString()
      .trim();
  } catch {
    return "unknown";
  }
}

const noStore = [{ key: "Cache-Control", value: "no-store, max-age=0" }];

const nextConfig: NextConfig = {
  // Only the VPS image needs a self-contained server; Vercel and OpenNext use their own output.
  output: process.env.BUILD_TARGET === "vps" ? "standalone" : undefined,
  poweredByHeader: false,
  env: {
    BUILD_NEXT_VERSION: installedVersion("next"),
    BUILD_OPENNEXT_VERSION: installedVersion("@opennextjs/cloudflare"),
    BUILD_GIT_SHA: gitSha(),
    BUILD_TIME: new Date().toISOString(),
  },
  async headers() {
    return [
      { source: "/q/:n", headers: noStore },
      { source: "/s/:n", headers: noStore },
      { source: "/meta", headers: noStore },
    ];
  },
};

export default nextConfig;
