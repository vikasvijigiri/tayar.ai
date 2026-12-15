const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { test } = require("node:test");
const root = path.resolve(__dirname, "..");
const output = fs.mkdtempSync(path.join(os.tmpdir(), "tayar-lifecycle-"));
execFileSync("npx", ["--no-install","tsc","--ignoreConfig","--strict","--target","ES2020","--module","commonjs","--lib","ES2020,DOM","--outDir",output,"src/api/accountLifecycle.ts"], {cwd:root,stdio:"inherit"});
const {submitLifecycleRequest}=require(path.join(output,"accountLifecycle.js"));
fs.rmSync(output,{recursive:true,force:true});
const id="11111111-1111-4111-8111-111111111111";
test("lifecycle exact receipt, request key, and malformed response rejection", async t=>{
 const original=global.fetch;
 t.after(()=>{global.fetch=original;});
 let calls=0;
 global.fetch=async(url,init)=>{
  calls++;
  assert.equal(url,"https://example.test/v1/me/deletion-requests");
  assert.equal(init.headers["Idempotency-Key"],id);
  assert.deepEqual(JSON.parse(init.body),{confirmation:"DELETE MY ACCOUNT"});
  return new Response(JSON.stringify({request_id:id,status:calls===1?"pending":"complete"}),{status:202});
 };
 await assert.rejects(submitLifecycleRequest("https://example.test","test","deletion",id,"yes"));
 assert.equal(calls,0);
 assert.deepEqual(await submitLifecycleRequest("https://example.test","test","deletion",id,"DELETE MY ACCOUNT"),{request_id:id,status:"pending"});
 await assert.rejects(submitLifecycleRequest("https://example.test","test","deletion",id,"DELETE MY ACCOUNT"),/Invalid account request receipt/);
 assert.equal(calls,2);
});
