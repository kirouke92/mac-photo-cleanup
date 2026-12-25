"""Verify one completed, locally exported batch before offering macOS Trash."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_fields(items):
    record = dict(items)
    require(len(items) == len(record), "Duplicate JSON key")
    return record


def inspect_batch(root, manifest):
    """Return the validated path and a snapshot for a final stability check."""
    root, manifest = (Path(os.path.abspath(p)) for p in (root, manifest))
    snapshot = {}

    def observe(path, directory=False):
        info = path.lstat()
        require(path.resolve(strict=True) == path and info.st_uid == os.getuid(),
                "Link or unexpected owner")
        if directory:
            require(stat.S_ISDIR(info.st_mode), "Expected a directory")
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                    "Expected a single regular file")
        snapshot[path] = (info.st_dev, info.st_ino, info.st_size,
                          info.st_mtime_ns, info.st_ctime_ns)
        return info.st_size

    require(observe(manifest) <= 1024 * 1024, "Manifest too large")
    job = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    require(isinstance(job, dict) and job.get("state") == "ready"
            and isinstance(job.get("id"), str) and job["id"].strip(), "Incomplete job")
    files = job.get("files")
    require(isinstance(files, list) and 1 <= len(files) <= 500
            and type(job.get("done")) is int and job["done"] == len(files),
            "Upload count mismatch")
    require(isinstance(job.get("folder"), str), "Missing folder")
    batch = Path(job["folder"]).name
    require(re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{8}", batch), "Bad batch ID")
    folder = root / batch[:8] / batch
    require(str(folder) == job["folder"] and folder not in manifest.parents,
            "Unexpected folder or manifest location")
    for directory in (root, folder.parent, folder):
        observe(directory, True)
    names = set(os.listdir(folder))
    if ".DS_Store" in names:
        observe(folder / ".DS_Store")
        names.remove(".DS_Store")
    require(len(names) == len(files), "Unexpected file count")
    for item in files:
        require(isinstance(item, dict), "Invalid file record")
        name = item.get("name")
        require(isinstance(name, str) and name in names and not name.startswith(".")
                and re.fullmatch(r"[^/\\\x00-\x1f:]+\.(?:jpe?g|png|heic|heif|webp)", name, re.I),
                "Unknown, unsafe or repeated name")
        names.remove(name)
        path = folder / name
        require(type(item.get("size")) is int and 0 < item["size"] == observe(path),
                "Size changed")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        require(digest.hexdigest() == item.get("sha"), "Hash mismatch")
    for path, before in list(snapshot.items()):
        observe(path, path in (root, folder.parent, folder))
        require(snapshot[path] == before, "Batch changed during verification")
    return folder, snapshot


def run(root, manifest, trash=False):
    folder, snapshot = inspect_batch(root, manifest)
    if not trash:
        return f"Verified · dry run · {folder}"
    require(sys.platform == "darwin" and Path("/usr/bin/trash").is_file(),
            "Requires macOS with /usr/bin/trash")
    require(inspect_batch(root, manifest) == (folder, snapshot), "Batch changed")
    subprocess.run(["/usr/bin/trash", str(folder)], check=True, timeout=30)
    require(not os.path.lexists(folder), "Could not confirm move")
    return f"Moved to Trash · {folder}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--trash", action="store_true", help="Move the verified batch to Trash")
    args = parser.parse_args()
    try:
        print(run(**vars(args)))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Stopped · {error}\n")
