# Git delivery

Open **Git Delivery** for the selected project. Review the current branch, remote, working tree, staged diff and working diff. Select individual changed files and enter a commit message. **Create Commit** requires confirmation and refuses to proceed if the index already contains staged changes.

Select **Check Remote** to fetch the current branch's remote state and compare commits. This requires the repository's existing Git authentication and network access. **Push Current Branch** asks for confirmation and uses an ordinary Git push. A remote with commits absent locally blocks the push. Review and integrate those commits with your normal Git workflow before retrying.

The AgentMesh development branch is codex/agentmesh-v2-foundation. Registered projects use their own current branch. AgentMesh never pushes automatically after a worker finishes and never force-pushes. If authentication or network access fails, inspect the reported Git error and use your existing Git credential setup.

For a manual delivery, review git status and git diff, commit the intended files, then use git push origin <branch> after checking the remote state. Avoid putting credentials in commands or repository files.
