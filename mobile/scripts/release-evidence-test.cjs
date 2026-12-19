const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const test = require("node:test");
const sha = "a".repeat(40);
const script = path.join(__dirname, "check-release-evidence.cjs");
function fixture(run) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "release-evidence-"));
  const write = (name, data) => fs.writeFileSync(path.join(dir, name), data);
  try {
    write("coverage-status.json", JSON.stringify({smoke:"passed",auth_validation:"passed",authenticated_navigation:"passed"}));
    write("candidate-provenance.txt", "candidate_sha="+sha+"\nbuild_sha="+sha+"\n"+"b".repeat(64)+"  app-release.apk\n");
    for (const file of ["smoke.xml","auth-validation.xml","authenticated-navigation.xml"]) write(file,'<testsuite failures="0" errors="0" skipped="0"><testcase name="fixture"/></testsuite>');
    write("final-screen.png", Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),Buffer.alloc(32)]));
    const check = () => spawnSync(process.execPath,[script,dir,sha],{encoding:"utf8"});
    run(write, check);
  } finally { fs.rmSync(dir,{recursive:true,force:true}); }
}
test("accepts complete synthetic evidence shape",()=>fixture((write,check)=>assert.equal(check().status,0)));
test("rejects skipped authenticated navigation",()=>fixture((write,check)=>{write("coverage-status.json",JSON.stringify({smoke:"passed",auth_validation:"passed",authenticated_navigation:"not_run"}));assert.notEqual(check().status,0)}));
test("rejects mismatched build provenance",()=>fixture((write,check)=>{write("candidate-provenance.txt","candidate_sha="+sha+"\nbuild_sha="+"c".repeat(40)+"\n"+"b".repeat(64)+"  app-release.apk\n");assert.notEqual(check().status,0)}));
test("rejects failed JUnit evidence",()=>fixture((write,check)=>{write("authenticated-navigation.xml",'<testsuite failures="1"><testcase><failure/></testcase></testsuite>');assert.notEqual(check().status,0)}));
