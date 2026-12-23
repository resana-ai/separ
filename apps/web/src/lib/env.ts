import "server-only";
import { z } from "zod";

/** Server-side configuration, validated once. Values come from the Helm ConfigMap / ExternalSecret. */

const schema = z.object({
  /** Where this server reaches separ-api inside the cluster or the compose network. */
  API_INTERNAL_URL: z.url().default("http://localhost:9330"),
  /** This app's public address (the OIDC redirect and cookie security follow it). */
  APP_URL: z.url().default("http://localhost:3330"),
  /** Resana Core's issuer: sign-in discovery and token verification. */
  OIDC_ISSUER: z.url().default("http://localhost:8080"),
  /** Issuer as the browser sees it, when it differs from the in-cluster address (local compose). */
  OIDC_PUBLIC_ISSUER: z.url().optional(),
  /** The public PKCE client this app is registered as in Core. */
  OIDC_CLIENT_ID: z.string().default("separ-web"),
  /** Only for a confidential client; the registered clients are public. */
  OIDC_CLIENT_SECRET: z.string().optional(),
  /** Scopes the sign-in asks Core for. Core grants the staff scopes (separ.console:*) to staff alone and the core.* scopes of the client by default. */
  OIDC_SCOPES: z.string().default(
    "openid profile email offline_access core.me:read separ.cases:read separ.cases:write separ.reviews:read separ.reviews:write separ.calculations:write separ.questions:read separ.questions:write separ.letters:write separ.lawyers:read separ.shares:write separ.consultations:write separ.console:read separ.console:write core.ai:use core.agents:write core.approvals:write",
  ),
  /** Signs the short-lived cookies of a login in flight; at least 32 characters, from Vault. */
  SESSION_SECRET: z.string().min(32).default("dev-only-session-secret-change-me-000000"),
});

export type Env = z.infer<typeof schema>;

let cached: Env | undefined;

export function env(): Env {
  cached ??= schema.parse(process.env);
  return cached;
}
