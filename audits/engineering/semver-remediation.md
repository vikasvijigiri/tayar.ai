# GHSA-rfgr-cjwv-66j6 remediation

The candidate npm audit identified semver 7.8.5. The upstream advisory identifies 7.8.6 and 6.3.2 as fixed versions in their respective major lines. The existing 6.3.2 dependencies are unchanged. The targeted lockfile update uses the matching published integrity value from independently generated lockfiles (https://github.com/oslllo/svg2/blob/master/package-lock.json and https://git.romarr.app/romarr/romarr/commit/d9d9795d80d1259e9193ef47daedca74d514bc8f). Registry integrity and installation must be confirmed by npm ci. The audit failure threshold is now moderate rather than high. No vulnerability is marked resolved until the new audit passes.

Advisory: https://github.com/advisories/GHSA-rfgr-cjwv-66j6
