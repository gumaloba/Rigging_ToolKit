# Maya Pipeline QA Lab

A small QA portfolio for Maya pipeline tools: read-only rig validation, automated tests on synthetic scenes, and cross-version regression.

| Module | Status |
|---|---|
| **Rig QA**: finds rig errors without modifying the scene | Done |
| **Tool Regression**: compares two versions of a rigging tool | Planned |
| **AI assist**: drafts bug reports and edge cases for human review | Planned |

## Run

```powershell
# Full suite on both Maya versions, plus a parity check
powershell -ExecutionPolicy Bypass -File run_tests.ps1
```

```powershell
# One scene (run from the repository root)
& "C:\Program Files\Autodesk\Maya2016\bin\mayapy.exe" -m rigqa.run scene.ma --json report.json
```

Exit codes: `0` no errors, `1` errors found, `2` a scene could not be checked.

## What it checks

Controls (zeroed, offset group), joints (scale, single root), names (duplicates, convention), constraints without a driver, missing references and textures, and empty, corrupt or truncated files.

See [TEST_PLAN.md](TEST_PLAN.md) for cases, [reports](reports) for real results, and [BUG-001](bugs/BUG-001.md) for a bug this suite caught in its own tool.

## Tested on

| Maya | Interpreter |
|---|---|
| 2016 SP6 | `mayapy`, Python 2.7.6 |
| 2022.3 | `mayapy2`, Python 2.7.11 |

## Limits

- Python 3 inside Maya is **not tested yet**: on the test machine, Maya 2022 standalone fails to initialise in Python 3 mode.
- Windows only. No Linux, macOS, Houdini or render farm coverage.
- Script nodes are disabled when a scene is opened, but `.ma` files are still parsed by Maya. This is not a sandbox for untrusted files.
- Maya reports nothing when a saved connection points to a missing node, so Rig QA cannot flag it.
- Naming rules follow one convention: `l_armUpper001_JNT`.
- All scenes are synthetic. No production data is used.
