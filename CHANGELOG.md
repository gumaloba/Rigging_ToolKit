# Release notes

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
