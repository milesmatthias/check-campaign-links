# Did Postiz save the batch?

This fictional five-channel schedule lost its response. Hold every retry. Run the two offline checks from this directory with Python 3.10 or later after reviewing `check_timeout.py`. No installation, connection, account or key is needed.

## Compare the original request with a full list

```sh
python3 -I -B -S check_timeout.py --attempt attempt.json --strict < list.json
```

Expect exit 1 for review. Compare the JSON with `result.json`, ignoring whitespace and key order. Q1 is queued, S2 has a published state, X3 has an error **and** a publication reference, F4 and F5 both warrant inspection. No record matches the fifth target. Y7 belongs to another profile.

## Compare the same request with an agent read

```sh
python3 -I -B -S check_timeout.py --attempt attempt.json --postiz-tool --strict < tool-list.json
```

Expect exit 1 and the JSON in `agent-result.json`. X3 still has an error. The agent list loses the release URL and subsecond precision. Inspect the original provider record. The file `agent-input.json` contains the equivalent arguments for the optional local MCP tool `scan_postiz_queue`.

## Check a real schedule

Use separate redacted files you are authorized to read. Follow [the skill](SKILL.md) for input scope and manual checks. Keep the original files local and unchanged. Exit 2 means invalid input. Neither a match nor a missing record authorizes a resend.
