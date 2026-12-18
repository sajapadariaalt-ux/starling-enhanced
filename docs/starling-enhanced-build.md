# Starling Enhanced — Android builds

Starling Enhanced is an experimental fork based on the Starling 0.9.3 source tree.

## Android application identity

- Display name: `Starling Enhanced`
- Android application ID: `io.github.starlingenhanced`
- Shared-storage folder: `StarlingEnhanced`
- Java implementation namespace remains `io.github.juanluci.starling` intentionally.
  The Android application ID and Java class namespace are separate; keeping the existing
  Java namespace avoids a broad, unnecessary refactor of the original Android bridge.

## GitHub Actions

The workflow `.github/workflows/starling-enhanced-android.yml` builds two independent APKs:

- `starling-enhanced-arm32.apk` (`armeabi-v7a`)
- `starling-enhanced-arm64.apk` (`arm64-v8a`)

Each APK is uploaded as its own GitHub Actions artifact. Build and verification logs are
uploaded separately, including when a build fails.

The workflow uses the Android SDK/NDK and Rust targets on GitHub-hosted runners. No local
Android Studio or desktop build environment is required.

## Scope of this first step

This change establishes the fork's Android identity and repeatable ARM32/ARM64 APK build
jobs. It does not claim that either APK has been compiled or tested on a physical device.
Native mod SDK support for ARM32, mod distribution, and StarRec remain later stages.
