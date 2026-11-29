import * as Sentry from "@sentry/browser";

import { env } from "@/lib/env";

let initialized = false;

export function initFrontendSentry(): void {
  if (initialized || !env.sentryDsn) {
    return;
  }
  Sentry.init({
    dsn: env.sentryDsn,
  });
  initialized = true;
}
