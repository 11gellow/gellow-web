"""Build a clean deployment directory without touching Vercel or local databases."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent


def build(destination, region):
    destination.mkdir(exist_ok=False)
    for folder in ("app", "../gellow-homepage/frontend"):
        source = (ROOT / folder).resolve()
        tracked = subprocess.check_output(
            ["git", "ls-files", "-z", "--", folder], cwd=ROOT
        ).decode().split("\0")
        for name in filter(None, tracked):
            path = (ROOT / name).resolve()
            relative = path.relative_to(source)
            if folder == "app" and path.suffix not in {".py", ".html"}:
                continue
            if any(part.startswith(".") for part in relative.parts):
                continue
            target = destination / source.name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    if not (destination/"app/templates/account.html").is_file():
        raise RuntimeError("Stage account sources before building")
    for name in ("pyproject.toml", "uv.lock", ".python-version"):
        shutil.copyfile(ROOT/name, destination/name)
    (destination/"index.py").write_text(
        'from pathlib import Path\nfrom app import create_app\n'
        'app = create_app({"DB_ENGINE": "turso", '
        '"FRONTEND_ROOT": str(Path(__file__).resolve().parent / "frontend")})\n',
        encoding="utf8")
    (destination/"vercel.json").write_text(json.dumps({
        "regions": [region],
        "builds": [{"src": "index.py", "use": "@vercel/python",
                    "config": {"includeFiles": "{app,frontend}/**"}}],
        "routes": [{"src": "/(.*)", "dest": "index.py"}],
    }, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--region", choices=("hnd1", "hkg1", "iad1"), default="hnd1")
    args = parser.parse_args()
    build(args.destination, args.region)
