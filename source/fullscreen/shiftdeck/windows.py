"""Package the full Windows desktop installer after checking both renderer options."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[3]
desktop = root / "source/tools/desktop-installer"
build = root / "build/shiftdeck"
exe = Path(sys.argv[1])
program = exe.read_bytes()
destination = Path(sys.argv[2])
if not program.startswith(b"MZ") or b"full-catalog" not in program:
    raise SystemExit("Expected the full iDriveDeck desktop installer.")
for folder in ["shiftdeck-custom", "ID6LibraryLab", "ID6FullShiftDeck", "ShiftDeck"]:
    for f in (desktop / "payload" / folder).iterdir():
        if f.is_file() and f.stat().st_size > 1000 and f.read_bytes() not in program:
            raise SystemExit(f"Missing {folder}/{f.name} in Windows installer")
with ZipFile(destination, "w", compression=ZIP_DEFLATED) as archive:
    archive.write(exe, "ID6AppsInstaller.exe")
    archive.writestr("SHA256SUMS.txt", sha256(program).hexdigest() + "  ID6AppsInstaller.exe\n")
    archive.write(root / "Installer.md", "Installer.md")
    archive.write(root / "source/LICENSE", "Licenses/ID6Apps.txt")
    for folder in (build / "licenses", desktop / "Licenses"):
        for f in folder.iterdir():
            if f.is_file():
                archive.write(f, "Licenses/" + f.name)
    goroot = subprocess.check_output(["go", "env", "GOROOT"], text=True).strip()
    archive.write(Path(goroot) / "LICENSE", "Licenses/Go.txt")
    for module in ["golang.org/x/crypto", "golang.org/x/sys"]:
        location = subprocess.check_output(["go", "list", "-m", "-f", "{{.Dir}}", module],
                                           text=True, cwd=desktop).strip()
        archive.write(Path(location) / "LICENSE", "Licenses/" + module.split("/")[-1] + ".txt")
    for f in sorted(build.glob("*-rpm-*.png")):
        archive.write(f, "ShiftDeck-preview/" + f.name)
print(destination, sha256(destination.read_bytes()).hexdigest())
