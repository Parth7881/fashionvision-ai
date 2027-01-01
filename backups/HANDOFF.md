# Session backups | Local checkout

The owner wants reviewed work preserved at every handoff. On this Windows checkout the [post-commit hook](post-commit) calls [handoff.py](handoff.py) only for a command-scoped reviewed commit. It does not stage files, run a timer, execute on normal commits or synchronize arbitrary local folders. A new clone does not install the hook.

1. Run the relevant tests. Record the result and any open dependencies in PROJECT_MEMORY. Refresh the local visible chat with `python -B PROJECT_MEMORY/save_chat.py --include-previous`. Stop on export errors. This captures the previous final answer on the following turn.
2. Check the local and remote destination and review all outgoing commits, paths and staged diffs. Never stage raw chats, keys, local data or private images. Keep unrelated edits untouched. Commit only the reviewed paths with `git -c fashionvision.reviewed=yes commit -m "Describe the verified work"`.
3. Require the explicit **Handoff verified** message. A successful Git commit alone does not prove a push or a backup. Verify the remote main SHA against HEAD. No forced updates. If the hook is missing, a retry is needed or only chat changed, run the following after reviewing the local main revision.

```powershell
python -I -B backups/handoff.py --reviewed (git rev-parse HEAD)
```

The command requires the original repository ID, private visibility, owner account, approved remote URL, a clean main checkout and linear history since the remote head. It uses the existing signed-in GitHub CLI. If the tool changes, review it and update the pinned SHA-256 in the local hook before reuse. No global Git settings are changed. To disable the trigger, omit the review flag. Keep the original workspace snapshot and recovery key intact.

## Recovery

Source lives on main. Visible project chat exports go into separate private [releases](https://github.com/Parth7881/fashionvision-ai/releases) named fv-history-YYYY-MM in UTC. Within each monthly release each new version is an independent encrypted ZIP. Unchanged files are downloaded and verified again instead of uploaded twice. The first upload in a new month establishes a fresh copy. Never overwrite an existing asset. Download the newest asset for the desired thread by creation date. Match its size and SHA-256 with the GitHub asset metadata. Use the [existing offline key and recovery procedure](../BACKUP.md) with the selected encrypted filename. Monthly history files have their own GitHub digests and are outside the original 796 manifest. The decrypted ZIP contains the chat text at its root.

The program verifies a local encryption round trip, compares uploaded ciphertext hashes and decrypts the downloaded asset in memory before comparing exact text bytes. If a remote check fails, keep local data, resolve the reported error and repeat the same command. The source may already be on main even when the chat step fails. Do not enable access to any other account. Changed ignored datasets, build outputs or models require a separately reviewed encrypted snapshot. This workflow does not deploy software or run physical trials.
