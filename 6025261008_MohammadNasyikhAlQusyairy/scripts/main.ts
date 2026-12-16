#!/usr/bin/env node
import { DPoPDurabilityExperiment } from '@/DPoPDurabilityExperiment.ts';

new DPoPDurabilityExperiment().main().then(() => {
  process.exitCode = 0;
}).catch((error) => {
  console.error(`[EKSPERIMEN GAGAL] ${error.stack || error.message}`);
  process.exitCode = 1;
});