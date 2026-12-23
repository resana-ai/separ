import "server-only";
import { tokenFor } from "./delegate";

export const SENDERS = ["jooya", "jaryan"] as const;
export type Sender = (typeof SENDERS)[number];

const SCOPES: Partial<Record<Sender, string>> = { jaryan: "jaryan.tracker:read" };

/** What Separ's API needs to read an offer from its product: the id of the handover and the person's token for it. */
export async function handoverRef(product: Sender, id: string) {
  return { product, id, token: await tokenFor(product, SCOPES[product]) };
}
