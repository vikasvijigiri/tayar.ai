import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { PNG } from "pngjs";
import { compareImages, pixelPolicy } from "./compare-images.mjs";
import { verifyBaselineReview } from "./verify-baseline-review.mjs";
import { requireVisualScreen } from "./visual-screens.mjs";

const root = path.dirname(fileURLToPath(import.meta.url));
const profile = "android-api35-aosp-x86_64-pixel_2";
const sha256 = (filepath) => createHash("sha256").update(fs.readFileSync(filepath)).digest("hex");
const commitHash = /^[0-9a-f]{40}$/;
const sha256Hash = /^[0-9a-f]{64}$/;

function readProvenance(filepath) {
  const lines = fs.readFileSync(filepath, "utf-8").split(/\r?\n/);
  const candidates = lines.filter((s) => s.startsWith("candidate_sha="));
  const builds = lines.filter((s) => s.startsWith("build_sha="));
  if (candidates.length !== 1 || builds.length !== 1) throw new Error("Candidate provenance is missing or ambiguous");
  const candidate = candidates[0].slice("candidate_sha=".length);
  const build = builds[0].slice("build_sha=".length);
  if (!commitHash.test(candidate) || !commitHash.test(build)) throw new Error("Invalid candidate/build revision");
  return { candidate_sha: candidate, build_sha: build };
}

function validatedReference(filepath, pngPath, screen) {
  const ref = JSON.parse(fs.readFileSync(filepath, "utf-8"));
  if (
    ref?.schema_version !== 1 || ref.screen !== screen || ref.device_profile !== profile ||
    typeof ref.reference_commit !== "string" || !commitHash.test(ref.reference_commit) ||
    typeof ref.reference_run_id !== "string" || !/^[1-9]\d*$/.test(ref.reference_run_id) ||
    typeof ref.sha256 !== "string" || !sha256Hash.test(ref.sha256) ||
    !Number.isSafeInteger(ref.width) || ref.width < 1 || !Number.isSafeInteger(ref.height) || ref.height < 1 ||
    typeof ref.approval_review_url !== "string" ||
    !/^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/pull\/[1-9]\d*#pullrequestreview-[1-9]\d*$/.test(ref.approval_review_url)
  ) throw new Error("Baseline metadata is incomplete or invalid");
  if (sha256(pngPath) !== ref.sha256) throw new Error("Baseline image digest does not match metadata");
  const image = PNG.sync.read(fs.readFileSync(pngPath));
  if (image.width !== ref.width || image.height !== ref.height) throw new Error("Baseline dimensions do not match metadata");
  return ref;
}

/** Compare the real native candidate. Never generate/refresh a baseline here. */
export async function visualAcceptance({ candidatePath, provenancePath, baselineDir, outputDir, requireApproved = false, reviewVerifier = verifyBaselineReview, screen = "login" }) {
  requireVisualScreen(screen);
  const baseline = path.join(baselineDir, `${screen}.png`);
  const approval = path.join(baselineDir, `${screen}.json`);
  const summaryPath = path.join(outputDir, "visual-summary.json");
  const diffPath = path.join(outputDir, "visual-diff.png");
  fs.mkdirSync(outputDir, { recursive: true });
  let summary = { schema_version: 1, screen, device_profile: profile, policy: pixelPolicy, status: "failed" };
  try {
    fs.rmSync(diffPath, { force: true });
    Object.assign(summary, readProvenance(provenancePath));
    const candidate = PNG.sync.read(fs.readFileSync(candidatePath));
    Object.assign(summary, { candidate_sha256: sha256(candidatePath), width: candidate.width, height: candidate.height });
    const hasBaseline = fs.existsSync(baseline);
    const hasApproval = fs.existsSync(approval);
    if (!hasBaseline && !hasApproval) {
      summary.status = "pending";
      summary.reason = "No independently reviewed baseline has been checked in";
    } else {
      if (!hasBaseline || !hasApproval) throw new Error("Baseline image and review metadata must both be present");
      const ref = validatedReference(approval, baseline, screen);
      Object.assign(summary, {
        baseline_sha256: ref.sha256,
        reference_commit: ref.reference_commit,
        reference_run_id: ref.reference_run_id,
        approval_review_url: ref.approval_review_url,
      });
      const comparison = compareImages(baseline, candidatePath, diffPath);
      Object.assign(summary, comparison);
      if (comparison.changed !== 0) {
        summary.reason = "Visual regression detected";
      } else {
        const verification = await reviewVerifier(ref);
        summary.approval_verified = verification.verified === true;
        if (summary.approval_verified) {
          summary.status = "passed";
          summary.review_commit = verification.review_commit;
        } else {
          summary.status = "pending";
          summary.reason = verification.reason || "Independent baseline review has not been verified";
        }
      }
    }
  } catch (error) {
    summary.reason = error instanceof Error ? error.message : "Unexpected visual comparison failure";
  }
  const pendingPath = `${summaryPath}.tmp`;
  fs.writeFileSync(pendingPath, JSON.stringify(summary, null, 2) + "\n");
  fs.renameSync(pendingPath, summaryPath);
  return { summary, exitCode: summary.status === "passed" || (summary.status === "pending" && !requireApproved) ? 0 : 1 };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = process.argv.slice(2);
  const [candidatePath, outputDir, flag] = args;
  if (!candidatePath || !outputDir || args.length > 3 || (flag && flag !== "--require-approved")) {
    throw new Error("Usage: visual-acceptance.mjs CANDIDATE.png OUTPUT_DIR [--require-approved]");
  }
  const { summary, exitCode } = await visualAcceptance({
    candidatePath,
    provenancePath: path.join(outputDir, "..", "candidate-provenance.txt"),
    baselineDir: path.join(root, "baselines"),
    outputDir,
    requireApproved: flag === "--require-approved",
  });
  // Only sanitized comparison metrics and commit/image hashes are reported.
  console.log(JSON.stringify(summary));
  process.exitCode = exitCode;
}
