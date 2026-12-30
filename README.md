# Maya Pipeline QA Lab

A small QA portfolio for Maya pipeline tools: read-only rig validation, automated tests on synthetic scenes, and cross-version regression.

| Module | Status |
|---|---|
| **Rig QA**: finds rig errors without modifying the scene | Done |
| **Tool Regression**: compares two versions of a rigging tool | Done |
| **AI assist**: drafts bug reports and edge cases for human review | Done |

## Run

```powershell
# All suites on both Maya versions, plus a parity check
powershell -ExecutionPolicy Bypass -File run_tests.ps1
```

```powershell
# One scene (run from the repository root)
& "C:\Program Files\Autodesk\Maya2016\bin\mayapy.exe" -m rigqa.run scene.ma --json report.json
```

Exit codes: `0` no errors, `1` errors found, `2` a scene could not be checked.

```powershell
# Compare two versions of the tool
& "C:\Program Files\Autodesk\Maya2020\bin\mayapy.exe" -m toolreg.run --baseline v1 --candidate v2
```

Exit codes: `0` no regressions, `1` regressions found.

## What Rig QA checks

Controls (zeroed, offset group), joints (scale, single root), names (duplicates, convention), constraints without a driver, missing references and textures, and empty, corrupt or truncated files.

## What Tool Regression shows

`create_group` puts a zeroed offset group above each control. v1 is the baseline. v2 adds a `suffix` option and contains **four defects planted on purpose**. The same 14 cases run on both:

| Planted defect in v2 | Caught by |
|---|---|
| Rotation is not copied | T02: control moves in world space |
| Nodes handled by short name | T05: fails with duplicate names |
| Undo chunk removed | T08: one undo does not restore the scene |
| Validation inside the loop | T10: a rejected batch leaves the scene changed |

The other 10 cases pass on both versions.

## AI assist

Fixed rules decide what passes or fails. AI only writes drafts, and a person approves each one.

1. `ai_assist.request` collects real test evidence into a request file.
2. The model answers with a bug draft, or with edge cases described as data.
3. `ai_assist.guard` refuses drafts with invented nodes or Maya versions, lowered severity, unknown fields or outdated evidence.
4. `ai_assist.review` records who approved or rejected each draft. Only approved cases become tests.

```powershell
& "C:\Program Files\Autodesk\Maya2020\bin\mayapy.exe" -m ai_assist.review list
```

**Result:** two of the six proposed cases failed on v1.0, which had passed all 14 existing cases. It was a real defect, not a planted one: see [BUG-003](bugs/BUG-003.md). v1.1 fixes it, and the six approved cases are now part of the test suite.

The demo needs no API key. The saved drafts were written by Claude Opus 5.6 in a Claude Code session. `ai_assist/live.py` requests new ones through the Claude API; **it has not been run yet**.

## Documents

See [TEST_PLAN.md](TEST_PLAN.md) for cases, [reports](reports) for real results, and [BUG-001](bugs/BUG-001.md) for a real bug this suite caught in its own tool. [BUG-002](bugs/BUG-002.md) documents a planted one, and [AI-T02](bugs/AI-T02_rotated.md) and [AI-R07](bugs/AI-R07_orphan_constraint.md) are approved AI drafts.

## Tested on

| Maya | Interpreter |
|---|---|
| 2016 SP6 | `mayapy`, Python 2.7.6 |
| 2020.4 | `mayapy`, Python 2.7.11 |

## Limits

- Python 3 (Maya 2022 and later) is **not tested**. The code avoids Python 2-only syntax, but no result is claimed.
- The AI rules catch invented names and versions, not every wrong statement. Human review is still required.
- Windows only. No Linux, macOS, Houdini or render farm coverage.
- Script nodes are disabled when a scene is opened, but `.ma` files are still parsed by Maya. This is not a sandbox for untrusted files.
- Maya reports nothing when a saved connection points to a missing node, so Rig QA cannot flag it.
- Naming rules follow one convention: `l_armUpper001_JNT`.
- All scenes are synthetic. No production data is used.
