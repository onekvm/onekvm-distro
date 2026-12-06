# Warn about RISC-V fence.tso (0x8330000f) left in packaged code.
#
# C906 has no fence.tso. OpenSBI 1.8.1 emulates every execution with a trap
# into firmware; vendor OpenSBI 0.9 kills the process with SIGILL. The machine
# tune passes -mno-fence-tso to GCC, so what remains comes from LLVM (Rust,
# which has no option against it), prebuilt binaries or recipes that bypass
# the target compiler flags. This is a warning, not an error: Rust output
# cannot be fixed by a flag.

QAPATHTEST[fence-tso] = "package_qa_check_fence_tso"
WARN_QA:append = " fence-tso"

def onekvm_fence_tso_scan(path):
    """Return (count, origin) for executable sections of a RISC-V ELF."""
    import struct

    with open(path, "rb") as source:
        data = source.read()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[5] != 1:
        return 0, None
    if data[4] == 2:
        shdr, phdr = "<IIQQQQIIQQ", "<IIQQQQQQ"
        phoff, shoff = struct.unpack_from("<QQ", data, 32)
        phentsize, phnum, shentsize, shnum = struct.unpack_from("<HHHH", data, 54)
    elif data[4] == 1:
        shdr, phdr = "<IIIIIIIIII", "<IIIIIIII"
        phoff, shoff = struct.unpack_from("<II", data, 28)
        phentsize, phnum, shentsize, shnum = struct.unpack_from("<HHHH", data, 42)
    else:
        return 0, None
    (machine,) = struct.unpack_from("<H", data, 18)
    if machine != 243:  # EM_RISCV
        return 0, None

    def entries(table, size, number, layout):
        for index in range(number):
            offset = table + index * size
            if offset + struct.calcsize(layout) > len(data):
                break
            yield struct.unpack_from(layout, data, offset)

    # SHF_EXECINSTR sections, skipping SHT_NOBITS (stripped .debug copies).
    ranges = [(entry[4], entry[5]) for entry in entries(shoff, shentsize, shnum, shdr)
              if entry[2] & 0x4 and entry[1] != 8]
    if not shnum:
        # Section headers stripped: executable PT_LOAD segments.
        for entry in entries(phoff, phentsize, phnum, phdr):
            if data[4] == 2 and entry[0] == 1 and entry[1] & 0x1:
                ranges.append((entry[2], entry[5]))
            elif data[4] == 1 and entry[0] == 1 and entry[6] & 0x1:
                ranges.append((entry[1], entry[4]))

    pattern = struct.pack("<I", 0x8330000F)
    count = 0
    for start, size in ranges:
        code = data[start:start + size]
        hit = code.find(pattern)
        while hit != -1:
            if hit % 2 == 0:  # RVC keeps instructions 2-byte aligned
                count += 1
            hit = code.find(pattern, hit + 1)
    if not count:
        return 0, None

    # Release binaries are usually stripped of .comment; the standard
    # library's panic locations and the Go build info header survive.
    if b"/rustc/" in data or b"RUST_BACKTRACE" in data:
        return count, "rust"
    if b"\xff Go buildinf:" in data:
        return count, "go"
    return count, None

def package_qa_check_fence_tso(path, name, d, elf):
    if not elf:
        return
    count, origin = onekvm_fence_tso_scan(path)
    if not count:
        return
    if origin == "rust":
        hint = ("Rust code: LLVM emits fence.tso for acq_rel fences and has "
                "no option to disable it")
    elif origin == "go":
        hint = "Go code: the Go toolchain does not take -mno-fence-tso"
    else:
        hint = "build the C/C++ code with the target compiler flags (-mno-fence-tso)"
    oe.qa.handle_error(
        "fence-tso",
        "%s: %s contains %d fence.tso instruction(s); C906 traps on each "
        "execution (%s)" % (name, package_qa_clean_path(path, d, name), count, hint),
        d)
