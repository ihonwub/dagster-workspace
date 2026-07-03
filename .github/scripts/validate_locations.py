#!/usr/bin/env python3
"""Validate every enabled location file in locations/*.yaml.

Runs in CI (see .github/workflows/validate-locations.yaml). Enforces the two
guardrails that `helm template` alone does NOT catch:

  1. Required keys — the fan-out ApplicationSet uses goTemplateOptions
     `missingkey=error`, so a file missing `name`/`port`/`image` fails only AFTER
     merge, at Argo generation time. We catch it here, pre-merge.
  2. Immutable image tag — a mutable tag (`latest`, `stable`, `dev`, a re-pushed
     `v1`) silently breaks reproducibility. We require a positive immutable
     pattern, not just "not latest".

Files ending in `.disabled` are intentionally skipped (they are not globbed by
the chart or the ApplicationSet either).
"""
import glob
import re
import sys

import yaml

LOCATIONS_DIR = "locations"

# Immutable tag: semver (optionally v-prefixed, with pre-release/build), a
# git-/sha- prefixed commit, or a bare 40-char SHA. Mutable names like `latest`,
# `stable`, `dev`, `main` do not match and are therefore rejected.
IMMUTABLE_TAG = re.compile(
    r"^(v?\d+\.\d+\.\d+([-.+][0-9A-Za-z.-]+)?"  # 1.2.3 / v1.2.3-rc.1 / 1.2.3+build
    r"|(git|sha)-[0-9a-fA-F]{7,40}"              # git-<sha> / sha-<sha>
    r"|[0-9a-fA-F]{40})$"                         # bare 40-char commit sha
)


def validate_file(path):
    errors = []
    try:
        with open(path) as f:
            doc = yaml.safe_load(f)
    except yaml.YAMLError as e:
        return [f"{path}: not valid YAML: {e}"]
    if not isinstance(doc, dict):
        return [f"{path}: expected a mapping at the top level"]

    name = doc.get("name")
    if not isinstance(name, str) or not name:
        errors.append(f"{path}: missing/invalid `name` (string)")

    port = doc.get("port")
    if not isinstance(port, int):
        errors.append(f"{path}: missing/invalid `port` (integer)")

    image = doc.get("image")
    if not isinstance(image, dict):
        errors.append(f"{path}: missing `image` mapping (repository + tag)")
    else:
        if not isinstance(image.get("repository"), str) or not image.get("repository"):
            errors.append(f"{path}: missing/invalid `image.repository`")
        tag = image.get("tag")
        if not isinstance(tag, (str, int)) or str(tag).strip() == "":
            errors.append(f"{path}: missing `image.tag`")
        elif not IMMUTABLE_TAG.match(str(tag)):
            errors.append(
                f"{path}: image.tag '{tag}' is not immutable — use semver "
                f"(1.2.3), git-<sha>, or a 40-char sha (never latest/stable/dev)"
            )
    return errors


def main():
    files = sorted(glob.glob(f"{LOCATIONS_DIR}/*.yaml"))  # *.yaml.disabled not matched
    if not files:
        print(f"no location files found under {LOCATIONS_DIR}/ — nothing to validate")
        return 0

    all_errors = []
    for path in files:
        all_errors.extend(validate_file(path))

    if all_errors:
        print("Location validation FAILED:\n")
        for e in all_errors:
            print(f"  ::error::{e}")
        return 1

    print(f"OK — {len(files)} location file(s) valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
