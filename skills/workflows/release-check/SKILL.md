---
name: release-check
description: >
  Audits a game project or build folder before it goes public: leaked API keys and tokens,
  files that should not ship, oversized files, assets with no recorded source, licences that
  do not allow selling, credits owed but missing, and which assets are AI-generated for the
  store's disclosure form. Use before uploading a build, publishing a repository, or when
  asked "is this safe to release" or "what do I need to credit". Not for the store upload
  itself (steam-publish, itch-publish) or finding replacement assets (asset-library-search).
---

# Release check

The things that hurt after release are dull and easy to miss: a key committed in a config
file, a non-commercial texture in a paid game, a CC-BY model with nobody credited, a store
form answered from memory. This skill checks them from the files and the asset manifest.

## Workflow

1. **Find what to check.** The folder that will be uploaded (the exported build, or the
   repository if it goes public), the asset manifest that `create-game-assets` keeps, and
   the credits file. Ask whether the game will be sold: that decides how strict the licence
   check is.
2. **Run the check,** with the absolute path of this skill's script:

   ```bash
   python scripts/release_check.py path/to/build \
       --manifest docs/asset-manifest.json --credits CREDITS.md --selling
   ```

   It only reads. Exit code 1 means something under `failures` needs attention.
3. **Work through `failures`.**
   - *Keys or tokens:* the report names the file and the kind, never the value. Remove the
     secret, and tell the owner to revoke it with the provider: deleting the line does not
     undo a leak that was already committed or uploaded.
   - *Files that should not ship:* `.env`, certificates, editor backups, the playtest
     autoload, the personal studio-resources file. Exclude them from the export.
   - *No recorded source:* find where the asset came from and fill in the manifest. If nobody
     knows, replace the asset.
   - *Licence does not allow selling:* replace the asset, or get written permission and
     record it.
   - *Credit missing:* add the author and licence to the credits file.
   - *Restricted generator:* the tool that made the asset limits commercial use or
     territory. The owner decides: regenerate with another tool, or accept and record why.
4. **Fill the AI disclosure from the report.** `manifest.ai_generated` lists each generated
   asset and the tool. Group them by kind (art, sound, text) for the store's form; do not
   answer it from memory.
5. **Run it again** until `ok` is true, then hand over to `steam-publish` or `itch-publish`.

## Verify

`ok` is true on the exact folder that will be uploaded, the notes do not say the manifest or
the credits were skipped, and a spot check of three assets finds their page, author and
licence matching the manifest.

## Gotchas

- **The secret scan found nothing, so there are none.** It matches known key formats only.
  Also search by hand for the names of the services the game uses.
- **Checking the project but uploading the export.** Export templates can pull in files the
  project ignores, and leave out ones you expect. Check the folder you upload.
- **A planned asset flagged as missing.** Entries with status `planned`, `placeholder` or
  `cut` are skipped. Set the status honestly instead of deleting the entry.
- **A licence the script does not recognise.** It is reported for review, not approved.
  Read the terms; do not rename it to something that passes.
- **No manifest.** Then licences and credits were not audited at all, and the report says
  so. Build the manifest first.
- **Engine and font licences.** The manifest covers assets. Third-party code, fonts and
  middleware have their own notices; list them in the credits too.

## Version notes

Last verified: 2026-12-20.

- `release_check.py`: Python 3.10+, standard library only. Manifest format: the
  `asset-manifest.json` of `create-game-assets` (schema version 1).
- The list of generators with restricted licences reflects their terms on this date. Check a
  model's current licence before relying on it.
