# TO PNG

Windows right-click "TO PNG" converter. `src/ToPNG.cs` is a GUI-subsystem .NET Framework 4 exe that
Explorer starts once per selected file; it runs a bundled ImageMagick 7 (`magick\magick.exe`).
`installer/ToPNG.nsi` builds the per-user NSIS setup. `build.sh` builds everything; `tests/run_tests.py`
runs the quality tests under Mono.

## Build constraint
- Compile ToPNG.cs only with `mcs -sdk:4.8` (see build.sh). Tests run under Mono, which has APIs that
  .NET Framework 4.8 lacks, so a default mcs build can pass every test and still crash on Windows.

## Versions and releases
- The version lives in three places that must match: the top `## X.Y.Z` heading of CHANGELOG.md,
  `!define VERSION "X.Y.Z"` in installer/ToPNG.nsi, and the Assembly(File)Version "X.Y.Z.0" in src/ToPNG.cs.
- A version release, its commit, and its push are one action, done only when the owner asks.
- Pushing to main a CHANGELOG.md whose top version has no release yet makes
  .github/workflows/release.yml build ToPNG-Setup.exe and publish release vX.Y.Z with it.

## Code comments (John Ousterhout, "A Philosophy of Software Design")
- Code shows what it does. Comments tell why it does it, which means intent and constraints.
- Do not write a comment when the code, names, or types already make the purpose clear.
- Use inline comments only for context that is not obvious: kernel or library bug workarounds (cite the
  issue), concurrency invariants, how a threshold or constant was derived, and alternatives that you rejected.

## Two-computer rules
- Run `git pull` before you start work.
- Work on a branch, not on `main`.
- Commit and push the branch at the end of each session. Do not change the version number.
- Merge to `main` and change the version number only when I ask for a release.
