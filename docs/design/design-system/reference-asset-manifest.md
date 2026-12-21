# Approved design reference asset manifest

Verified 2026-12-21 against the owner's saved `Tayar.ai / Design references` folder. The ten original PNGs were opened and validated as PNGs; each is 941 × 1672 pixels. This manifest records exact source bytes, not approved device screenshot baselines.

The historical premium-learning design implementation is already incorporated into `main` through [PR #88](https://github.com/vikasvijigiri/tayar.ai/pull/88). Use [screen-fidelity.md](screen-fidelity.md) for the mapping from each design to native components, and [premium-theme.md](premium-theme.md) for implementation rules.

| Original file | Bytes | SHA-256 |
| --- | ---: | --- |
| `01-welcome.png` | 1691215 | `c2341530ebd0c72fecc47400dcdf2ab0ef11d8c352d9970dd53f952904d6444f` |
| `02-today.png` | 1825625 | `a42be476fc5ca5e570e8bf122d0e95dcb6ee01af1629a7eb792f0f9676244a84` |
| `03-learn.png` | 1763910 | `51b6d22ab8d42bbb1809f2ebd74bcde76b98a88b7ad88044b7af7ecd83a0eebd` |
| `04-course-details.png` | 1886005 | `dde02c011f5d91077618c45e003f98543884454c26aa428888302bf03b9fc5f1` |
| `05-practice.png` | 1654423 | `a72402326c87d8c7e01f498af7870974d863d1a9f9678701d5ea57f33df6e06f` |
| `06-answer-result.png` | 1763802 | `eedfe78004fdba573a7737eb951139cd521a80d11a874ef964f8be7db03532f6` |
| `07-progress.png` | 1780114 | `463c9e590dfb813fd8cb9bb899d01a740a643055af774c0decfc8d56b1d8c964` |
| `08-revision.png` | 1818927 | `c55660818beb09012be552c6cb74ecfbb7e496db5e536ae05e6fe623195ce263` |
| `09-pro-checkout.png` | 1886490 | `c96f15dfc747eea1a16e36b3413f64c8b0e4cc600a32bf4786095f5489faa38e` |
| `10-profile.png` | 1668031 | `c57f9ef6fee963f19f7c5352c4c1f08acb6489a1319a9d4a2b80d78ebefadce9` |

The earlier `tayar-approved-design-assets.zip` is retained separately in the owner's saved files (7,018,716 bytes; SHA-256 `57545a2c23848f50b8711ea51fe33d877d0e87436d359a29dd9de1d23242b886`). It contains three early screen concepts, an icon sheet, and eight cropped icons. It is **not** the later ten-screen set.

## Preservation and visual acceptance

- Keep the original PNGs immutable in the owner-controlled folder; verify checksums before use.
- Keep the current native implementation and embedded optimized artwork in version control. Do not replace UI controls with screenshots.
- Use the reference set for design intent. An actual visual comparison requires deterministic data, viewport/device/OS/font scale, and separately captured screenshots. The mockups do not approve sample prices, user names, course metrics, or real checkout.
- Never delete an old implementation branch solely because its name is stale: compare its actual changes with current main, forward-port unique valid behavior with tests, and retain recovery evidence.
