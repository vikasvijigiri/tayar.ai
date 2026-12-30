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


## Authenticated screen expansion

The original ten design PNGs remain the baseline. Screen 02 (Today) must be measured using actual Android screenshots, not a mockup. Each reference-backed screen must have less than 6% discrepant pixels using the established RGB tolerance of 16 and a documented fixed app-viewport crop excluding mock device hardware and OS-only status/navigation bars. Freeze the crop before measuring and report the raw discrepancy; do not exclude changed content or substitute synthetic reference imagery. Intentional truthful content differences are documented, not silently masked. Review font scaling, touch targets, reduced motion, navigation, and native frame timing separately.

The synthetic local Firebase emulator journey exports only nine explicitly allowlisted authenticated screenshots after successful navigation and persisted practice verification. No cloud authentication screenshots, OTP screenshots, or private logs are published. The evidence is not production authentication acceptance.

Inventory: 01 sign-in; 02 Today; 03 Learn; 04 Course details; 05 Practice; 06 Answer result; 07 Progress; 08 Revision; 09 Pro checkout; 10 Profile. Audit secondary destinations and states as well: OTP, course search/filter/no-results, hints, restart confirmation/cancel, saved sessions, loading/error/offline/retry, membership unavailable, sign-out and account lifecycle. Every actionable card, tab, button, menu and back path must lead to its intended real destination or explicitly communicate unavailable functionality. Do not add fake learner data, ratings, unsupported courses, or checkout capabilities. For destinations without an original reference, use the same design tokens and verify navigation and accessibility rather than inventing a fidelity score. Merge each refinement only after native evidence and applicable CI pass, sync main/develop, and clean up obsolete branches.

### First authenticated native diagnostic baseline
Candidate 0b10b9a19c5f96a2994910f6f95b4b5134da4d6c, Android Device Emulator QA run 52653529576, synthetic artifact 18200874292. As a first diagnostic comparison (not a release gate), crop the framed reference at (54,86,886,1608) and native OS-excluded viewport at (0,64,1080,1796), resize the candidate to the reference crop with LANCZOS, count pixels with maximum RGB channel delta >16. This is a fixed approximate viewport crop; reference and device framing differ. Today 62.51%; Learn 64.68%; Course details 65.06%; Practice 38.06%; Answer result 60.25%; Progress 62.52%; Revision 63.73%; Checkout 71.57%; Profile 43.65%. None meets the strict <6% target. These raw measurements do not exclude truthful content differences. Further native visual and motion evidence is required before merge. The live catalogue has exactly three course records at this revision; the mockup illustrates six categories and fictional progress. Do not imply unsupported courses, mentors, progress, bookmarks, prices or enrolment.

Screen 03 candidate uses real catalogue cards, reference-derived local illustration crops, a compact responsive header/hero, accessible search/clear/filter controls and real course details. It preserves existing diagnostic practice and classroom information. The profile affordance is functional; mockup-only notification, bookmark and unsupported exam-category controls are intentionally not added as inactive controls.

### Combined 02/03 visual density iteration
Rework both screen layouts together: corrected Android top inset, small reference-aligned account and brand row, decorative mountain illustration extracted without controls or copy, compact hero, goal/metrics/card spacing, category and availability filters, plus three explicitly labelled real study-tool shortcuts to Practice, Revision and Progress. The live catalogue remains three actual exam courses. This is a candidate, not a visual pass: preserve the same diagnostic crop and exact threshold from the baseline, and collect new native evidence on the exact combined commit. Keep font scaling/wrapping and native feedback; small visual pills do not imply smaller tap regions. All 22 targeted component tests passed locally prior to native CI, with 100% statements, functions and lines and 92.3% branches in the targeted CourseDiscovery coverage. The expanded synthetic journey exercises both availability filters and the three study-tool navigation routes; cloud authentication still withholds screenshots and private logs.

### 02/03 native remeasurement and third iteration
On exact head 60c800e75c331d704cbba563c618f99a333169bb, synthetic Android QA run 52674271013 (artifact 18209800803), the unchanged diagnostic produced Today **60.89%** (down from 62.51%) and Learn **61.31%** (down from 64.68%). This is not an acceptance pass. Native evidence showed the header was still pushing the hero downward, Today metrics were too tall, and Learn cards duplicated status text. This iteration removes the avatar's effect on header height while retaining its 48dp action, uses reference-aligned horizontal metric tiles, incorporates the progress link into an accessible full-group action with actual metric hints, removes redundant card status and adjusts the native tab strip. Preserve all data-backed labels, normal font scaling, safe insets and actual practice/navigation actions. The reference has fictional example names/courses/metrics not supported by current live data; raw pixel discrepancy still counts those differences. No changes to the comparison crop/tolerance; require new native evidence.
Dependency audit on that head (run 52674270958) also identified GHSA-p9q2-3w37-w9wr in minimatch. Pin minimatch 11.0.31 within the existing Expo 57 dependency tree; regenerate the npm lockfile (only minimatch, brace-expansion and @isaacs/nonrecursive-glob-match package entries change). Fresh npm ci --ignore-scripts completed and npm audit --omit=dev --audit-level=moderate reported zero vulnerabilities. Exact full mobile TypeScript check passed with the regenerated lock; source smoke and 22 targeted tests passed with CourseDiscovery coverage 100% statements/lines/functions and 92.3% branches. Native build, visual and CI acceptance still pending.
