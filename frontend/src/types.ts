export interface BackendStatus {
  label: string;
  enabled: boolean;
  connected: boolean;
  engine: "rust" | "python" | "python_fallback";
  fallback_count: number;
  last_error: string | null;
  protocol: number;
  url?: string;
  has_token?: boolean;
}

export interface Profile {
  entry_id?: string;
  entity_id: string;
  name: string;
  module: "statistics" | "jet";
  available?: boolean;
  settings?: Record<string, unknown>;
  has_calendar_url?: boolean;
}

export interface Hass {
  connected?: boolean;
  user?: { is_admin?: boolean };
  config?: { time_zone?: string };
  states: Record<string, { state: string; attributes: Record<string, unknown> }>;
  callWS<T>(message: Record<string, unknown>): Promise<T>;
}

export interface DLRGCard extends HTMLElement {
  hass: Hass;
  setConfig(config: Record<string, unknown>): void;
}
