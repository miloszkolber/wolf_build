"""Resolve the application base and Heroic release before Docker assembly."""
import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from discovery import BASE_IMAGE, discover_base_digest, github_api

HEROIC_REPO = "repos/Heroic-Games-Launcher/HeroicGamesLauncher"


def heroic_asset(release, *, pin=None):
    tag = release.get("tag_name", "")
    stable = not release.get("prerelease") and re.fullmatch(r"v\d+\.\d+\.\d+", tag)
    reviewed = pin is not None and tag == pin["tag"] and release.get("prerelease") is True
    if release.get("draft") or not (reviewed if pin is not None else stable):
        raise ValueError("Heroic must be a stable release or the exact reviewed prerelease")
    name = f"Heroic-{tag[1:]}-linux-amd64.deb"
    assets = [a for a in release["assets"] if a["name"] == name]
    if len(assets) != 1:
        raise ValueError("missing unambiguous Heroic deb")
    asset = assets[0]
    url = f"https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/releases/download/{tag}/{name}"
    if asset["browser_download_url"] != url or not re.fullmatch(r"sha256:[a-f0-9]{64}", asset.get("digest", "")):
        raise ValueError("Heroic asset lacks a verified release identity")
    if reviewed and asset["digest"] != "sha256:" + pin["sha256"]:
        raise ValueError("Heroic prerelease digest differs from the reviewed asset")
    return {"version": tag[1:], "url": url, "sha256": asset["digest"][7:]}


def recipe_hash(root, app):
    digest = hashlib.sha256()
    launch = root / "docker/apps"
    # Both targets inherit only common. If the stage graph changes, hash the
    # entire Dockerfile until the new dependencies have been reviewed.
    recipe = (root / "docker/apps.Dockerfile").read_bytes()
    stages = list(re.finditer(rb"(?im)^[ \t]*FROM[ \t]+.*$", recipe))
    expected = [b"FROM ${BASE_IMAGE} AS common", b"FROM common AS steam", b"FROM common AS heroic"]
    if [stage.group() for stage in stages] == expected and b"from=" not in recipe.lower():
        steam, heroic = stages[1].start(), stages[2].start()
        recipe = recipe[:heroic] if app == "steam" else recipe[:steam] + recipe[heroic:]
    digest.update(b"docker/apps.Dockerfile\0" + recipe)
    paths = [root / ".dockerignore", root / "scripts/resolve-apps.py", root / "scripts/discovery.py",
             *(root / "scripts" / name for name in ("package-plan.sh", "resolve-packages.sh", "lock-packages.py", "install-packages.sh")),
             root / "docker/packages/common.txt", root / f"docker/packages/{app}.txt",
             *sorted(launch.glob("*.sh")), launch / "asound.conf",
             *sorted(p for p in (launch / app).rglob("*") if p.is_file())]
    for path in paths:
        digest.update(str(path.relative_to(root)).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def identity(inputs):
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def download(asset, target):
    if target.is_file() and not target.is_symlink():
        with target.open("rb") as cached:
            if hashlib.file_digest(cached, "sha256").hexdigest() == asset["sha256"]:
                return
    temporary = target.with_suffix(".partial")
    try:
        for attempt in range(3):
            try:
                with urlopen(Request(asset["url"], headers={"User-Agent": "wolf-build"}), timeout=120) as response, temporary.open("wb") as output:
                    digest = hashlib.sha256()
                    while chunk := response.read(1024 * 1024):
                        digest.update(chunk)
                        output.write(chunk)
                if digest.hexdigest() != asset["sha256"]:
                    raise ValueError("Heroic asset checksum mismatch")
                temporary.replace(target)
                return
            except (URLError, TimeoutError, ConnectionError) as error:
                if isinstance(error, HTTPError) and error.code not in {429, 500, 502, 503, 504}:
                    raise
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True, choices=("steam", "heroic"))
    parser.add_argument("--output", type=Path, default=Path(".build/context/apps"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    inputs = {
        "app": args.app,
        "base": BASE_IMAGE + "@" + discover_base_digest(),
        "recipe_sha256": recipe_hash(root, args.app),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    if args.app == "heroic":
        pin = json.loads((root / "docker/packages/heroic.json").read_text())
        inputs["heroic"] = heroic_asset(
            github_api(f"{HEROIC_REPO}/releases/tags/{pin['tag']}"), pin=pin
        )
        download(inputs["heroic"], args.output / "heroic.deb")
        (args.output / "heroic.sha256").write_text(inputs["heroic"]["sha256"] + "  heroic.deb\n")
    else:
        inputs["steam"] = "Ubuntu steam-installer; Valve client updates per-user at launch"
    # This discovery record cannot publish until lock-packages adds the closure.
    manifest = {"version": 2, "generated": datetime.now(timezone.utc).isoformat(), "inputs": inputs}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
