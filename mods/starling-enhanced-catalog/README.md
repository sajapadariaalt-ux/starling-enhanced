# Starling Enhanced ARM32 Mod Catalog

This is the source-of-truth format for a future ARM32 catalog tab. It intentionally starts empty:
no mod is listed until the maintainers publish and validate it.

- `official`: only mods explicitly published by Starling Enhanced maintainers.
- `community`: disabled until submissions can be reviewed, signed/hashed, and tested.
- Every entry must declare `armeabi-v7a`, an exact game build, a package SHA-256 and a device-test record.

The launcher UI integration and submission workflow are follow-up work after the compiler/loader contract
is stable. This file does not claim the catalog is already visible in the app.
