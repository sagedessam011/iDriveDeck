# NBTFoundry 1.4.0, the standalone ARMv7 QNX 6.5 target.
NBT_QNX := $(NBT_TOOLCHAIN)/armv7a-nbt/qnx
include $(NBT_QNX)/target.mk

NATIVE := source/fullscreen/native
SOURCE := $(NATIVE)/src
INCLUDES := -I$(NATIVE)/sdk -I$(NATIVE)/generated -I$(NATIVE)/telemetry/ipc \
            -Isource/native/src/ipc -Isource/native/src/common
OBJECTS := $(addprefix $(OUT)/,fullscreen.o surface_draw.o layer_manager.o)
CFLAGS := $(NBT_QNX_CFLAGS) -std=c99 -O2 -Wall -Wextra -Werror -mno-unaligned-access \
          -ffunction-sections -fdata-sections $(INCLUDES)

$(OUT)/custom-renderer: $(OBJECTS)
	$(NBT_TOOLCHAIN)/bin/ld.lld $(NBT_QNX_LDFLAGS) $^ -lscreen -lsocket $(NBT_QNX_LDLIBS) -o $@

$(OUT)/%.o: $(SOURCE)/%.c
	$(NBT_TOOLCHAIN)/bin/clang $(CFLAGS) -MMD -MP -c $< -o $@

-include $(OBJECTS:.o=.d)
