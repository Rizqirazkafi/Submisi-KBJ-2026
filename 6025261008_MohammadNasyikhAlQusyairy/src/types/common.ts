export type JsonPrimitive = string | number | boolean | null;
export type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue };
export type JsonObject = { [key: string]: JsonValue };

export type DurabilityId = 'D0' | 'D1' | 'D2' | 'D3';
export type FailureModel = 'F1' | 'F2' | 'F4';
export type Mitigation = 'none' | 'recovery_gate';
export type OracleOutcome = 'O1' | 'O2' | 'O3' | 'O4' | 'O5';
