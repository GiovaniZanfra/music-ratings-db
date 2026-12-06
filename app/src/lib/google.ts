import "server-only";
import { createSign } from "node:crypto";

// Talks to Google with the same service account the ingestion uses
// (GCP_SA_JSON, the JSON key as one string). No SDK: a signed JWT is
// exchanged for an access token, then plain REST calls.

const SCOPES = [
  "https://www.googleapis.com/auth/spreadsheets",
  "https://www.googleapis.com/auth/drive.readonly", // to find the spreadsheet by name
];

type ServiceAccount = { client_email: string; private_key: string; token_uri?: string };

export class GoogleError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let token: { value: string; expires: number } | null = null;

function serviceAccount(): ServiceAccount {
  const raw = process.env.GCP_SA_JSON;
  if (!raw) throw new GoogleError(500, "A variável GCP_SA_JSON não está configurada.");
  try {
    return JSON.parse(raw);
  } catch {
    throw new GoogleError(500, "GCP_SA_JSON não é um JSON válido.");
  }
}

const b64url = (input: string | Buffer) => Buffer.from(input).toString("base64url");

async function accessToken(): Promise<string> {
  if (token && token.expires > Date.now() + 60_000) return token.value;

  const sa = serviceAccount();
  const aud = sa.token_uri || "https://oauth2.googleapis.com/token";
  const now = Math.floor(Date.now() / 1000);
  const unsigned =
    b64url(JSON.stringify({ alg: "RS256", typ: "JWT" })) +
    "." +
    b64url(JSON.stringify({ iss: sa.client_email, scope: SCOPES.join(" "), aud, iat: now, exp: now + 3600 }));
  const signature = createSign("RSA-SHA256").update(unsigned).sign(sa.private_key);

  const res = await fetch(aud, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer",
      assertion: `${unsigned}.${b64url(signature)}`,
    }),
    cache: "no-store",
  });
  if (!res.ok) throw new GoogleError(502, `O Google recusou a credencial (${res.status}).`);
  const data = await res.json();
  token = { value: data.access_token, expires: Date.now() + data.expires_in * 1000 };
  return token.value;
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** JSON request to a Google API, retrying rate limits and server errors. */
export async function google<T = any>(url: string, init: RequestInit = {}): Promise<T> {
  const auth = await accessToken();
  for (let attempt = 1; ; attempt++) {
    const res = await fetch(url, {
      ...init,
      headers: { ...init.headers, authorization: `Bearer ${auth}`, "content-type": "application/json" },
      cache: "no-store",
    });
    if (res.ok) return res.json();
    if ((res.status === 429 || res.status >= 500) && attempt < 4) {
      await sleep(400 * 2 ** attempt);
      continue;
    }
    let message = `${res.status}`;
    try {
      message = (await res.json()).error?.message ?? message;
    } catch {}
    throw new GoogleError(res.status === 404 ? 404 : 502, `Google: ${message}`);
  }
}
