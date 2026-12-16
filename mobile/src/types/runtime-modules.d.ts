// Expo's native packages do not ship declarations for every SDK 57 platform
// entry point. Keep the app's strict typecheck deterministic in CI and local
// Windows checkouts without changing the runtime modules.
declare module "expo-secure-store" {
  export function getItemAsync(key: string): Promise<string | null>;
  export function setItemAsync(key: string, value: string): Promise<void>;
  export function deleteItemAsync(key: string): Promise<void>;
}

declare module "expo-linking" {
  export function createURL(path?: string): string;
}

declare module "expo-web-browser" {
  export function openAuthSessionAsync(url: string, redirectUrl?: string): Promise<{ type: string; url?: string }>;
}

declare module "expo-crypto" {
  export const CryptoDigestAlgorithm: { SHA256: string };
  export function randomUUID(): string;
  export function getRandomBytesAsync(length: number): Promise<Uint8Array>;
  export function digestStringAsync(algorithm: string, data: string): Promise<string>;
}

declare const process: {
  env: Record<string, string | undefined>;
};
