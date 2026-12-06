#!/usr/bin/env python3
"""Exercise the NanoKVM fence.tso package QA scanner on synthetic ELF files."""
import pathlib
import re
import struct
import tempfile
import unittest

CLASS = pathlib.Path(__file__).resolve().parents[2] / 'meta-sipeed/meta-nanokvm/classes-global/onekvm-fence-tso-qa.bbclass'
FENCE_TSO = struct.pack('<I', 0x8330000F)
FENCE_RW = struct.pack('<I', 0x0330000F)


def load_scan():
    source = CLASS.read_text()
    body = re.search(r'^(def onekvm_fence_tso_scan\(.*?)^def ', source, re.S | re.M).group(1)
    namespace = {}
    exec(body, namespace)
    return namespace['onekvm_fence_tso_scan']


def elf64(code, *, machine=243, kind=1, flags=0x6, sections=True, extra=b''):
    """One code section after the headers; optionally no section headers."""
    header_size, phdr_size, shdr_size = 64, 56, 64
    code_offset = header_size + phdr_size
    tail = code + extra
    shoff = code_offset + len(tail)
    shnum = 2 if sections else 0
    header = b'\x7fELF' + bytes([2, 1, 1]) + bytes(9)
    header += struct.pack('<HHIQQQIHHHHHH', 3, machine, 1, 0, header_size,
                          shoff if sections else 0, 0, header_size,
                          phdr_size, 1, shdr_size, shnum, 0)
    phdr = struct.pack('<IIQQQQQQ', 1, 0x5, code_offset, 0, 0, len(code), len(code), 2)
    shdrs = bytes(shdr_size) + struct.pack('<IIQQQQIIQQ', 0, kind, flags, 0,
                                           code_offset, len(code), 0, 0, 2, 0)
    return header + phdr + tail + (shdrs if sections else b'')


class FenceTsoScan(unittest.TestCase):
    def setUp(self):
        self.scan = load_scan()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_scan(self, data):
        path = pathlib.Path(self.tmp.name) / 'elf'
        path.write_bytes(data)
        return self.scan(str(path))

    def test_counts_aligned_instructions(self):
        code = FENCE_TSO + b'\x01\x00' + FENCE_TSO + FENCE_RW
        self.assertEqual(self.run_scan(elf64(code)), (2, None))

    def test_ignores_odd_offsets_and_clean_code(self):
        self.assertEqual(self.run_scan(elf64(b'\x00' + FENCE_TSO + b'\x00')), (0, None))
        self.assertEqual(self.run_scan(elf64(FENCE_RW * 4)), (0, None))

    def test_ignores_data_and_nobits_sections(self):
        self.assertEqual(self.run_scan(elf64(FENCE_TSO, flags=0x2)), (0, None))
        self.assertEqual(self.run_scan(elf64(FENCE_TSO, kind=8)), (0, None))

    def test_ignores_other_machines(self):
        self.assertEqual(self.run_scan(elf64(FENCE_TSO, machine=183)), (0, None))
        self.assertEqual(self.run_scan(b'#!/bin/sh\n' + FENCE_TSO * 20), (0, None))

    def test_falls_back_to_executable_segments(self):
        self.assertEqual(self.run_scan(elf64(FENCE_TSO * 3, sections=False)), (3, None))

    def test_names_rust_and_go_origins(self):
        rust = elf64(FENCE_TSO, extra=b'/rustc/0123456789abcdef/library/core/src/panicking.rs')
        self.assertEqual(self.run_scan(rust), (1, 'rust'))
        go = elf64(FENCE_TSO, extra=b'\xff Go buildinf:\x08\x02')
        self.assertEqual(self.run_scan(go), (1, 'go'))


if __name__ == '__main__':
    unittest.main()
