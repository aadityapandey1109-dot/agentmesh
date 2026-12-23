# Edge case matrix

| Case | Observed behavior | Evidence | Status |
| --- | --- | --- | --- |
| Legacy v4 database | Backup retains legacy state, migration adds normal priority and schema v5 | `test_schema_v4_backed_up_and_migrated` | VERIFIED |
| Invalid priority or duplicate plan keys | Invalid JSON priority yields 422; invalid store input rolls back the plan | `test_simulated_parallel_workflow`, `test_invalid_priority_and_duplicate_keys_are_rejected_atomically` | VERIFIED |
| Eight parallel requests for one eligible worker | One assignment and one durable assignment event | `test_assignment_concurrency_ties_and_restart` | VERIFIED |
| Same priority and exactly the same timestamp | First inserted eligible task is picked first, including after reopen | `test_assignment_concurrency_ties_and_restart` | VERIFIED |
| Busy, offline or incompatible workers | No assignment or possibly a lower priority eligible pair | `test_assignment_concurrency_ties_and_restart`, `test_simulated_parallel_workflow` | VERIFIED |
| Missing or unauthorized assignment target | Missing project/task yields 404 and invalid token yields 401 | `test_simulated_parallel_workflow` | VERIFIED |
| Dependency cycle or incomplete prerequisite | Cycle rolls back and dependent task stays pending | `test_cycle_rejected_atomically`, `test_simulated_parallel_workflow` | VERIFIED |
| Plan created during execution | Existing running and cancelled tasks keep their state, and the active lease still renews | `test_new_plan_preserves_existing_task_lifecycle` | VERIFIED |
| Worker failure, retry and restart | Failure is persisted; bounded retry runs a new attempt and history survives restart | `test_simulated_parallel_workflow`, `test_interrupted_execution_requires_explicit_retry` | VERIFIED |
| Approval with no current checkpoint | Rejected, dependent task remains pending | `test_approval_requires_a_checkpoint_for_current_attempt` | VERIFIED |
| Rejected changes or dirty target | Application is refused and target edits are preserved | `test_simulated_parallel_workflow`, `test_conflict_preserves_target` | VERIFIED |
| Recover pre-application commit | Separate worktree uses original commit while current files remain | `test_simulated_parallel_workflow` | VERIFIED |
| Static preview accesses hidden path | Denied while the index and expected assets load | `test_simulated_parallel_workflow` | VERIFIED |
| External checkout edits during integration | Internal actions serialize, external edits require operator inspection | Source review | PARTIAL |
| Browser reconnect on Windows | Platform and browser prerequisites unavailable in this audit | Historical Windows report and current skip summary | BLOCKED |
