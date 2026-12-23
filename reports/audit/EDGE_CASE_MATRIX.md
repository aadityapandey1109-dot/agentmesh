# Edge case matrix

| Area | Case | Behavior / evidence | Status |
|---|---|---|---|
| Planning | Duplicate task keys | Rejected before insertion; regression test added | Covered |
| Planning | Unknown dependency key | Rejected by task plan validation | Existing behavior |
| Assignment | Priority ordering | critical, high, normal, low order for claims and auto assignment | Covered |
| Assignment | No compatible idle worker | Auto assignment returns no task and UI reports no match | Covered in store test |
| Assignment | Worker capability mismatch | Task remains unclaimed | Existing test |
| Leases | Expired lease | Recovery marks task failed; explicit retry required | Existing recovery tests; smoke expectation updated |
| Migration | Old schema upgrade | Upgrade creates backup, adds priority and index, reaches schema v5 | Migration tests and smoke test |
| Integration | Conflicting or rejected change | Existing integration review/apply flow retains explicit states | Existing integration tests |
| Delivery | Commit/push without confirmation flag | Delivery service refuses action | Code-reviewed; not invoked |
| Preview | Port bind blocked by sandbox | Tests need local socket permission | Verified: sandbox restriction; rerun succeeds when permitted |
| Provider | Live provider unavailable | Provider test remains opt-in | Skipped by default |
| Platform | Windows-only launcher/wrapper | Requires Windows PowerShell | Skipped on macOS |
