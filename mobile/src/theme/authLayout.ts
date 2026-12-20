import { layout } from "./tokens";

/** Compact artwork keeps real sign-in actions ahead of decorative content on short or magnified screens. */
export function shouldUseCompactAuthLayout(width: number, height: number, top: number, bottom: number, fontScale: number): boolean {
  const usableHeight = height - Math.max(0, top) - Math.max(0, bottom);
  return width < layout.compactBreakpoint || usableHeight < 760 || fontScale > 1.15;
}
