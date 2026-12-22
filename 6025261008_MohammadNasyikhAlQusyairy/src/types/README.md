# Shared Type Definitions

Seluruh deklarasi `interface` telah dipindahkan ke folder ini dan diubah menjadi `type`.

- `common.ts`: JSON, durabilitas, failure model, mitigasi, oracle
- `experiment.ts`: konfigurasi, trial, matriks, run workspace, hasil treatment
- `redis.ts`: Redis reply/client/read client
- `ledger.ts`: event dan record ledger
- `replay.ts`: replay state, HTTP response, probe, restoration, dan hasil replay
- `crypto.ts`: JWK, JWT, access token, dan DPoP
- `infrastructure.ts`: Docker, LazyFS, resource server, serta trial context
- `treatment.ts`: treatment facade dan dataset source
- `dataset.ts`: trial CSV record
- `resume.ts`: resume result
- `matrix.ts`: RQ2 protocol row

Gunakan `@/types/index.ts` sebagai barrel export untuk import lintas modul.
