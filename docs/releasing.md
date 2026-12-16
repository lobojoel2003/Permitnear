# Releasing

1. Make sure `main` is green.
2. Bump the version everywhere and open a changelog section:

   ```bash
   python3 scripts/version.py bump 0.2.0
   ```

3. Write the changes under the new heading in `CHANGELOG.md`, commit, and
   push to `main`.
4. Tag and push the tag:

   ```bash
   git tag -a v0.2.0 -m "Permitnear 0.2.0"
   ```

   ```bash
   git push origin v0.2.0
   ```

The [release workflow](../.github/workflows/release.yml) then:

- checks the tag matches `VERSION`, the Python package, `web/package.json` and
  the changelog;
- runs the whole CI suite again on the tagged commit;
- publishes multi-architecture images (`X.Y.Z`, `X.Y`, `latest`,
  `X.Y.Z-build.N`) with SBOM and provenance attestations;
- builds the Python wheel and sdist, the website bundle and a source archive,
  with SHA-256 checksums;
- creates the GitHub Release with the changelog section as notes.

Build numbers come from the workflow run number and appear as
`X.Y.Z+build.N` in the CLI, site footer and `/api/health`.
