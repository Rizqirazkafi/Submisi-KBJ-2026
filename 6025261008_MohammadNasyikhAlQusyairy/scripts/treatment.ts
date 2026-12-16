#!/usr/bin/env node
import { DPoPDurabilityExperiment } from '@/DPoPDurabilityExperiment.ts';

new DPoPDurabilityExperiment().runSelectedTreatment().then((code) => {
  process.exitCode = code;
}).catch((error) => {
  console.error(`[TREATMENT GAGAL] ${error.stack || error.message}`);
  process.exitCode = 1;
});
