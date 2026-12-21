# Run from the repository root.
DIR := source/fullscreen/shiftdeck
NATIVE := source/fullscreen/native
SRC := $(NATIVE)/src
DRAW := $(SRC)/surface_draw.c
FLAGS := -std=gnu99 -Wall -Wextra -Werror -O2 -I$(SRC) -I$(NATIVE)/sdk -I$(NATIVE)/generated \
         -I$(NATIVE)/telemetry/ipc -Isource/native/src/common -Isource/native/src/ipc
OUT := build/shiftdeck
.PHONY: compare frame-reference
compare:
	mkdir -p $(OUT)
	git show 06931b40211482b0e99132efbc12626d4975e34a:$(DRAW) > $(OUT)/reference.c
	$(CC) $(FLAGS) -Dsurface_tach=upstream_surface_tach -Dsurface_draw_themed=upstream_surface_draw_themed -Dsurface_draw=upstream_surface_draw -c $(OUT)/reference.c -o $(OUT)/reference.o
	$(CC) $(FLAGS) -DREFERENCE $(DIR)/test.c $(DRAW) $(OUT)/reference.o -lm -o $(OUT)/compare
	$(OUT)/compare
frame-reference:
	$(CC) $(FLAGS) $(DIR)/frame_reference.c $(DRAW) -lm -o "$(REF_OUT)"
