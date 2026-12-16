# Permitnear website

SvelteKit app for [Permitnear](https://github.com/lobojoel2003/Permitnear):
address and neighborhood sign-up, plain-language notice pages in English and
Spanish, a map of schools and residents within a mile, and a comment-letter
helper. Licensed under the GNU AGPL-3.0.

```bash
npm ci
```

```bash
DATABASE_URL=postgresql://permitnear:permitnear@localhost:5432/permitnear npm run dev
```

Scripts: `npm run build`, `npm start`, `npm test`, `npm run test:e2e`,
`npm run lint`, `npm run check`. Environment variables are declared in
`src/env.ts` and documented in the repository's `.env.example`.
