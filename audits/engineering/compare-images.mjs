import fs from "node:fs";
import { pathToFileURL } from "node:url";
import pixelmatch from "pixelmatch";
import { PNG } from "pngjs";

// The policy is fixed here rather than accepting arbitrary tolerances from CI input.
export const pixelPolicy = Object.freeze({ threshold: 0.1, includeAA: true });

export function compareImages(baseline, candidate, output) {
  const a = PNG.sync.read(fs.readFileSync(baseline));
  const b = PNG.sync.read(fs.readFileSync(candidate));
  if (a.width !== b.width || a.height !== b.height) throw new Error("Screenshot dimensions differ");
  const diff = new PNG({ width: a.width, height: a.height });
  const changed = pixelmatch(a.data, b.data, diff.data, a.width, a.height, pixelPolicy);
  fs.writeFileSync(output, PNG.sync.write(diff));
  const pixels = a.width * a.height;
  return { changed, pixels, ratio: changed / pixels };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [baseline, candidate, output] = process.argv.slice(2);
  if (!baseline || !candidate || !output) throw new Error("Usage: compare-images baseline.png candidate.png diff.png");
  const result = compareImages(baseline, candidate, output);
  console.log(JSON.stringify(result));
  if (result.changed > 0) process.exitCode = 1;
}
