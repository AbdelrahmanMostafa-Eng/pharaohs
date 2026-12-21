// Types for verify.js, a byte copy of hieroglyphics/ledger/verify.js (see tools/site_data.py). Hand-written.
export interface Anchor { seq: number; hash: string }
export interface VerifyResult {
  valid: boolean;
  count: number;
  head: Anchor | null;
  error: { code: string; line: number | null; message: string } | null;
}
export function parseAnchor(value: string | Anchor): Anchor;
export function verifyLedger(text: string, options?: { anchor?: Anchor | null }): Promise<VerifyResult>;
