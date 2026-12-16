# Contributing to Permitnear

Thanks for helping neighbors see air permits in time. You can help by:

- **adding a state**: see [docs/adding-a-state.md](docs/adding-a-state.md);
- **fixing a broken scraper**: look for issues labelled `scraper-broken`,
  opened automatically by the daily canary;
- **improving plain language or Spanish**: pollutant and permit texts are in
  `pipeline/src/permitnear/text/`, website text in `web/src/lib/i18n.ts`.
  Every user-facing string needs both languages; tests check that;
- **reporting bugs** with the issue templates.

## Setup

See [Development](README.md#development) in the README. In short:

```bash
cd pipeline && python -m venv .venv && .venv/bin/pip install -e ".[dev]" && .venv/bin/pytest
```

```bash
cd web && npm ci && npm test && npm run lint && npm run check
```

## Pull requests

- Keep changes focused, with tests. CI runs ruff, mypy (strict), pytest with
  PostGIS, svelte-check, ESLint, Prettier, Vitest, Playwright and a Docker
  Compose smoke test.
- Scraper changes: update fixtures from the live page and make sure
  `permitnear check <id>` passes.
- Do not commit secrets or personal data. In fixtures, replace the names and
  direct contacts of individual agency staff.
- Write plainly. Aim for short sentences and everyday words in anything a
  resident reads.

By contributing you agree that your contributions are licensed under the
license of the directory you change: Apache-2.0 for `pipeline/`, AGPL-3.0 for
everything else.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
