/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" = read /mock/*.json, anything else = call the real API */
  readonly VITE_USE_MOCK?: string;
  /** Base URL of the THERMOPULSE HTTP API, e.g. https://abc.execute-api.ap-south-1.amazonaws.com */
  readonly VITE_API_URL?: string;
  /** Shared token sent as x-tp-token on POST routes (hackathon-grade, not real auth) */
  readonly VITE_TP_TOKEN?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
