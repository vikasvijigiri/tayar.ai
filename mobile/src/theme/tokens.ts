/**
 * Tayar.ai mobile design tokens.
 *
 * Keep visual primitives here so screens share one source of truth.
 * Existing semantic color aliases are retained for a behavior-preserving migration.
 */
/** Source of truth: the accepted welcome screen, not illustrative learner data. */
export const welcomeTheme = {
  canvas:"#F6F0FC", ink:"#080A25", secondary:"#485777", surface:"#FCF9FF",
  field:"#FAF7FE", border:"#E6DBF9", strongBorder:"#B6A1F3", accent:"#6B27E7",
  lilac:"#F2E3FC", peach:"#FEEFE5", mint:"#DCFBEF", sky:"#E4F4FF",
  shadow:"#A28CC7", white:"#FFFFFF",
} as const;

export const colors = {
  background: welcomeTheme.canvas,
  surface: welcomeTheme.surface,
  surfaceRaised: welcomeTheme.lilac,
  textPrimary: welcomeTheme.ink,
  textSecondary: welcomeTheme.secondary,
  accentPrimary: welcomeTheme.accent,
  accentSecondary: "#4F18AA",
  accentWarm: "#925414",
  border: welcomeTheme.border,
  danger: "#B42335",
  success: "#087A56",
  overlay: "rgba(23, 19, 45, 0.42)",
} as const;

/** Backwards-compatible semantic aliases used by the existing screens. */
export const C = {
  bg: colors.background,
  panel: colors.surface,
  panel2: colors.surfaceRaised,
  text: colors.textPrimary,
  muted: colors.textSecondary,
  teal: colors.accentPrimary,
  blue: colors.accentSecondary,
  amber: colors.accentWarm,
  border: colors.border,
  red: colors.danger,
} as const;

export const spacing = {
  none: 0,
  xxs: 2,
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  '2xl': 24,
  '3xl': 32,
  '4xl': 40,
  '5xl': 48,
} as const;

export const radii = {
  xs: 6,
  sm: 10,
  md: 14,
  lg: 18,
  xl: 24,
  pill: 999,
} as const;

export const typography = {
  caption: 11,
  footnote: 12,
  small: 13,
  body: 15,
  bodyLarge: 17,
  titleSmall: 20,
  title: 24,
  display: 30,
} as const;

export const layout = {
  compactBreakpoint: 360,
  regularBreakpoint: 430,
  contentMaxWidth: 760,
  comfortableReadingWidth: 520,
  minimumTouchTarget: 48,
  minimumTabHeight: 56,
} as const;

export const motion = {
  pressIn: 90,
  pressScale: 0.975,
  arrivalOpacity: 0.94,
  fast: 140,
  standard: 220,
  emphasis: 320,
} as const;

export type ColorToken = keyof typeof colors;
export type SpacingToken = keyof typeof spacing;

export const visual = { violet: welcomeTheme.accent, violetDeep: "#41208C", lilac: welcomeTheme.lilac, peach: welcomeTheme.peach, sky: welcomeTheme.sky, mint: welcomeTheme.mint, rose: "#FCE5F1", white: "#FFFFFF" } as const;
