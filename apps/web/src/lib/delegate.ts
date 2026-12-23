import "server-only";
import { cookies } from "next/headers";
import { SESSION_COOKIE } from "./constants";
import { env } from "./env";
import { discover } from "./oidc";

/**
 * A short-lived token of the signed-in person that only one other product accepts (RFC 8693, from Core). It stays on
 * the server. Null when Core refuses or does not answer.
 */
export async function tokenFor(product: string, scope?: string): Promise<string | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return null;
  try {
    const { token_endpoint } = await discover();
    const response = await fetch(token_endpoint, {
      method: "POST",
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
      body: new URLSearchParams({
        grant_type: "urn:ietf:params:oauth:grant-type:token-exchange",
        client_id: env().OIDC_CLIENT_ID,
        ...(env().OIDC_CLIENT_SECRET ? { client_secret: env().OIDC_CLIENT_SECRET } : {}),
        subject_token: token,
        subject_token_type: "urn:ietf:params:oauth:token-type:access_token",
        audience: product,
        ...(scope ? { scope } : {}),
      }),
    });
    if (!response.ok) return null;
    return ((await response.json()) as { access_token?: string }).access_token ?? null;
  } catch {
    return null;
  }
}
