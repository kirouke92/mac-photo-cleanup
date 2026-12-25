# Mac Photo Cleanup

Verify a single export against a trusted upload receipt before moving the entire batch to macOS Trash. Designed for a workstation where an uploader writes a local completion manifest outside the export folder.

## Try a dry run

Use Python 3.9+ on macOS. Download the source, open its directory in Terminal and run these commands. Only the standard library is required.

```sh
python3 -m unittest -v
python3 -c 'from pathlib import Path; from test_cleanup import sample; sample(Path("private").resolve())'
cat private/job.json
python3 cleanup.py private/exports private/job.json
```

The fixture uses four synthetic bytes. The expected output starts with **Verified · dry run**. The fixture command creates a new folder and refuses to overwrite an existing batch.

## Connect an uploader

Pass an export root and a separate JSON file as positional arguments. The uploader should write the receipt only after confirming the remote copy. Use an absolute, canonical folder path under `ROOT/YYYYMMDD/YYYYMMDD-HHMMSS-xxxxxxxx`, where the suffix is eight lowercase hex digits. The JSON fields are:

| Field | Meaning |
|---|---|
| id, state | Nonempty job identifier and the string `ready` |
| folder, done | Absolute batch path and integer count of completed uploads |
| files | Array of 1–500 objects with name, byte size (`size`) and lowercase SHA-256 (`sha`) |

One extra regular .DS_Store is allowed. JPEG, PNG, HEIC, HEIF and WebP names are accepted. Unknown items, links, changed contents and count mismatches stop the operation.

After checking the dry run and verifying an independent backup, append `--trash` to request a second verification and a move through /usr/bin/trash. The tool never empties Trash. The tests mock this command.

**Trust boundary.** Use an idle, private local folder on a volume with Trash support. The manifest is a local assertion, not a remote backup check. Never accept someone else's manifest. Do not run during sync or in directories writable by untrusted processes. A final path substitution between validation and the OS move cannot be ruled out. After a timeout check Finder before retrying.

## Contributing

Run the tests before submitting changes. Use synthetic manifests only. MIT licensed.
