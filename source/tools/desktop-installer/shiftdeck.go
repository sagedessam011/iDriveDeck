package main

import (
	"bytes"
	"errors"
	"html"
	"slices"
	"strings"
)

const (
	shiftFiles   = "payload/shiftdeck-custom/"
	rendererName = "id6-library-fullscreen-qnx"
)

func shiftPage(page []byte) []byte {
	data, _ := bundled.ReadFile(shiftFiles + "nameplate.txt")
	name := html.EscapeString(strings.TrimSpace(string(data)))
	return bytes.Replace(page, []byte("@SHIFT_NAME@"), []byte(name), 1)
}

// The shared runtime is also installed for unrelated dashboards. Only the
// full-screen ShiftDeck selection opts into the custom renderer and nameplate.
func shiftPayload(selection []plugin, input *string) (renderer, plate []byte, err error) {
	if !slices.ContainsFunc(selection, func(p plugin) bool { return p.name == "ID6FullShiftDeck" }) {
		return nil, nil, nil
	}
	var name string
	if input == nil {
		data, err := bundled.ReadFile(shiftFiles + "nameplate.txt")
		if err != nil {
			return nil, nil, err
		}
		name = strings.TrimSuffix(strings.TrimSuffix(string(data), "\n"), "\r")
	} else {
		name = *input
	}
	invalid := errors.New("ShiftDeck nameplate needs 1–24 printable ASCII characters.")
	if len(name) > 24 || strings.Trim(name, " ") == "" {
		return nil, nil, invalid
	}
	for _, ch := range name {
		if ch < 32 || ch > 126 {
			return nil, nil, invalid
		}
	}
	renderer, err = bundled.ReadFile(shiftFiles + rendererName)
	if err != nil || !bytes.Contains(renderer, []byte(root+"/Plugins/ID6LibraryLab/nameplate.txt")) {
		return nil, nil, errors.New("The custom full-screen ShiftDeck renderer is missing or incorrect. Rebuild the installer.")
	}
	return renderer, []byte(strings.Trim(name, " ") + "\n"), nil
}
