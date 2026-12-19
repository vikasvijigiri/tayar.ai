import { createHash } from "node:crypto";
import { requireVisualScreen } from "./visual-screens.mjs";

const commitPattern = /^[0-9a-f]{40}$/;
const reviewPattern = /^https:\/\/github\.com\/([A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+)\/pull\/([1-9]\d*)#pullrequestreview-([1-9]\d*)$/;
const baselineRoot = "audits/engineering/baselines";
const comparedFields = ["schema_version", "screen", "device_profile", "reference_commit", "reference_run_id", "sha256", "width", "height"];

function decodeFile(file) {
  if (file?.type !== "file" || file.encoding !== "base64" || typeof file.content !== "string") {
    throw new Error("Reviewed baseline content is unavailable");
  }
  return Buffer.from(file.content, "base64");
}

/** Confirm an independent review actually covered the same reference image and metadata.
 * Never use the approval URL as a network destination; query the canonical same-repo API.
 */
export async function verifyBaselineReview(reference, {
  repository = process.env.GITHUB_REPOSITORY,
  token = process.env.GITHUB_TOKEN,
  request = globalThis.fetch,
} = {}) {
  const screen = requireVisualScreen(reference.screen);
  if (!repository || !token) return { verified: false, reason: "GitHub repository and read-only token required to verify independent review" };
  const match = reviewPattern.exec(reference.approval_review_url);
  if (!match || match[1].toLowerCase() !== repository.toLowerCase()) {
    throw new Error("Baseline review must belong to the current repository");
  }
  const [, , pullNumber, reviewId] = match;
  const api = async (suffix) => {
    const response = await request(`https://api.github.com/repos/${repository}/${suffix}`, {
      headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) throw new Error(`Unable to verify baseline review (GitHub HTTP ${response.status})`);
    return response.json();
  };

  const [pull, review] = await Promise.all([
    api(`pulls/${pullNumber}`),
    api(`pulls/${pullNumber}/reviews/${reviewId}`),
  ]);
  if (pull?.merged !== true || pull.base?.repo?.full_name?.toLowerCase() !== repository.toLowerCase()) {
    throw new Error("Baseline review must refer to a merged pull request in this repository");
  }
  if (review?.state !== "APPROVED" || !["OWNER", "MEMBER", "COLLABORATOR"].includes(review.author_association) ||
      typeof review.user?.login !== "string" || typeof pull.user?.login !== "string" ||
      review.user.login.toLowerCase() === pull.user.login.toLowerCase() ||
      typeof review.commit_id !== "string" || !commitPattern.test(review.commit_id)) {
    throw new Error("Baseline requires an approved review from a different trusted repository contributor");
  }
  const [image, metadata] = await Promise.all([
    api(`contents/${baselineRoot}/${screen}.png?ref=${review.commit_id}`),
    api(`contents/${baselineRoot}/${screen}.json?ref=${review.commit_id}`),
  ]);
  const reviewedDigest = createHash("sha256").update(decodeFile(image)).digest("hex");
  if (reviewedDigest !== reference.sha256) throw new Error("Independent review covered a different screenshot");
  const reviewedMeta = JSON.parse(decodeFile(metadata).toString("utf8"));
  if (comparedFields.some((key) => reviewedMeta?.[key] !== reference[key])) {
    throw new Error("Independent review covered different baseline metadata");
  }
  return { verified: true, review_commit: review.commit_id };
}
