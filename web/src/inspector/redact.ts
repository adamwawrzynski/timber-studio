/** Marker left in text where a secret was; `RedactedText` turns it into a padlock. */
export const REDACTED = "[redacted]";

const SECRET_KEY = /key|token|secret|password|authorization/i;
// sk-… keys, "Bearer …" headers, and 32+ char base64/hex runs (hyphen excluded so UUIDs and step ids survive)
const SECRET_VALUE = /sk-[A-Za-z0-9_-]{8,}|Bearer\s+\S+|[A-Za-z0-9+/=_]{32,}/g;

export const redactString = (s: string): string => s.replace(SECRET_VALUE, REDACTED);

/** Deep copy of `value` with secret-looking values replaced; the only way event data may reach the DOM. */
export function redact(value: unknown): unknown {
  if (typeof value === "string") return redactString(value);
  if (Array.isArray(value)) return value.map(redact);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, SECRET_KEY.test(k) ? REDACTED : redact(v)]));
  }
  return value;
}
