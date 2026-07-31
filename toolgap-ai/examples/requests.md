# Example Requests

A few requests to try with `toolgap ask "<request>"` or `POST /ask`.

## Uses an existing builtin tool (no proposal needed)

```text
Calculate 12 * (8 + 2)
Calculate (5 + 3) * (10 - 4) / 2
Calculate 2 ** 10
```

```text
{"name": "Ada", "skills": ["python", "rust"]}
```
(prefix with `format json: ` or `pretty print json: ` to route to `json_formatter`)

## Triggers a capability gap → generates `date_difference`

```text
How many days are between 2026-01-01 and 2026-01-17?
What is the date difference between 2025-12-25 and 2026-01-01?
```

## Triggers a capability gap → generates `text_stats`

```text
Count words: Hello world. ToolGap works!
Word count: The quick brown fox jumps over the lazy dog.
```

## Full lifecycle for a new capability

```bash
toolgap ask "How many days are between 2026-01-01 and 2026-01-17?"
toolgap proposals
toolgap approve <proposal-id>
toolgap retry <proposal-id>
```

Or all at once:

```bash
toolgap demo
```
