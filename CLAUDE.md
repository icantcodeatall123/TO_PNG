# TO PNG

Windows right-click "TO PNG" converter. `src/ToPNG.cs` is a GUI-subsystem .NET Framework 4 exe that
Explorer starts once per selected file; it runs a bundled ImageMagick 7 (`magick\magick.exe`).
`installer/ToPNG.nsi` builds the per-user NSIS setup. `build.sh` builds everything; `tests/run_tests.py`
runs the quality tests under Mono.

## Code comments (John Ousterhout, "A Philosophy of Software Design")
- Code shows what it does. Comments tell why it does it, which means intent and constraints.
- Do not write a comment when the code, names, or types already make the purpose clear.
- Use inline comments only for context that is not obvious: kernel or library bug workarounds (cite the
  issue), concurrency invariants, how a threshold or constant was derived, and alternatives that you rejected.
