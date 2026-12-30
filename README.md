# Maya Pipeline QA Lab

A QA portfolio for Maya pipeline tools: rig validation, rig cleaning, pose mirroring, version-to-version regression, and AI drafts that a person must approve.

**59 automated tests pass on Maya 2016 and 2020.** This work found four real problems:

- [BUG-001](bugs/BUG-001.md): Maya opened a corrupt file without raising an error, so the validator accepted it.
- [BUG-003](bugs/BUG-003.md): the rigging tool moved some controls. All 14 hand-planned cases had passed; an AI-proposed edge case exposed it.
- [BUG-004](bugs/BUG-004.md): animated shots produced false findings. A production-like scene revealed them.
- [BUG-005](bugs/BUG-005.md): Maya 2020 opens some rigs saved in Maya 2022 with the skin disconnected and no clear warning. Rig QA now reports it.

![Rig with labels in the 3D view that point at six problems](docs/marks.png)

![Rig Lab window: a map of the rig, the list of problems and what each one causes](docs/panel.png)

| Module | What it does |
|---|---|
| [Rig QA](rigqa) | Finds rig errors and proves the source file did not change |
| [Rig Cleaner](rig_cleaner) | Removes leftovers of other projects in a copy and compares it with the original |
| [Mirror Pose](mirror_pose) | Copies a pose to the other side, swaps sides or resets the rig |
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

## Inside Maya

In the Script Editor, in a Python tab, with your own path to the repository:

```python
import sys; sys.path.insert(0, 'C:/dev/maya-pipeline-qa-lab')
from rigqa import panel; panel.show()
```

This opens **Rig Lab**, one window for the three tools. It docks like any Maya panel, and *Add to shelf* leaves a button for next time. On the left there is always a front view of the open rig.

- **Check:** press *Check scene*. Problems are grouped, errors first. Click one, in the list or on the map, to select the node and read what it causes and who fixes it. Double-click to frame it. The labels in the 3D view are never saved.
- **Clean:** press *Find leftovers*, choose what to remove, then *Save clean copy*.
- **Pose:** pose one side, then press *Left to right*. Pick controls on the map to act only on them. One undo restores the pose.

To try it on a production-like case, create the scenes with the command below, then open `hero_rig_v001.ma` from `.tmp\production`. The case includes a skinned biped with IK legs, a corrected version of the rig, and a shot with two referenced characters and a walk cycle.

```powershell
& "C:\Program Files\Autodesk\Maya2020\bin\mayapy.exe" -m demo.production
```

![Synthetic shot with two walking characters and a crate](docs/shot.png)

## Rig QA

Checks controls (zeroed, offset group), joints (scale, single root), names (duplicates, convention), constraints without a driver, missing references and textures, skins without a mesh, files saved in a newer Maya, and empty, corrupt or truncated files. The source file's SHA-256 is compared before and after each check.

Studio rules live in [profiles](rigqa/profiles): `lab` is strict, `flexible` accepts other naming styles. Choose one in the window or with `--profile flexible`.

## Rig Cleaner

![Clean tab after saving a clean copy: 97 leftovers removed and the rig works the same](docs/cleaner.png)

It finds unknown nodes, missing plug-ins, unused materials and textures, empty namespaces and embedded scripts. Scripts are only removed if you choose them, because the rig may need them.

The original is never written. The copy is reopened and compared with it at rest and with every control moved: joints, controls and every mesh point. Files saved in a newer Maya are refused.

## Mirror Pose

![Pose on the left side only, and the same pose mirrored](docs/mirror.png)

![Pose tab: the same pose on the map, with left, center and right in different colours](docs/pose.png)

Controls are paired by name (`l_` and `r_`). The tool reads the axes of each control, so it works when both sides are oriented differently. It reports controls without a partner or that cannot be moved.

If a rig has a negative scale on a control, zero is not its rest pose. The tool stops and asks you to save the rest pose first.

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
- Bug reports: [BUG-001](bugs/BUG-001.md), [BUG-003](bugs/BUG-003.md), [BUG-004](bugs/BUG-004.md) and [BUG-005](bugs/BUG-005.md) (real), [BUG-002](bugs/BUG-002.md) (planted), [AI-T02](bugs/AI-T02_rotated.md) and [AI-R07](bugs/AI-R07_orphan_constraint.md) (AI drafts, approved)

## Tested on

Windows: Maya 2016 SP6 (Python 2.7.6) and Maya 2020.4 (Python 2.7.11). The automated tests run without the Maya UI. The window was also checked in both versions by a script that presses its buttons; docking and the shelf button were checked in Maya 2020 only.

## Limits

- Python 3 (Maya 2022 and later) is **not tested**. The code avoids Python 2-only syntax, but no result is claimed.
- No Linux, macOS, Houdini or render farm coverage.
- The AI rules catch invented names and versions, not every wrong statement.
- Script nodes are disabled when a scene is opened, but Maya still parses the file. This is not a sandbox for untrusted files.
- Maya relinks a missing texture by itself when a file with the same name is next to the scene, so it is not reported.
- Connections to missing nodes are not detected, because Maya does not report them.
- Mirror Pose does not mirror left/right switches that live on one central control.
- Rig Cleaner compares positions, not rendered images.

All scenes in this repository are synthetic. The tools were also tried on copies of private rigs, which are not included.
