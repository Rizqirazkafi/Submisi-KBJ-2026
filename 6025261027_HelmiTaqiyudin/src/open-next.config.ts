import { defineCloudflareConfig } from "@opennextjs/cloudflare";

// No incremental cache, tag cache or queue: every request must render and hit the database.
export default defineCloudflareConfig({});
