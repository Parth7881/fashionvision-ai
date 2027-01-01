# 12 December 2026 · Request 084 · Repository handoff

The owner asked for all available earlier repository references to stay available to subsequent project chats, with a clear decision for each task. The private conversation stays separate.

## TUMHARA KAAM

No setup action. Continue the mobile UI. Open the same Fashion Vision project folder in a new chat so it can read [AGENTS.md](../../AGENTS.md).

## What changed

- [Repository register](../REPOSITORIES.md) covers 15 direct owner links, 16 other references from chats and notes and another 10 unique sources in older research PDFs. The [source index](../repositories.json) retains the actual GitHub links, README file identifiers, original request numbers where available and task tags. Hugging Face Hub MCP is listed separately.
- Read the GitHub READMEs through the available connector. Checked selected licence files and the Impeccable setup path. This saves decisions and source links. There are no full clones of the 41 projects, no licence clearance and no general performance or security guarantee.
- Updated the project entry points for future chats. The [offline lookup](../repo_for_task.py) checks that the register and index agree. Try `python PROJECT_MEMORY/repo_for_task.py g3`, `... ui`, `... g4` and `... scraping`. The lookup does not call the network or execute the listed repositories.

## Verification

All 41 register rows matched their GitHub README file IDs in the source index. Source counts, duplicate checks and 80 relative links across 11 project documents passed. The lookup returned the expected source or local guide for ten sample tasks, including `"gap 3"`, `"virtual try-on"`, `"data scrapping"` and `"qr code"`. Both Python helpers passed Ruff lint and format checks. The seven local parser package versions matched the dependency file. No live data was collected.

## Next development gap

G3 is still open. Use MediaPipe as a candidate for framing and Made With ML for the evaluation plan. Compare the owner’s vertical scale with independent tape measurements. Treat the A4-based sizing example as a comparison only. Keep garment fit verification separate from the G4 preview. The FASHN parser dependency needs a rights check before commercial integration.
