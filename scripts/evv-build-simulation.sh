#!/bin/sh
set -eu
export GAR_SIM_ARTIFACT_ROOT=artifacts/evv/simulation
exec bash "$(dirname -- "$0")/product-sim-build.sh" "$@"
