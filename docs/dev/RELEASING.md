# Releasing

## Versions

[Semantic Versioning](https://semver.org). The tag is `v` and the version in `v4/__init__.py`, and only a commit on `main` can be released.
Before a release that changes how devices are lit or how settings are kept, make a pre-release `X.Y.Z-rc.1`: the same steps, with the change
log's part still headed *unreleased*. It becomes a GitHub pre-release, which is not offered as the latest version.

## Each release

1. Everything for it is in `main`, and CI passes there.
2. In `v4/__init__.py`, set `__version__`. In `v4/core/ipc.py`, raise `RELEASE` by one.
3. In `CHANGELOG.md`, move what is under *Unreleased* into `## [X.Y.Z] - YYYY-MM-DD`.
4. Commit, then tag and push: `git tag -a vX.Y.Z -m "V4 Lighting X.Y.Z"` and `git push origin main vX.Y.Z`.
5. The *Release* workflow builds, checks and installs the packages and makes a **draft** release with them, the list of what is inside the
   Windows program (CycloneDX) and `SHA256SUMS`. Its notes are the disclaimer, which file to take, the change log's part and how to check a file (`packaging/release_notes.py`).
6. Try the draft's packages on real hardware, at least:
   - Windows: install over the earlier version; the lights follow a change of color and of brightness; sign out and in; uninstall.
   - Linux: install the `.deb`; the devices are lit without a password; remove it. The `.rpm` and the package for Arch have the same files, and
     CI installs and removes all three on seven systems (`packaging/linux/try_package.sh`), but without devices.
7. Publish the draft. If something is wrong, delete the draft and the tag, fix it, and tag again.

A version that people may have downloaded is never replaced: release the next number.

## Once, when the repository becomes public

- Settings → Code security: switch on **private vulnerability reporting**, which `SECURITY.md` relies on, and secret scanning.
- Settings → Branches: protect `main` (pull request and CI required).
- Settings → General → Releases: switch on **immutable releases**.
- Read the history for anything private. Old commits of this repository contain `profiles.json`, the maintainer's own colors.
- The release workflow then also attests where each file was built. Verify one: `gh attestation verify FILE --repo Armanasq/v4-lighting`.

## Signing and other channels

The Windows files are not signed, so SmartScreen warns until a release has been downloaded often enough. Free signing for open-source
projects ([SignPath Foundation](https://signpath.org/terms)) asks for a public project that has released and is in use: apply after 1.0.
A `winget` manifest can point at the release installer at that time too. Never tell users to switch their protection off.
