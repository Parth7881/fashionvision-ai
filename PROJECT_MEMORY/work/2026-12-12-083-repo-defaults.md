# 12 December 2026 · Request 083 · Project defaults

The owner supplied 12 unique GitHub projects. Impeccable appeared twice. Use the [Impeccable design guide](../../tools/design/IMPECCABLE.md) for each UI task and [Scrapling](../../tools/catalogue/README.md) for authorised web scraping. The remaining links are available when they fit the task.

## TUMHARA KAAM

Continue the mobile screen design. No software installation, API key or customer sample is needed for this task.

## Evidence and limits

- Checked Impeccable’s pinned design references and Windows launcher. The Skill Installer staged the upstream package under `tmp/impeccable-d5d8b752/`, outside active skill paths. The project uses an original written adaptation. The launcher may download and run an engine, so it remains inactive. See the project design guide for source lines and the review boundary.
- Installed only the Scrapling core parser and its dependencies into the project tool folder. `python tools/catalogue/check_scrapling.py` passed for two synthetic items. This does not verify live fetching, product imports or permissions for any specific site.
- No screens, production client code, backend routes or model weights changed. See the [next note](2026-12-12-084-repo-register.md) for the expanded source inventory.
