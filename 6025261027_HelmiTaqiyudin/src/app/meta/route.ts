import { connection } from "next/server";

// Build and deployment facts, saved with every measurement run.
export async function GET() {
  await connection();
  return Response.json({
    platform: process.env.PLATFORM ?? "unknown",
    dbRegion: process.env.DB_REGION ?? "unknown",
    dbMode: process.env.DB_MODE ?? "pool",
    dbOverride: process.env.ALLOW_DB_OVERRIDE === "1",
    next: process.env.BUILD_NEXT_VERSION,
    opennext: process.env.BUILD_OPENNEXT_VERSION,
    gitSha: process.env.BUILD_GIT_SHA,
    builtAt: process.env.BUILD_TIME,
    servedAt: new Date().toISOString(),
  });
}
