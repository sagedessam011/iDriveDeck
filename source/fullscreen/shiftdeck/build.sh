#!/bin/sh
# Run after staging the upstream payload. Keep the original renderer available
# for installations that do not include full-screen ShiftDeck.
set -eu
cd "$(dirname "$0")/../../.."
src=source/fullscreen/shiftdeck
dest=source/tools/desktop-installer/payload/shiftdeck-custom
export NBT_TOOLCHAIN="${NBT_TOOLCHAIN:-$PWD/build/nbt-toolchain-1.4.0}"
grep -qx 'nbt-toolchain 1.4.0' "$NBT_TOOLCHAIN/VERSION" || exit 1
test -s source/tools/desktop-installer/payload/ID6LibraryLab/id6-library-fullscreen-qnx
make -s -f "$src/test.mk" compare
out=$(mktemp -d "$PWD/build/shiftdeck/arm.XXXXXX")
trap 'rm -rf "$out"' EXIT
make -s -f "$src/native.mk" OUT="$out"
python3 "$src/arm_smoke.py" "$out/custom-renderer" packages/nameplate.txt
mkdir -p "$dest" build/shiftdeck/licenses
cp "$out/custom-renderer" "$dest/id6-library-fullscreen-qnx"
cp packages/nameplate.txt "$dest/"
cp "$out"/*.png build/shiftdeck/
licenses="$NBT_TOOLCHAIN/share/licenses"
cp "$licenses/nbt-toolchain/LICENSE" build/shiftdeck/licenses/NBTFoundry-MPL-2.0.txt
cp "$licenses/llvm-project/compiler-rt/LICENSE.TXT" build/shiftdeck/licenses/LLVM-compiler-rt.txt
cp "$licenses/picolibc"/COPYING.* source/fullscreen/native/fonts/OFL.txt source/fullscreen/native/sdk/NBT-AAD-LICENSE.md source/third-party/*LICENSE* build/shiftdeck/licenses/
