# Test plan

**Scope:** `rigqa` and `create_group` on Maya 2016 and 2020, Windows, without the UI.

## Rig QA

| ID | Scene | Expected |
|---|---|---|
| R01 | Clean rig | No findings |
| R02 | Control not zeroed | Warning |
| R03 | Control without offset group | Warning |
| R04 | Joint scale negative or not 1 | Error |
| R05 | Duplicate name / name outside convention | Error / warning |
| R06 | Joint outside the main root | Error |
| R07 | Constraint without driver | Error |
| R08 | Missing texture or reference | Error, scene still checked |
| R09 | Empty / truncated / partly loaded / corrupt / nonexistent file | Warning / error / error / load error / load error |
| R10 | Namespaces; accents and spaces in the path | Same result as R01 |
| R11 | 2,000 extra joints | Finishes; time is recorded |
| R12 | Animated control; animated control with another channel left posed | No findings; warning |
| R13 | Shot with two characters; one with a stray joint | No findings; error |
| R14 | Production-like rig and shot, faulty and corrected | Exact expected findings; none when corrected |
| R15 | Another naming style with the `flexible` profile; stray joint | No findings; error |
| R16 | Left and right names that almost match | Warning |
| R17 | Skin without a mesh; file saved in a newer Maya | Error; warning |
| R18 | Labels shown, then scene saved | No label in the file, scene not marked as modified |
| C01 | Rig with 97 leftovers | All removed in a copy, original unchanged, rig works the same |
| C02 | Scripts not chosen; used materials; texture read by a deformer | Kept |
| C03 | Rig damaged so that it only shows when posed | Difference reported |
| C04 | File saved in a newer Maya; copy that already exists | Refused |
| M01 | Pose mirrored on the production-like rig | Both sides symmetric within 0.001 |
| M02 | Equal, opposite, negative-scale and unrelated axes; different rotate order | Symmetric |
| M03 | Negative scale on a control | Refused until the rest pose is saved |
| M04 | Swap twice; undo; animated, locked and unpaired controls | Same pose; restored; keyed; reported |
| S01 | Scene with an embedded script | Script does not run |

**Severity:** *error* breaks the rig or loses data; *warning* breaks a convention or hinders animation; *load error* means the scene could not be checked.

**Exit criteria**

- Every case returns exactly the expected findings.
- Both Maya versions return identical findings for the R01–R11 generated scenes.
- The source file's SHA-256 is identical before and after each check.

## Tool Regression

Every case runs on the baseline and on the candidate, each in a new scene.

| ID | Case | Expected |
|---|---|---|
| T01–T02 | Translated; rotated control | World position kept, channels zeroed |
| T03–T04 | Control with parent; with children | Hierarchy and world position kept |
| T05–T06 | Duplicate short names; namespace | Correct control; group in the same namespace |
| T07 | Parent and child in one batch | Correct order, returned paths are valid |
| T08 | One undo | Scene fully restored |
| T09–T12 | Missing node, mixed batch, locked channel, name collision | Rejected, scene unchanged |
| T13 | Run twice | Second run changes nothing |
| T14 | 500 controls | Finishes; time is recorded |

**Exit criteria**

- v1 passes every case.
- v2 fails only the four cases linked to planted defects.
- Both Maya versions return identical results.
- A control grouped by v1 has no Rig QA findings.

## AI assist

| Case | Expected |
|---|---|
| Invented node or Maya version, lowered severity, unknown field, undefined node, unknown author | Draft refused |
| Evidence changed after the draft was written | Draft refused as stale |
| Approval without a reviewer name | Rejected |
| Pending or rejected edge case | Never used as a test |
| Approved edge case | Must pass on `create_group` v1 |
