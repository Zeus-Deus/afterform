#!/usr/bin/env bash
# Offline parity and matched CPU timings; never rebuild the network or modify the checkout.
set -euo pipefail
cd "$(dirname "$0")/../.."
public=Plugins/AfterformDynamics/Source/AfterformDynamics/Public
scratch="$PWD/Saved/Shore/Neural"
mkdir -p "$scratch"
build=$(mktemp -d "$scratch/bench.XXXXXXXX")
trap 'rm -rf -- "$build"' EXIT
export TMPDIR="$build"

# Compile the original solver unchanged, sharing the current weights and vector types.
revision=27772338723a7f99503835280f44c9680da8e43b
if ! git show "$revision:$public/AfterformNeural.h" > "$build/ReferenceNeural.h"; then
    printf '%s\n' 'The neural comparison needs local Git history containing 2777233.' >&2
    exit 1
fi
"${CXX:-clang++}" -std=c++20 -O2 -Wall -Wextra -Werror -I"$public" -I"$build" \
    Tests/NeuralPerf.cpp -o "$build/NeuralPerf"
"$build/NeuralPerf" "$@"
