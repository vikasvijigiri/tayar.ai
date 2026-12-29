# Tayar.ai approved 10-screen reference set

Original PNGs are saved in the owner's Tayar.ai / Design references folder, numbered 01–10. The reference set is a design target, not a pixel-baseline approval or a statement that demo data is real.

| Reference | Native implementation |
|---|---|
| 01 Welcome | WelcomeArtwork, existing OTP/Google auth |
| 02 Today | TodayScreen, live goals/streak/metrics |
| 03 Learn | LearnScreen, searchable responsive catalogue, local reference-derived train/SSC artwork |
| 04 Details | CourseDiscovery detail modal and verified question availability |
| 05 Practice | PracticeScreen, progress/timer, options, hint |
| 06 Result | PracticeScreen answer state, server feedback and numbered explanation |
| 07 Progress | ProgressScreen, real topic metrics and recent answer outcomes |
| 08 Revision | RevisionScreen, live priority, saved practice navigation |
| 09 Checkout | ProScreen preview; paid checkout is explicitly unavailable pending verified store pricing, receipts and entitlements |
| 10 Profile | Services screen, account controls, profile nav, membership preview |

Visual fidelity must be checked on the same viewport, OS, font scale and deterministic test data. The screenshots contain example ratings, names, prices, courses and metrics; do not fabricate these in production. Use one native navigation system. Use live text and controls; never embed a screenshot as a full screen. Accessibility and device adaptation take precedence over fixed pixels. Current iteration is not an exact-match claim: device screenshots and review of differences are still required. Billing and several mockup-only capabilities require additional backend/product implementation.

Second fidelity increment: real reference-derived mentor image, separate daily-goal and streak cards, a responsive layout, recent-history accuracy chart, derived milestones, lowest-accuracy topic cards, and non-transactional checkout states. The original artwork is preserved; optimized crops are not pixel baselines.


## Pixel fidelity and premium motion release standard

The owner requires **pixel-level fidelity** to the ten original designs. Compare the real native screenshot to the corresponding original at a matched content viewport, orientation, font scale, theme, deterministic fixture and settled animation state. Exclude the mockup's decorative physical phone frame and non-app OS chrome from the design comparison; never use a whole screenshot as an interactive screen. Review alignment, dimensions, spacing, typefaces/weight/line height, colors, illustration crops, icons, shadows, borders, and bottom navigation. Differences due to dynamic real data, unsupported mockup-only features or accessibility settings must be explicitly recorded rather than called an exact match.

The original mockup and an independently reviewed native regression baseline serve different purposes. The original is the design target; native baselines use the existing Pixelmatch policy (zero detected changed pixels, anti-aliasing included, fixed 0.1 perceptual threshold). Never approve the candidate as its own baseline, weaken the gate, or report pixel-level success without both visual design review and valid native evidence. A pending or failed required visual check blocks claiming visual acceptance; production promotion requires all applicable checks and approvals. See `audits/engineering/baselines/README.md`.

### Motion performance and ergonomics

- Press feedback: 90 ms ease-out to 97.5% scale; 140 ms release; native Android ripple. No artificial delay to the action or blocked taps.
- Navigation: 220 ms subtle native-opacity transition, with a stable layout and immediately readable metrics. Native course detail transitions respect system Reduce Motion.
- Major successes: the existing bounded 32-piece, 1.25 s verified-sign-in confetti effect. Reserve larger effects for meaningful milestones, not routine screen navigation.
- Use native-driven transform and opacity, bounded one-shot animations, optimized local artwork and existing React Native primitives. No perpetual particles, animation libraries, video backgrounds, JS frame loops or expensive layout animation solely for decoration.
- Respect OS Reduce Motion by default while its preference is unknown, cancel active motion when it is enabled, preserve native accessibility roles/labels/state and minimum touch targets, and stop animations on unmount.
- Target a smooth 60 Hz experience on representative mid-range Android devices. Measure actual frame pacing on device before asserting performance; a passing build or source test is not evidence of smooth frame delivery.
