import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createHash } from "node:crypto";
import { PNG } from "pngjs";
import { visualAcceptance } from "./visual-acceptance.mjs";
import { verifyBaselineReview } from "./verify-baseline-review.mjs";

function png(filepath, color, width = 2, height = 2) {
  const image = new PNG({ width, height });
  for (let i = 0; i < image.data.length; i += 4) image.data.set([color, color, color, 255], i);
  fs.writeFileSync(filepath, PNG.sync.write(image));
}

// Synthetic unit-test PNGs are not application screenshots or approved references.
function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "visual-test-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const candidatePath = path.join(root, "candidate.png");
  const provenancePath = path.join(root, "candidate-provenance.txt");
  const baselineDir = path.join(root, "baseline");
  const outputDir = path.join(root, "output");
  fs.mkdirSync(baselineDir);
  const baselinePath = path.join(baselineDir, "login.png");
  const metaPath = path.join(baselineDir, "login.json");
  const candidateSha = "a".repeat(40);
  fs.writeFileSync(provenancePath, `candidate_sha=${candidateSha}\nbuild_sha=${candidateSha}\n`);
  png(candidatePath, 0);
  const options = { candidatePath, provenancePath, baselineDir, outputDir, reviewVerifier: async () => ({ verified: true, review_commit: "d".repeat(40) }) };
  function reference(color = 0, patch = {}) {
    png(baselinePath, color);
    const meta = {
      schema_version: 1, screen: "login", device_profile: "android-api35-aosp-x86_64-pixel_2",
      reference_commit: "b".repeat(40), reference_run_id: "1",
      sha256: createHash("sha256").update(fs.readFileSync(baselinePath)).digest("hex"),
      width: 2, height: 2,
      approval_review_url: "https://github.com/example/test/pull/1#pullrequestreview-2", ...patch,
    };
    fs.writeFileSync(metaPath, JSON.stringify(meta));
  }
  async function run(extra = {}) {
    const result = await visualAcceptance({ ...options, ...extra });
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(outputDir, "visual-summary.json"))), result.summary);
    return result;
  }
  return { candidatePath, provenancePath, baselinePath, metaPath, outputDir, reference, run, candidateSha };
}

test("missing baseline is pending and a required approval fails closed", async (t) => {
  const f = fixture(t);
  assert.equal((await f.run()).summary.status, "pending");
  assert.equal((await f.run()).exitCode, 0);
  const required = await f.run({ requireApproved: true });
  assert.equal(required.summary.status, "pending");
  assert.equal(required.exitCode, 1);
  assert.equal(fs.existsSync(f.baselinePath), false); // No self-approval.
  assert.equal(fs.existsSync(f.metaPath), false);
});

test("matching, reviewed reference yields real Pixelmatch evidence", async (t) => {
  const f = fixture(t);
  f.reference();
  const { summary, exitCode } = await f.run({ requireApproved: true });
  assert.equal(exitCode, 0);
  assert.equal(summary.status, "passed");
  assert.equal(summary.candidate_sha, f.candidateSha);
  assert.equal(summary.candidate_sha256, summary.baseline_sha256);
  assert.equal(summary.changed, 0);
  assert.equal(summary.pixels, 4);
  assert.equal(summary.ratio, 0);
  assert.equal(fs.existsSync(path.join(f.outputDir, "visual-diff.png")), true);
});

test("a changed screenshot fails even an optional baseline check", async (t) => {
  const f = fixture(t);
  f.reference(255);
  const { summary, exitCode } = await f.run();
  assert.equal(exitCode, 1);
  assert.equal(summary.status, "failed");
  assert.equal(summary.changed, 4);
  assert.equal(summary.ratio, 1);
  assert.equal(fs.existsSync(path.join(f.outputDir, "visual-diff.png")), true);
});

test("partial, tampered or invalid reference cannot pass", async (t) => {
  const f = fixture(t);
  png(f.baselinePath, 0);
  assert.equal((await f.run()).exitCode, 1);
  f.reference(0, { approval_review_url: "" });
  assert.equal((await f.run()).exitCode, 1);
  f.reference();
  png(f.baselinePath, 255);
  assert.match((await f.run()).summary.reason, /digest/);
});

test("dimension mismatch fails and does not retain stale diff", async (t) => {
  const f = fixture(t);
  f.reference();
  assert.equal((await f.run()).exitCode, 0);
  png(f.candidatePath, 0, 3, 2);
  const result = await f.run();
  assert.equal(result.exitCode, 1);
  assert.match(result.summary.reason, /dimensions differ/);
  assert.equal(fs.existsSync(path.join(f.outputDir, "visual-diff.png")), false);
});

test("missing candidate, corrupt candidate and ambiguous commit provenance fail", async (t) => {
  const f = fixture(t);
  f.reference();
  fs.unlinkSync(f.candidatePath);
  assert.equal((await f.run()).exitCode, 1);
  fs.writeFileSync(f.candidatePath, "not a png");
  assert.equal((await f.run()).exitCode, 1);
  png(f.candidatePath, 0);
  fs.appendFileSync(f.provenancePath, "candidate_sha=" + "c".repeat(40) + "\n");
  assert.match((await f.run()).summary.reason, /ambiguous/);
});

test("identical reference without verified review is pending, not an acceptance pass", async (t) => {
  const f = fixture(t);
  f.reference();
  const result = await f.run({ requireApproved: true, reviewVerifier: async () => ({ verified: false, reason: "review unavailable" }) });
  assert.equal(result.exitCode, 1);
  assert.equal(result.summary.status, "pending");
  assert.equal(result.summary.changed, 0);
  assert.equal(result.summary.approval_verified, false);
});

test("GitHub API checks independent approval and the exact content reviewed", async (t) => {
  const f = fixture(t);
  f.reference();
  const reference = JSON.parse(fs.readFileSync(f.metaPath));
  const reviewedCommit = "d".repeat(40);
  const pull = { merged: true, base: { repo: { full_name: "example/test" } }, user: { login: "author" } };
  const review = { state: "APPROVED", author_association: "COLLABORATOR", user: { login: "reviewer" }, commit_id: reviewedCommit };
  const content = (filepath) => ({ type: "file", encoding: "base64", content: fs.readFileSync(filepath).toString("base64") });
  let reviewedImage = content(f.baselinePath);
  let reviewedMetadata = content(f.metaPath);
  const request = async (url) => {
    const path = new URL(url).pathname;
    let payload;
    if (path.endsWith("/pulls/1")) payload = pull;
    else if (path.endsWith("/pulls/1/reviews/2")) payload = review;
    else if (path.endsWith("/login.png")) payload = reviewedImage;
    else if (path.endsWith("/login.json")) payload = reviewedMetadata;
    else throw new Error("unexpected URL");
    if (path.includes("/contents/")) assert.equal(new URL(url).searchParams.get("ref"), reviewedCommit);
    return { ok: true, json: async () => payload };
  };
  const verify = () => verifyBaselineReview(reference, { repository: "example/test", token: "mock-token", request });
  assert.deepEqual(await verify(), { verified: true, review_commit: reviewedCommit });
  assert.equal((await verifyBaselineReview(reference, { repository: "example/test", token: "" })).verified, false);
  await assert.rejects(verifyBaselineReview(reference, { repository: "other/test", token: "mock-token", request }), /current repository/);

  pull.merged = false;
  await assert.rejects(verify(), /merged pull request/);
  pull.merged = true;
  review.user.login = "author";
  await assert.rejects(verify(), /different trusted/);
  review.user.login = "reviewer";
  review.state = "DISMISSED";
  await assert.rejects(verify(), /approved review/);
  review.state = "APPROVED";
  const originalImage = reviewedImage;
  reviewedImage = { ...reviewedImage, content: Buffer.from("different").toString("base64") };
  await assert.rejects(verify(), /different screenshot/);
  reviewedImage = originalImage;
  reviewedMetadata = { ...reviewedMetadata, content: Buffer.from(JSON.stringify({ ...reference, reference_run_id: "2" })).toString("base64") };
  await assert.rejects(verify(), /different baseline metadata/);
});


test("all redesigned screens use independently named baselines and reject traversal", async (t) => {
  const f=fixture(t);
  f.reference(0,{screen:"today"});
  fs.renameSync(f.baselinePath,path.join(path.dirname(f.baselinePath),"today.png"));
  fs.renameSync(f.metaPath,path.join(path.dirname(f.metaPath),"today.json"));
  const result=await f.run({screen:"today",requireApproved:true});
  assert.equal(result.summary.status,"passed");
  assert.equal(result.summary.screen,"today");
  await assert.rejects(visualAcceptance({screen:"../login"}),/Unsupported visual screen/);
});

test("multi-screen suite does not report absent screenshots as passed", async (t) => {
  const {visualSuite}=await import("./visual-suite.mjs");
  const f=fixture(t);
  const input=path.join(f.outputDir,"input");
  fs.mkdirSync(input,{recursive:true});
  png(path.join(input,"today.png"),0);
  const {summary,exitCode}=await visualSuite({inputDir:input,provenancePath:f.provenancePath,privateOutput:path.join(f.outputDir,"private"),baselineDir:path.dirname(f.baselinePath),requireApproved:true});
  assert.equal(exitCode,1);
  assert.deepEqual(summary.counts,{passed:0,pending:1,failed:8});
  assert.equal(summary.results.find(r=>r.screen==="today").status,"pending");
});
