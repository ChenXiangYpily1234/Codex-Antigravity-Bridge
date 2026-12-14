"""Build a self-contained Antigravity plugin directory from the checked-in bundles."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile
import tomllib


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "packaging" / "antigravity"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=ROOT / "dist/antigravity/codex-orchestrator")
    parser.add_argument("--replace", action="store_true", help="replace an existing generated Antigravity plugin bundle")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        if not args.replace or not (output / "plugin.json").is_file():
            parser.error(f"Choose an empty output directory or pass --replace for an existing plugin bundle: {output}")
    bundles = [ROOT / "ui/dist" / name for name in ("card.html", "dashboard.html", "sidebar.html")]
    if any(not path.is_file() or not path.stat().st_size for path in bundles):
        parser.error("Build the UI first with npm run build --prefix ui.")

    replacing = output.exists() and any(output.iterdir())
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}-", dir=output.parent)) if replacing else None
    build_output = staging / output.name if staging else output
    backup = staging / "previous" if staging else None
    try:
        shutil.copytree(TEMPLATE, build_output, dirs_exist_ok=True)
        manifest = json.loads((build_output / "plugin.json").read_text(encoding="utf-8"))
        with (ROOT / "pyproject.toml").open("rb") as config:
            manifest["version"] = tomllib.load(config)["project"]["version"]
        (build_output / "plugin.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        shutil.copytree(ROOT / "codex_mcp", build_output / "codex_mcp", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for filename in ("run_server.py", "monitor_web.py", "codex_client.py", "LICENSE"):
            shutil.copy2(ROOT / filename, build_output / filename)
        (build_output / "ui/dist").mkdir(parents=True)
        for bundle in bundles:
            shutil.copy2(bundle, build_output / "ui/dist" / bundle.name)

        if replacing and staging and backup:
            output.rename(backup)
            try:
                build_output.rename(output)
            except OSError:
                backup.rename(output)
                raise
            shutil.rmtree(backup)
    finally:
        if staging:
            shutil.rmtree(staging, ignore_errors=True)
    print(output)


if __name__ == "__main__":
    main()
