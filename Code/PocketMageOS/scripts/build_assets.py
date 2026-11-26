#!/usr/bin/env python3
"""PlatformIO hook that emits assets.bin into the current build directory."""

import json
from pathlib import Path


def register(env):
    """Register the assets image target with SCons."""
    project_dir = Path(env.subst("$PROJECT_DIR"))
    manifest = project_dir / env.GetProjectOption(
        "custom_assets_manifest", "assets/manifest.json"
    )
    generator = project_dir / "scripts/gen_assets.py"
    partition_table = project_dir / "partitions.csv"
    target = env.subst("$BUILD_DIR/assets.bin")

    document = json.loads(manifest.read_text(encoding="utf-8"))
    source_paths = [generator, manifest, partition_table]
    source_paths.extend(manifest.parent / item["path"]
                        for item in document.get("entries", []))
    sources = [env.File(str(path)) for path in source_paths]

    action = (
        f'"$PYTHONEXE" "{generator}" '
        f'--manifest "{manifest}" --out "$TARGET"'
    )
    assets = env.Command(target, sources, action)
    env.Alias("assets", assets)
    env.Depends(env.Alias("buildprog"), assets)


try:
    Import("env")
except NameError:
    pass
else:
    register(env)
