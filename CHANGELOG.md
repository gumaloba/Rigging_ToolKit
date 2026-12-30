# Release notes

## Rig Lab window 2.0 (2026-12-30)

- **New:** one dockable window for Rig QA, Rig Cleaner and Mirror Pose, with a map of the rig.
- **New:** each problem explains what it causes and who fixes it. The report can be copied.
- **New:** controls can be picked on the map, and the window can be added to the shelf.
- **Changed:** built with Qt instead of Maya's basic controls. Works in Maya 2016 and 2020.

## Mirror Pose 1.0 (2026-12-30)

- Mirror, swap sides and reset, on the selected controls or the whole rig.
- **Known limit:** left/right switches on one central control are not mirrored.

## Rig Cleaner 1.0 (2026-12-30)

- Removes leftovers in a copy and compares it with the original, at rest and posed.

## Rig QA 1.2 (2026-12-30)

- **New:** labels in the 3D view, rule profiles, and a check for left/right names that almost match.
- **New:** skins without a mesh and files saved in a newer Maya are reported ([BUG-005](bugs/BUG-005.md)).
- **Changed:** the panel has one tab per tool.

## Rig QA 1.1 (2026-12-30)

- **New:** panel for the open scene (`rigqa/panel.py`).
- **Fixed:** animated controls and shots with several characters no longer produce false findings ([BUG-004](bugs/BUG-004.md)).

## Rig QA 1.0 (2026-12-30)

- Nine read-only checks for controls, joints, names, constraints and missing files.
- Corrupt, truncated and partly loaded scenes are reported as errors ([BUG-001](bugs/BUG-001.md)).
- **Known limit:** connections to missing nodes are not detected.

## Create Group

### 1.1 (2026-12-30)

- **Fixed:** controls with a moved pivot or a rotate axis no longer move ([BUG-003](bugs/BUG-003.md)).
- **Changed:** controls with a locked or connected `rotateAxis`, `rotatePivotTranslate` or `scalePivotTranslate` are now rejected.
- **Regression pass:** 14 existing cases and 6 approved AI cases, Maya 2016 SP6 and 2020.4.

### 1.0 (2026-12-30)

- First version: adds a zeroed offset group above each control.

### 2.0: do not release

- Adds a `suffix` option.
- **Blocked:** 4 of 14 regression cases fail. The defects were planted on purpose to demonstrate the suite ([BUG-002](bugs/BUG-002.md)).

## AI assist 1.0 (2026-12-30)

- Drafts for bug reports and edge cases, fixed rules, and human approval.
- **Not run yet:** live requests through the Claude API (`ai_assist/live.py`).
