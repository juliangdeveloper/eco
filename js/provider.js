import { DEFAULT_MODEL } from "./config.js";
import { setting } from "./storage.js";

export const PROVIDERS = {
  openrouter: { label: "OpenRouter", keyLabel: "OpenRouter key", keySetting: "openrouterKey", modelSetting: "model", defaultModel: DEFAULT_MODEL, url: "https://openrouter.ai/api/v1/chat/completions" },
  xai: { label: "Grok (xAI)", keyLabel: "xAI key", keySetting: "xaiKey", modelSetting: "xaiModel", defaultModel: "grok-4.7", url: "https://api.x.ai/v1/chat/completions" }
};

export const XAI_MODELS = ["grok-4.7", "grok-4.6", "grok-4.5", "grok-4.3", "grok-4.20-0309-reasoning", "grok-4.20-0309-non-reasoning"];

export const REASONING_EFFORTS = ["xhigh", "max", "high", "medium", "low", "minimal"];
export const DEFAULT_REASONING = "xhigh";

export function providerId() {
  const stored = setting("provider");
  return PROVIDERS[stored] ? stored : "openrouter";
}

export function provider(id = providerId()) {
  return PROVIDERS[id] || PROVIDERS.openrouter;
}

export function providerKey() {
  return setting(provider().keySetting);
}

export function providerModel() {
  const active = provider();
  return setting(active.modelSetting) || active.defaultModel;
}

export function providerReasoning() {
  const stored = setting("reasoningEffort");
  return REASONING_EFFORTS.includes(stored) ? stored : DEFAULT_REASONING;
}

export function providerHeaders(key, origin, title) {
  const headers = { "Content-Type": "application/json", Authorization: "Bearer " + key };
  if (providerId() === "openrouter") {
    headers["HTTP-Referer"] = origin;
    headers["X-Title"] = title;
  }
  return headers;
}

export function providerConfig() {
  return { key: providerKey(), model: providerModel(), url: provider().url, provider: providerId(), reasoning: providerReasoning() };
}

export function hasProviderKey() {
  return Boolean(providerKey());
}
