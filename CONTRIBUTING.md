# Contributing

Thanks for helping improve **GREAT (Global Resources, Ecology & Anthropogenic Trends)**. The Python package and CLI stay named `popenv`; please keep commands such as `python -m popenv` working when you change the toolkit.

## Ground rules

- Keep `bots/`, `youtube/`, `config/`, and `voice/` unchanged unless a change is specifically about those growth-bot materials.
- Do not present invented numbers as UN, World Bank, Our World in Data, or other agency statistics.
- Keep illustrative sample files in `data/sample/` clearly labeled.
- Record source URLs, indicator codes, units, retrieval dates, and unit conversions next to any public extract.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Optional exploration tools:

```bash
python -m pip install -e ".[explore]"
```

## Tests and pipeline checks

```bash
python -m pytest
python -m popenv validate --data-dir data/sample
python -m popenv run --data-dir data/sample --output-dir outputs
```

Fetcher tests mock HTTP and must stay offline. Live downloads belong in local runs of `python -m popenv fetch`, not in CI.

## Pull requests

1. Create a branch from `master`.
2. Add or update tests for model, CLI, or fetcher changes.
3. Update `README.md` and `docs/methodology.md` when behavior or schemas change.
4. Confirm `python -m pytest` passes before opening the pull request.

## Public data

Use `python -m popenv fetch` for World Bank, Our World in Data, and UN World Population Prospects imports. If a download is blocked, document the command and keep any placeholder outputs labeled as illustrative.
