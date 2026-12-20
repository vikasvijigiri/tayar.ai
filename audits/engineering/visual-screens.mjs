// Fixed allowlist: screen names are never arbitrary paths.
export const authenticatedScreens = Object.freeze(["today","learn","course-details","practice","answer-result","progress","revision","pro-checkout","profile"]);
export const visualScreens = Object.freeze(["login", ...authenticatedScreens]);
export function requireVisualScreen(screen) {
  if (!visualScreens.includes(screen)) throw new Error("Unsupported visual screen");
  return screen;
}
