import { registerOTel } from "@vercel/otel";
import { unfit } from "./lib/production";

export function register() {
  const wrong = unfit(process.env);
  if (wrong.length && process.env.NEXT_RUNTIME === "nodejs") {
    console.error(`Not fit for production, set: ${wrong.join(", ")}`);
    process.exit(1); // after an error here Next would stay up and answer 500
  }
  registerOTel({ serviceName: "separ-web" }); // exports OTLP to OTEL_EXPORTER_OTLP_ENDPOINT
}
