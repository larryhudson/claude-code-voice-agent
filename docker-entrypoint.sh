#!/bin/bash
set -e

# Fix the .git file in the worktree to point to the mounted location
# Only runs if GIT_WORKTREE_NAME is set
if [ -n "$GIT_WORKTREE_NAME" ]; then
  echo "Fixing .git file for worktree: $GIT_WORKTREE_NAME"
  echo "gitdir: /workspace/.git-main/worktrees/$GIT_WORKTREE_NAME" > /workspace/.git
fi

# Run the original command
exec "$@"
