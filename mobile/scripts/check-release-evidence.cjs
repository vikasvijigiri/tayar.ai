const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const [dir, sha] = process.argv.slice(2);
assert(dir && /^[a-f0-9]{40}$/.test(sha || ""), "Usage: node check-release-evidence.cjs <qa-artifacts> <candidate-sha>");
const read = name => fs.readFileSync(path.join(dir,name),"utf8");
const coverage = JSON.parse(read("coverage-status.json"));
for (const name of ["smoke","auth_validation","authenticated_navigation"]) assert.equal(coverage[name],"passed",name+" did not pass");
const provenance = read("candidate-provenance.txt");
assert(provenance.split(/\r?\n/).includes("candidate_sha="+sha),"Candidate SHA mismatch");
assert(provenance.split(/\r?\n/).includes("build_sha="+sha),"Build SHA mismatch");
assert(/^[a-f0-9]{64}\s+.*\.apk$/m.test(provenance),"APK checksum missing");
for (const name of ["smoke.xml","auth-validation.xml","authenticated-navigation.xml"]) {
  const xml = read(name);
  assert(/<testsuite\b/.test(xml) && /<testcase\b/.test(xml),name+" lacks executed test cases");
  assert(!/<(?:failure|error|skipped)\b/.test(xml),name+" contains failed or skipped tests");
  for (const match of xml.matchAll(/\b(?:failures|errors|skipped)="(\d+)"/g)) assert.equal(Number(match[1]),0,name+" reports failures, errors or skips");
}
const png = fs.readFileSync(path.join(dir,"final-screen.png"));
assert(png.length > 24 && png.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])),"Valid screenshot evidence missing");
console.log("Automated evidence gate passed. Human visual review and production acceptance remain separate.");
