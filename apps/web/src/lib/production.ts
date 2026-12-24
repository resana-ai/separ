/** The names of settings that are missing, local or shipped as an example; empty outside production. */
export function unfit(env: Record<string, string | undefined>): string[] {
  if (env.ENVIRONMENT !== "production") return [];
  const https = ["APP_URL", "OIDC_ISSUER"].filter((name) => !env[name]?.startsWith("https://"));
  const secret = env.SESSION_SECRET ?? "";
  return [
    ...https,
    ...(env.API_INTERNAL_URL ? [] : ["API_INTERNAL_URL"]),
    ...(secret.length < 32 || secret.startsWith("dev-only") ? ["SESSION_SECRET"] : []),
  ];
}
