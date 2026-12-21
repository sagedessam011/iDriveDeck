"""Run this build's ARM renderer with simulated QNX services. No device access."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                              UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR,
                              UC_ARM_REG_PC, UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC)

HERE = Path(__file__).resolve().parent
APP = b"/var/opt/hmi/data/ID5/Plugins/ID6LibraryLab/"
STACK, SERVICES, DATA = 0x800000, 0x900000, 0x910000
PIXELS = (0x1000000, 0x1800000)
REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)


def words(*values):
    return struct.pack("<" + "I"*len(values), *(v & 0xffffffff for v in values))


def save_frame(path, w, h, pixels):
    """Write the actual QNX BGRA screen buffer as a lossless RGBA PNG."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    rgba = bytearray(pixels)
    rgba[0::4], rgba[2::4] = pixels[2::4], pixels[0::4]
    rows = b"".join(b"\0" + rgba[i:i+w*4] for i in range(0, len(rgba), w*4))
    hdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", hdr) +
                     chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def run(image, host, w, h, name, rpm, target, preview=False):
    # One telemetry sample. Check that the renderer can keep flashing while RPM
    # is held and retires its window on a stale channel.
    state = bytearray(496)
    struct.pack_into("<III", state, 0, 0x49443653, 1, 216)
    struct.pack_into("<I", state, 36, target)
    for off, text in [(44, "90 km/h"), (80, f"{rpm} rpm"), (368, "Simulated telemetry")]:
        state[off:off+len(text)] = text.encode()
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.reg_write(UC_ARM_REG_C1_C0_2, 0xf00000)
    uc.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
    uc.mem_map(0x100000, 0x300000)
    uc.mem_map(STACK - 0x100000, 0x100000)
    uc.mem_map(SERVICES, 0x20000)
    size = w*h*4
    for base in PIXELS:
        uc.mem_map(base, (size+4095) & ~4095)
    for segment in image.iter_segments():
        if segment["p_type"] == "PT_LOAD":
            uc.mem_write(segment["p_vaddr"], segment.data())
    # Bind the renderer's imported OS calls to the test doubles below.
    symbols = image.get_section_by_name(".dynsym")
    calls = {}
    for section in (".rel.dyn", ".rel.plt"):
        for i, rel in enumerate(image.get_section_by_name(section).iter_relocations()):
            sym = symbols.get_symbol(rel["r_info_sym"]).name
            if section == ".rel.dyn":
                addr = {"errno": DATA, "_Stderr": DATA+256, "environ": DATA+512}[sym]
            else:
                addr = SERVICES + i*4
                calls[addr] = sym
            uc.mem_write(rel["r_offset"], words(addr))
    uc.mem_write(DATA, words(11))  # EAGAIN on the second nonblocking read.
    args = [APP+b"id6-library-fullscreen-qnx", str(w).encode(), str(h).encode()]
    pointers = []
    for i, arg in enumerate(args):
        pointers.append(DATA+1024+i*128)
        uc.mem_write(pointers[-1], arg+b"\0")
    uc.reg_write(UC_ARM_REG_SP, STACK-128)
    uc.mem_write(STACK-128, words(3, *pointers, 0, 0, 0, 0))
    now = 1000
    sent = False
    frames = []
    exited = False
    read_name = False

    def string(p):
        return bytes(uc.mem_read(p, 128)).split(b"\0")[0]

    def service(sym, a, b, c, d):
        nonlocal now, sent, exited, read_name
        if sym == "exit":
            assert a == 0
            exited = True
            uc.emu_stop()
        elif sym in {"_init_libc", "_preinit_array", "atexit", "_fini_array",
                     "_init_array", "fcntl", "signal", "fprintf", "fwrite", "dlopen",
                     "fclose", "ferror", "screen_create_window_group", "screen_create_window_buffers",
                     "screen_set_window_property_iv", "screen_set_window_property_cv",
                     "screen_destroy_context", "screen_destroy_window"}:
            return 0
        elif sym in {"open", "access"}:
            return -1  # No log file or hardware LayerManager in this test.
        elif sym in {"getpid","getppid"}:
            return 42
        elif sym == "__get_errno_ptr":
            return DATA
        elif sym in {"strncmp", "strcmp"}:
            return int(string(a)[:c] != string(b)[:c]) if sym == "strncmp" else int(string(a) != string(b))
        elif sym == "strlen":
            return len(string(a))
        elif sym == "strtol":
            num = re.match(rb"[0-9]+", string(a))
            if b:
                uc.mem_write(b, words(a+len(num[0]) if num else a))
            return int(num[0]) if num else 0
        elif sym == "snprintf":
            out = string(c) % d
            uc.mem_write(a, out[:b-1]+b"\0")
            return len(out)
        elif sym in {"__aeabi_uidiv", "__aeabi_idiv"}:
            return a//b
        elif sym == "__aeabi_uldivmod":
            q, r = divmod(a+(b<<32), c+(d<<32))
            return q, q>>32, r, r>>32
        elif sym == "memset":
            uc.mem_write(a, bytes([b & 255])*c)
            return a
        elif sym in {"memcpy", "memmove"}:
            uc.mem_write(a, bytes(uc.mem_read(b, c)))
            return a
        elif sym == "memcmp":
            return int(uc.mem_read(a,c) != uc.mem_read(b,c))
        elif sym == "fopen":
            return DATA+2048 if string(a)==APP+b"nameplate.txt" else 0
        elif sym == "fread":
            assert d==DATA+2048 and b==1 and len(name)<=c
            uc.mem_write(a, name)
            read_name = True
            return len(name)
        elif sym == "feof":
            return 1
        elif sym == "clock_gettime":
            uc.mem_write(b, words(now//1000, (now%1000)*1000000))
        elif sym == "select":
            if not sent:
                return 1
            timeout = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_ARM_REG_SP),4))[0]
            sec, usec = struct.unpack("<II", uc.mem_read(timeout,8))
            now += sec*1000 + usec//1000
        elif sym == "read":
            if sent:
                uc.mem_write(DATA, words(11))
                return -1
            assert a==0 and c>=496
            sent = True
            uc.mem_write(b, bytes(state))
            return len(state)
        elif sym in {"screen_create_context", "screen_create_window_type"}:
            uc.mem_write(a, words(1))
        elif sym == "screen_get_context_property_iv":
            uc.mem_write(c, words(0))
        elif sym == "screen_get_window_property_pv":
            assert b==37
            uc.mem_write(c, words(1,2))
        elif sym == "screen_get_buffer_property_pv":
            assert b==34
            uc.mem_write(c, words(PIXELS[a-1]))
        elif sym == "screen_post_window":
            assert b == 1+len(frames)%2
            frames.append((now-1000,bytes(uc.mem_read(PIXELS[b-1],size))))
        else:
            raise AssertionError(f"Unexpected service {sym}")
        return 0

    def dispatch(cpu, addr, length, context):
        result = service(calls[addr], *(cpu.reg_read(r) for r in REGS))
        for reg, val in zip(REGS, result if isinstance(result, tuple) else (result,)):
            cpu.reg_write(reg, val & 0xffffffff)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    uc.hook_add(UC_HOOK_CODE, dispatch, begin=SERVICES, end=SERVICES+65535)
    uc.emu_start(image.header.e_entry, 0, timeout=20_000_000)
    assert exited and read_name, (exited, read_name, hex(uc.reg_read(UC_ARM_REG_PC)))
    assert [t for t,_ in frames] == ([0,300,600,900] if rpm>=target else [0])
    for i, (timestamp, frame) in enumerate(frames):
        if i < 2:
            expected = subprocess.check_output([host, str(w), str(h), name.decode().strip(), str(i)], input=state)
            assert frame == expected, f"Frame differs from host at {timestamp} ms for {rpm} RPM"
            if preview:
                save_frame(host.parent / f"{rpm}-rpm-{i+1}.png", w, h, frame)
        else:
            assert frame == frames[i-2][1]
    print(f"ARM {w}x{h} at {rpm}/{target} RPM: {len(frames)} frame(s) matched")
    return frames[0][1]


def test(executable, plate):
    if not __debug__:
        raise RuntimeError("Enable Python assertions for renderer verification")
    host = executable.parent/"host-reference"
    subprocess.run(["make","-s","-f",HERE/"test.mk",
                    f"REF_OUT={host}", "frame-reference"], check=True, cwd=HERE.parents[2])
    with executable.open("rb") as f:
        image = ELFFile(f)
        name = plate.read_bytes()
        for rpm in (5260,5500,6100):
            run(image,host,1280,480,name,rpm,6500,preview=True)
        first = run(image,host,1280,480,name,6500,6500,preview=True)
        other = b"TEST DRIVER\n" if name.strip()!=b"TEST DRIVER" else b"SAMPLE\n"
        assert run(image,host,1280,480,other,6500,6500) != first
        run(image,host,800,480,name,7100,7100)


if __name__ == "__main__":
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
