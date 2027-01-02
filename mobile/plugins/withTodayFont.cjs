const fs = require("node:fs/promises");
const path = require("node:path");
const { withDangerousMod } = require("expo/config-plugins");

// Install the one licensed static typeface in RN Android's native asset-font directory.
// No network fetch, runtime font loader, JS dependency, or app-start delay.
async function installTodayFont(projectRoot, androidRoot) {
  const source = path.join(projectRoot, "assets", "fonts");
  const fonts = path.join(androidRoot, "app", "src", "main", "assets", "fonts");
  await fs.mkdir(fonts, { recursive: true });
  for (const file of ["TayarTodayBold.ttf", "Poppins-OFL.txt"]) {
    await fs.copyFile(path.join(source, file), path.join(fonts, file));
  }
}

function withTodayFont(config) {
  return withDangerousMod(config, ["android", async mod => {
    await installTodayFont(mod.modRequest.projectRoot, mod.modRequest.platformProjectRoot);
    return mod;
  }]);
}

module.exports = withTodayFont;
module.exports.installTodayFont = installTodayFont;
