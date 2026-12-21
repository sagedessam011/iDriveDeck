#!/bin/sh
# Install the standalone QNX target locally. No host-wide installation.
set -eu
version=1.4.0
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) host=linux-x86_64; sha=78231ca52b03330f2e3a0ce25c07340ad403ce8164e7eb474b40be015b7cb775 ;;
    Darwin-arm64) host=macos-arm64; sha=ed49b6390452fc438b1de5139f0a0ad0658f72faeb4147c87baef863e96ab299 ;;
    *) echo 'Use Linux x86-64 or Apple silicon macOS for the native build.' >&2; exit 1 ;;
esac
archive=nbt-toolchain-$version-$host.tar.xz
out="$PWD/build"
mkdir -p "$out"
temp=$(mktemp -d "$out/toolchain.XXXXXX")
trap 'rm -rf "$temp"' EXIT
test ! -e "$out/nbt-toolchain-$version" || { echo 'Toolchain directory already exists.' >&2; exit 1; }
gh release download "v$version" --repo NBTFoundry/toolchains --pattern "$archive" --dir "$temp"
echo "$sha  $temp/$archive" | shasum -a 256 -c -
tar -xf "$temp/$archive" -C "$temp"
mv "$temp/nbt-toolchain-$version" "$out/"
