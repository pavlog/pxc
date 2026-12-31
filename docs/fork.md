# What this fork adds

[← Back to the README](../README.md)

These notes stand in a file of their own, so upstream can edit its guides without a merge conflict here.

## Fork updates

GitHub Actions checks upstream main daily at 11:37 UTC. You can also run **Sync upstream PxC** manually.
A clean merge must pass the fork tests before publication. Conflicts, workflow changes and failed checks leave main unchanged.
Review failed runs in Actions. Resolve conflicts on a separate branch, merge it with a merge commit (not squash or rebase) and rerun the workflow.

For a trusted fork cloned from GitHub over HTTPS, track its main branch and pin its exact URL with
`git config --local pxc.updateFork https://github.com/OWNER/pxc.git` (replace OWNER).
**Update now** then pulls the tracked branch with fast-forward only. Release notices still follow the original project.
Run `git pull --ff-only` to pick up fork changes between releases. Restart PxC after updating.

## ComfyUI started from PxC

Two switches in gear window ▸ **Other settings** ▸ **Start ComfyUI**:

- **Free VRAM after 5 minutes without a generation** unloads models once the queue has been idle for five minutes. ComfyUI stays open and reloads the models on the next run.
- **Stop ComfyUI when PhotoCraft exits** ends the server, including running and queued jobs. Closing only the PxC panel leaves it running.
- Both switches default to off and take effect when PxC next starts a local server. Use a dedicated server with a start script that stays open. PxC skips servers it cannot identify as children of the start file, including already running and remote servers. Shutdown also requires a matching PhotoCraft control session. If upgrading manually, install the updated requirements first.
