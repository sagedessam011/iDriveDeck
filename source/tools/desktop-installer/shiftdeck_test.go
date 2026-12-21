package main

import (
	"bytes"
	"debug/elf"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func TestShiftPayload(t *testing.T) {
	requested, err := choose([]string{"ShiftDeck"})
	if err != nil {
		t.Fatal(err)
	}
	full, err := fullScreenSelection(requested)
	if err != nil {
		t.Fatal(err)
	}
	renderer, plate, err := shiftPayload(full, nil)
	if err != nil {
		t.Fatal(err)
	}
	name, err := os.ReadFile("../../../packages/nameplate.txt")
	if err != nil || string(plate) != strings.TrimSpace(string(name))+"\n" {
		t.Fatal("wrong default plate", err)
	}
	if data, text, err := shiftPayload(requested, nil); err != nil || data != nil || text != nil {
		t.Fatal("standard menu changed")
	}
	for _, bad := range []string{"", "  ", "a\nb", "a\x00b", "é", strings.Repeat("A", 25)} {
		if _, _, err := shiftPayload(full, &bad); err == nil {
			t.Fatal("invalid plate accepted")
		}
	}
	image, err := elf.NewFile(bytes.NewReader(renderer))
	if err != nil {
		t.Fatal(err)
	}
	if image.Type != elf.ET_EXEC || image.Machine != elf.EM_ARM || image.Class != elf.ELFCLASS32 || image.Data != elf.ELFDATA2LSB {
		t.Fatal("expected ARM little endian")
	}
	interp := image.Section(".interp")
	if interp == nil {
		t.Fatal("missing interpreter")
	}
	path, err := interp.Data()
	if err != nil || string(path) != "/usr/lib/ldqnx.so.2\x00" {
		t.Fatal("incorrect QNX interpreter")
	}
	libs, err := image.ImportedLibraries()
	slices.Sort(libs)
	if err != nil || !slices.Equal(libs, []string{"libc.so.3", "libscreen.so.1", "libsocket.so.3"}) {
		t.Fatal(libs, err)
	}
}

func TestShiftDeckFullInstaller(t *testing.T) {
	dir := t.TempDir()
	runner := shellFixture{dir: dir}
	const shared = "ID6LibraryLab"
	name := " Driver <01> & Co "
	deploy := func(apps ...string) {
		t.Helper()
		requested, err := choose(apps)
		if err != nil {
			t.Fatal(err)
		}
		full, err := fullScreenSelection(requested)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := installConfigured(runner, "169.254.21.3", panel{1280, 480}, false, true, &name, full...); err != nil {
			t.Fatal(err)
		}
	}
	read := func(folder, file string) []byte {
		t.Helper()
		b, err := os.ReadFile(filepath.Join(dir, "Plugins", folder, file))
		if err != nil {
			t.Fatal(err)
		}
		return b
	}
	embedded := func(path string) []byte {
		t.Helper()
		b, err := bundled.ReadFile("payload/" + path)
		if err != nil {
			t.Fatal(err)
		}
		return b
	}
	stock := embedded(shared + "/" + rendererName)
	custom := embedded("shiftdeck-custom/" + rendererName)
	if bytes.Equal(stock, custom) {
		t.Fatal("stock renderer in custom build")
	}
	deploy("ShiftDeck", "BoostDeck", "WarmDeck", "ID6LibraryLab", "DeckAppearance")
	if string(read(shared, "nameplate.txt")) != "Driver <01> & Co\n" || !bytes.Equal(read(shared, rendererName), custom) {
		t.Fatal("wrong custom renderer or nameplate")
	}
	for _, app := range []string{"ID6FullShiftDeck", "ID6FullBoostDeck", "ID6FullWarmDeck", shared, "ID6FullDeckAppearance"} {
		entries, err := bundled.ReadDir("payload/" + app)
		if err != nil {
			t.Fatal(err)
		}
		for _, entry := range entries {
			if app == shared && entry.Name() == rendererName {
				continue
			}
			if !bytes.Equal(read(app, entry.Name()), embedded(app+"/"+entry.Name())) {
				t.Fatal("unexpected change", app, entry.Name())
			}
		}
	}
	deploy("ShiftDeck")
	if !bytes.Equal(read(shared, rendererName), custom) || string(read(shared, "nameplate.txt")) != "Driver <01> & Co\n" {
		t.Fatal("hidden runtime missing custom files")
	}
	deploy("BoostDeck")
	if !bytes.Equal(read(shared, rendererName), stock) {
		t.Fatal("stock renderer not restored")
	}
	if _, err := os.Stat(filepath.Join(dir, "Plugins", shared, "nameplate.txt")); !os.IsNotExist(err) {
		t.Fatal("stale nameplate")
	}
}
