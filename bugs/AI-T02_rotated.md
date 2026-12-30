# Create Group v2 moves rotated controls in world space

> Drafted by AI (Claude Opus 5.6 in a Claude Code session, not through the API) and approved by Guzman.

| | |
|---|---|
| **Severity / priority** | High / High |
| **Found by** | `T02_rotated` |
| **Versions** | Maya 2016, Maya 2020 |

**Steps**
1. Open a new scene.
2. Create a control with translate (1, 2, 3) and rotate (30, 45, 60).
3. Note its world matrix.
4. Run create() from Create Group v2 on the control.
5. Compare the world matrix with the first one.

**Expected:** The control keeps its world matrix and its channels are zeroed, as in v1.

**Actual:** The control moves in world space. The result is the same in Maya 2016 and Maya 2020. v1 passes the same case.

**Impact:** Any control placed with a rotation loses its orientation when it is grouped. The tool reports no error, so the change can go unnoticed.

**Possible cause:** The group may not receive the rotation of the control before the control channels are zeroed. This needs to be confirmed in the code.
