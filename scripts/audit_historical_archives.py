"""Scan historical archive blobs without publishing content, paths or findings."""
import base64
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile
import zipfile

IMAGE = os.environ["GITLEAKS_IMAGE"]
ARCHIVES = (".tar.gz", ".tgz", ".tar", ".zip", ".b64", ".gz", ".bz2", ".xz", ".7z", ".rar")
SENSITIVE = (".db", ".sqlite", ".sqlite3", ".sql", ".dump", ".dump.age",
             ".pem", ".key", ".p12", ".pfx", ".agekey", ".env")


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def sensitive_name(name):
    p = PurePosixPath(name.lower())
    if p.name in (".env.example", ".env.sample"):
        return False
    return (p.name.startswith(".env.") or p.name.endswith(SENSITIVE)
            or p.name in ("credentials.json", "id_rsa", "id_ed25519")
            or any(part in ("secrets", "backups", ".ssh") for part in p.parts))


def identify_archive(data, name):
    if data.startswith(b"\x1f\x8b"):
        return ".tar.gz" if name.endswith((".tar.gz", ".tgz", ".b64")) else ".gz"
    if data.startswith(b"PK\x03\x04"):
        return ".zip"
    if len(data) > 262 and data[257:262] == b"ustar":
        return ".tar"
    return next((ext for ext in ARCHIVES if name.endswith(ext) and ext != ".b64"), None)


def scan_blob(sha, name):
    data = git("cat-file", "blob", sha)
    if name.endswith(".b64"):
        data = base64.b64decode(b"".join(data.split()), validate=True)
    suffix = identify_archive(data, name)
    if suffix is None:
        raise ValueError("unsupported decoded archive")
    candidates = 0
    with tempfile.TemporaryDirectory(prefix="atlas-archive-audit-") as folder:
        path = Path(folder) / ("archive" + suffix)
        path.write_bytes(data)
        if tarfile.is_tarfile(path):
            with tarfile.open(path, "r:*") as archive:
                candidates = sum(sensitive_name(member.name) for member in archive)
        elif zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                candidates = sum(sensitive_name(name) for name in archive.namelist())
        else:
            # Other archive formats may be scanned by Gitleaks, but member
            # filename inventory has not been verified for those formats.
            raise ValueError("archive inventory unsupported")
        rc = subprocess.run(
            ["docker", "run", "--rm", "--network", "none", "-v", folder + ":/scan:ro",
             IMAGE, "dir", "--redact=100", "--exit-code=42",
             "--max-archive-depth=3", "--max-decode-depth=3", "/scan"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=240, check=False,
        ).returncode
        if rc not in (0, 42):
            raise RuntimeError("scanner incomplete")
        return rc == 42, candidates


def main():
    objects = git("rev-list", "--objects", "--all").decode("utf-8", "replace")
    archives = {}
    for line in objects.splitlines():
        sha, sep, name = line.partition(" ")
        if sep and name.lower().endswith(ARCHIVES):
            archives[sha] = name.lower()
    completed = flagged = candidates = incomplete = 0
    for sha, name in archives.items():
        try:
            found, count = scan_blob(sha, name)
            completed += 1
            flagged += found
            candidates += count
        except Exception:
            # Do not log exception contents, filenames or unredacted values.
            incomplete += 1
    print(f"Historical archive blobs: {len(archives)}; scanned: {completed}; "
          f"secret-pattern flagged: {flagged}; sensitive-name candidates: {candidates}; "
          f"incomplete: {incomplete}")
    if not archives or flagged or candidates or incomplete:
        print("Private review required; candidate names are not proof of a data leak.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
