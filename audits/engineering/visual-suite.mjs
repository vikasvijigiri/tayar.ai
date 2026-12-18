import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { visualAcceptance } from "./visual-acceptance.mjs";
import { authenticatedScreens } from "./visual-screens.mjs";
const root=path.dirname(fileURLToPath(import.meta.url));

export function locateCandidate(dir, screen) {
  const hits=[];
  function walk(folder) {
    for(const e of fs.readdirSync(folder,{withFileTypes:true})){
      const p=path.join(folder,e.name);
      if(e.isDirectory()) walk(p);
      else if(e.isFile()&&e.name===screen+".png") hits.push(p);
    }
  }
  walk(dir);
  if(hits.length!==1) throw new Error("Expected exactly one native screenshot for "+screen);
  return hits[0];
}

/** Keep authenticated screenshots and diffs in private runner storage; publish only statuses. */
export async function visualSuite({inputDir,provenancePath,privateOutput,baselineDir=path.join(root,"baselines"),requireApproved=false}) {
  const results=[];
  for(const screen of authenticatedScreens){
    try {
      const candidatePath=locateCandidate(inputDir,screen);
      const {summary}=await visualAcceptance({screen,candidatePath,provenancePath,baselineDir,outputDir:path.join(privateOutput,screen),requireApproved});
      // Do not publish images, image hashes, identifiers, or potentially sensitive error strings.
      results.push({screen,status:summary.status,changed:summary.changed??null,pixels:summary.pixels??null,ratio:summary.ratio??null});
    } catch {
      results.push({screen,status:"failed",changed:null,pixels:null,ratio:null});
    }
  }
  const counts=Object.fromEntries(["passed","pending","failed"].map(status=>[status,results.filter(r=>r.status===status).length]));
  return {summary:{schema_version:1,scope:"authenticated_native_screens",counts,results},exitCode:counts.failed>0||(requireApproved&&counts.pending>0)?1:0};
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [inputDir,provenancePath,privateOutput,summaryPath,flag]=process.argv.slice(2);
  if(!inputDir||!provenancePath||!privateOutput||!summaryPath||(flag&&flag!=="--require-approved")) throw new Error("Usage: visual-suite.mjs INPUT PROVENANCE PRIVATE_OUTPUT SUMMARY [--require-approved]");
  const {summary,exitCode}=await visualSuite({inputDir,provenancePath,privateOutput,requireApproved:flag==="--require-approved"});
  fs.writeFileSync(summaryPath,JSON.stringify(summary,null,2)+"\n");
  process.exitCode=exitCode;
}
