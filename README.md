# Maya Pipeline QA Lab

A QA portfolio for Maya pipeline tools: read-only rig validation, version-to-version regression, and AI drafts that a person must approve.

**37 automated tests pass on Maya 2016 and 2020, with identical results on both.** They found two real bugs in this project's own code:

- [BUG-001](bugs/BUG-001.md): Maya opened a corrupt file without raising an error, so the validator accepted it.
- [BUG-003](bugs/BUG-003.md): the rigging tool moved some controls. All 14 hand-planned cases had passed; an AI-proposed edge case exposed it.

| Module | What it does |
|---|---|
| [Rig QA](rigqa) | Finds rig errors and proves the source file did not change |
| [Tool Regression](toolreg) | Runs the same cases on two versions of a [rigging tool](create_group) |
| [AI assist](ai_assist) | Drafts bug reports and edge cases for human review |

## Run it

Run these from the repository root. Nothing needs to be installed besides Maya.

```powershell
# Everything, on both Maya versions
powershell -ExecutionPolicy Bypass -File run_tests.ps1
```

```powershell
# Create three demo scenes in .tmp\demo
& "C:\Program Files\Autodesk\Maya2020\bin\mayapy.exe" -m demo.demo
```

```powershell
# Check a scene: exit code 0 = no errors, 1 = errors, 2 = could not be checked
& "C:\Program Files\Autodesk\Maya2020\bin\mayapy.exe" -m rigqa.run .tmp\demo\broken.ma --json .tmp\report.json
```

```powershell
# Compare two tool versions: exit code 0 = no regressions, 1 = regressions
& "C:\Program Files\Autodesk\Maya2020\bin\mayapy.exe" -m toolreg.run --baseline v1 --candidate v2
```

## Rig QA

Checks controls (zeroed, offset group), joints (scale, single root), names (duplicates, convention), constraints without a driver, missing references and textures, and empty, corrupt or truncated files. The source file's SHA-256 is compared before and after each check.

## Tool Regression

`create_group` puts a zeroed offset group above each control. v2 adds a `suffix` option and contains **four defects planted on purpose**. The suite finds exactly those four:

| Planted defect in v2 | Caught by |
|---|---|
| Rotation is not copied | T02: control moves in world space |
| Nodes handled by short name | T05: fails with duplicate names |
| Undo chunk removed | T08: one undo does not restore the scene |
| Validation inside the loop | T10: a rejected batch leaves the scene changed |

## AI assist

Fixed rules decide what passes or fails. AI only writes drafts.

1. Real test evidence is saved in a request file.
2. The model answers with a bug draft, or with edge cases described as data, never as code.
3. Rules refuse drafts with invented nodes or Maya versions, lowered severity, unknown fields or outdated evidence.
4. A person approves or rejects each draft. Only approved cases become tests.

The saved drafts were written by Claude Opus 5.6 in a Claude Code session, so the demo needs no API key. `ai_assist/live.py` requests new ones through the Claude API; **it has not been run yet**.

## QA documents

- [Test plan](TEST_PLAN.md) and [results](reports)
- [Release notes](CHANGELOG.md)
- Bug reports: [BUG-001](bugs/BUG-001.md) and [BUG-003](bugs/BUG-003.md) (real), [BUG-002](bugs/BUG-002.md) (planted), [AI-T02](bugs/AI-T02_rotated.md) and [AI-R07](bugs/AI-R07_orphan_constraint.md) (AI drafts, approved)

## Tested on

Windows, without the Maya UI: Maya 2016 SP6 (Python 2.7.6) and Maya 2020.4 (Python 2.7.11).

## Limits

- Python 3 (Maya 2022 and later) is **not tested**. The code avoids Python 2-only syntax, but no result is claimed.
- No Linux, macOS, Houdini or render farm coverage.
- The AI rules catch invented names and versions, not every wrong statement.
- Script nodes are disabled when a scene is opened, but Maya still parses the file. This is not a sandbox for untrusted files.
- Connections to missing nodes are not detected, because Maya does not report them.
- Naming rules follow one convention: `l_armUpper001_JNT`.

All scenes are synthetic; no production data is used. Built with Claude Code.
