# Rig QA test plan

**Scope:** `rigqa` on Maya 2016 and 2022, Windows, without the UI.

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
| S01 | Scene with an embedded script | Script does not run |

**Severity:** *error* breaks the rig or loses data; *warning* breaks a convention or hinders animation; *load error* means the scene could not be checked.

**Exit criteria**

- Every case returns exactly the expected findings.
- Both Maya versions return identical findings for the R01–R11 generated scenes.
- The source file's SHA-256 is identical before and after each check.
