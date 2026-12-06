#!/bin/sh
set -eu
export GAR_TARGET_ARTIFACT_ROOT=artifacts/evv/target
exec bash "$(dirname -- "$0")/product-target-build.sh" "$@"
