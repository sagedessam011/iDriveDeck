# Build the ID6Apps desktop installer

For this branch, use a full Git checkout on Linux x86-64 or Apple silicon macOS, Go 1.27.3 or later, Make, a C compiler, Python 3.12, the authenticated GitHub CLI and unzip. The two installer workflows include the matching v0.8.1 payloads and the ARM renderer from this repository. The Linux workflow produces Windows and Mac binaries. The macOS workflow also uses the macOS command-line tools for release packaging.

Run from the repository root in a fresh checkout. The original windowed artwork is generated from packages/nameplate.txt. The same file supplies the full-screen installer's editable default.

~~~sh
python3 -m pip install pillow -r source/fullscreen/shiftdeck/requirements.txt
sh source/fullscreen/shiftdeck/get-toolchain.sh
archive="$PWD/build/iDriveDeck-v0.8.1-payloads.zip"
gh release download installer-v0.8.1 --repo inotbarnacle/iDriveDeck --pattern iDriveDeck-v0.8.1-payloads.zip --dir build
echo "e5dedae01c8ca6d29bfc7297f8cd3b91979ea51b8d130c306a4202c29dd02445  $archive" | shasum -a 256 -c -
unzip -qo "$archive" payload/tools/gaugedeck-fileops -d build
python3 source/tools/set_nameplate.py --repo .
cd source/tools/desktop-installer
python3 stage-payload.py ../../.. ../../../build/payload/tools/gaugedeck-fileops
unzip -qn "$archive" 'payload/ID6*' 'payload/entrynav/*' 'payload/layouts/*/ID6*'
sh ../../fullscreen/shiftdeck/build.sh
go test -count=1 ./...
CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -trimpath -o ../../../build/ID6AppsInstaller.exe .
python3 ../../fullscreen/shiftdeck/windows.py ../../../build/ID6AppsInstaller.exe ../../../build/iDriveDeck-Windows-x64.zip
# For macOS release packaging on a Mac
# sh build-release.sh template /absolute/path/to/output
~~~

The native build uses NBTFoundry 1.4.0 and compares every other dashboard with iDriveDeck v0.8.1 across the five panel sizes and four themes. The ARM smoke test uses simulated QNX services. A real head unit is still needed to verify display handoff, loading and diagnostics. Keep the original renderer in payload/ID6LibraryLab. A separate payload/shiftdeck-custom supplies the tested renderer only when the full-screen ShiftDeck menu is selected.

The release script runs the Go tests, makes an ad-hoc signed universal macOS
application and builds the two Windows executables. CarPlay Advanced is fetched
from st1ng's pinned GitHub release on request.
