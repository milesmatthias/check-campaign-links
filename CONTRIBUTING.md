# Contributing

A useful report shows a publishing decision that would have gone wrong. Start with the smallest invented example that reproduces it. Replace accounts and IDs consistently, and use example.org for destinations. Include the expected outcome, actual outcome, command and Python version. For a provider-specific change, link to a public source or tagged release.

Never submit real campaign exports, customer text, private account identifiers, credentials, signed URLs, screenshots with private details or unredacted logs. You can keep inputs in the ignored `local/` directory. Review your diff before sharing any file.

## Run the checks

From a checkout with Python 3.10 or newer, run the following commands. They use the standard library and synthetic data.

```sh
python3 -B -m unittest discover -s tests
python3 campaign.py demo
python3 -B tools/package.py
python3 dist/check-campaign-links.pyz demo
```

The package builder writes the command, two standalone skills, the portable plugin, MCP bundle, registry metadata and checksums under `dist/`. After changing bundled code, rebuild, review the generated `dist/server.json` and copy it to `server.json` to update the bundle digest. Run tests again before releasing. It includes only named source files, guidance, fixtures and the license. The distributed Python command is a readable ZIP archive.

The [calendar skill](skills/audit-postiz-queue/SKILL.md) is built from the shared queue checks, the adapter in `examples/audit_calendar.py` and its synthetic inputs. If one changes, run `python3 -B tools/build_calendar_skill.py` and review the generated Python file and license. The tests check that the standalone file agrees with the repository command in a clean directory. Avoid editing generated code directly.

Edit [the standalone thread checker](skills/verify-bluesky-thread/verify_thread.py) first, then keep [the packaged script](skills/check-campaign-links/scripts/verify_thread.py) byte-for-byte identical. The builder checks them before creating the plugin. Exercise both entry points with the same approved order and receipt log.

Keep the approval independent from the result. Add a failing example and a clean control for each change. Treat missing or ambiguous records as unresolved. A check must never access accounts, follow input links, modify a queue or authorize a retry.
