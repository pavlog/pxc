# Update

## Fork updates

GitHub Actions checks upstream main daily at 11:37 UTC. You can also run **Sync upstream PxC** manually.
A clean merge must pass the fork tests before publication. Conflicts, workflow changes and failed checks leave main unchanged.
Review failed runs in Actions. Resolve conflicts on a separate branch and rerun the workflow.

For a trusted fork cloned from GitHub over HTTPS, track its main branch and pin its exact URL with
`git config --local pxc.updateFork https://github.com/OWNER/pxc.git` (replace OWNER).
**Update now** then pulls the tracked branch with fast-forward only. Release notices still follow the original project.
Run `git pull --ff-only` to pick up fork changes between releases. Restart PxC after updating.

## Installation methods

[← Back to the README](../README.md)

- Once a day at the start PxC asks GitHub for a newer version (GitHub sees your IP address and the PxC version, nothing else). Untick **Check for updates** in gear <img src="../readme-images/icons/gear.png" alt="gear" width="20" height="20"> ▸ **Other settings** to stop it; **Check now** asks at once.
- A newer version shows as a blue dot on the gear <img src="../readme-images/icons/gear.png" alt="gear" width="20" height="20">, with **Open release page** and **Skip this version** at the top of **Other settings**.
- To install it, by the way you installed PxC:
  - **git:** press **Update now** there, then restart PxC.
  - **ZIP:** download **Source code (zip)** on the release page and copy what is in its folder `pxc-<version>` over your PxC folder (replace the files), then restart PxC. Unpacking the ZIP into your folder only adds a new folder and keeps the old version.
  - **Portable:** download the new portable ZIP and copy what is in its folder `PxC` over your PxC folder, then restart PxC.
  - **macOS ZIP:** download the new `pxc-<version>-macos.zip` and copy what is in its folder `pxc` over your PxC folder, then restart PxC.
- Your settings in `data\` (Linux: `~/.config/pccomfy/`) stay as they are. Run the setup script again only if PxC or the release notes say so.
