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


### Login motion evidence

Cold process launch is measured separately from warmed press/release and scroll gestures. The warmed scenario uses a clean, unauthenticated viewport; it confirms local empty-number validation before repeated Continue presses (no OTP request). Perfetto traces and Android gfxinfo are retained with each candidate's native QA evidence. Missing frame samples are not a pass. The indicative 60 Hz target for warmed actions is at least 50 frames, p95 at most 17 ms, and janky-frame fraction at most 5%; this is diagnostic, not a replacement for approved release budgets or representative physical-device measurements. Native bundled artwork appears immediately without simultaneous default image crossfades; user-triggered native motion and Reduce Motion support remain intact. Never declare a pixel-perfect or performance pass from compilation alone.

### Screen 01: next visual refinement candidate

Target: at most 5% normalized pixels exceeding a 16/255 maximum-channel difference against the original login reference, using the unchanged diagnostic crop and comparison. This target is not an independently approved native baseline. The hero translation follows measured one-reference-pixel edge offset, without changing layout or touch targets; the footer background now fills an unpadded outer surface. The Android standard-font-scale heading and action labels use one bundled Poppins Bold face (SIL OFL, included license) installed at prebuild without downloading a runtime font. Large accessibility text and non-Android platforms retain system typography. Ratings/review counts remain truthful live native labels, and the single-country phone field does not pretend to offer a country selector. Native screenshot verification is still pending.
