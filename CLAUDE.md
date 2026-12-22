# Instructions for AI assistants

ifthendo is a local-first automation service: event -> condition -> action.
The owner uses it daily and builds it to learn architecture. Both matter.

Read before non-trivial work: [MVP_ROADMAP.md](MVP_ROADMAP.md) (current
phase), [ARCHITECTURE.md](ARCHITECTURE.md), [DATA_MODEL.md](DATA_MODEL.md)
(names and formats), [docs/adr/README.md](docs/adr/README.md).

When code and documents disagree, point it out and propose a fix. Do not
silently change either.

## Working with the owner

-   Use English for everything: conversation, code, and documents.
-   For a significant decision, show two or three options with trade-offs and
    a recommendation. **Wait for the choice**, then write the ADR and the code.
-   When a pattern is introduced, explain in simple words what it solves here,
    what it costs, and the simpler alternative. Add it to
    [LEARNING.md](LEARNING.md).
-   Do not push without approval. The owner opens and merges pull requests;
    never merge into or push to `main`.
-   Never claim that something works if you did not run it.

## Scope

-   Work on the current phase only. No packages, tables, or abstractions ahead
    of it.
-   Small, focused changes with tests in the same step.
-   Justify every new dependency in an ADR or in the step's report.

## Code rules

-   Python 3.12+, `src/` layout, full type hints, asyncio.
-   Imports follow [ARCHITECTURE.md](ARCHITECTURE.md) §2. A new package or
    dependency needs a row or entry in `RULES` in `tests/test_architecture.py`.
    Never loosen a rule only to make a test pass.
-   Pydantic only in adapters, for data from outside. The domain uses
    dataclasses.
-   A port (`Protocol`) needs a second implementation or a fake in tests. No
    abstract base classes with one implementation.
-   Datetimes always carry a time zone.
-   State what a guarantee covers and what it does not.

## Safety

-   Secrets come only from the environment or `.env`. Never log, print, store,
    or commit them, or put them into error messages. `.env.example` has names
    without values.
-   Tests never use the network and never send real messages.
-   Parse YAML with the safe loader. Never build templates with `str.format`:
    it reaches object attributes. Never execute code from data.
-   No shell-command action without its own ADR.
-   Personal data and real scenarios live in `data/` (git-ignored).

## Before a task is done

Run with the project's virtual environment (`.venv\Scripts\python` on
Windows). All four must pass:

``` bash
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m pytest
```

Then report the commands and results, changed files, known limitations, and
updated documents.

## Documents

Each fact lives in one place; link instead of repeating. The version number
is only in `src/ifthendo/__init__.py`.

| When this changes | Update |
|---|---|
| Name, format, state, table | DATA_MODEL.md |
| Package or import rule | ARCHITECTURE.md |
| Decision with alternatives | a new ADR and its index row |
| Anything delivered | CHANGELOG.md |
| Step or phase finished | MVP_ROADMAP.md; a finished phase moves to PHASE_HISTORY.md |
| Command or setup step | README.md |
