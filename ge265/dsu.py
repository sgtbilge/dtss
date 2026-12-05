"""Shared Dual-Access GE DSU-204 Disk Storage Unit Emulator.

Both the 18-bit Datanet-30 Executive (via SEL / CSR 0) and the 20-bit GE-235
Executive / Compilers share this single DSU-204 disk controller.

Hardware geometry & 1965 DTSS disk conventions (verified against D30Exec.txt):
- Sector size: 64 words (18/20-bit words stored intact).
- Disk addresses increment by 2 per 64-word sector (bit 0 = RNS next-sector bit).
- Sector 0o400: System block loaded by D30Exec LOAD into DLONG..DADD:
    +0: DLONG (free disk pool pointer)
    +2: DATE (coded date)
    +3..+7: IMAGE (5 words = 15 chars date string for headers)
    +10..+44: NOTICE (welcome message ending with 'USER NUMBER--' + EOM)
    +45..+50: DADD[0..5] (free-block pointers for 1, 2, 4, 8, 16, 32 records)
- Library Catalog: KLIBA = 0o760640 (16 records = 1024 words = 8-word entries,
  terminated by KEOF = 0o555555).
- User Catalogs: 100 tables listed in D30Exec LPCW3[0..99], plus KTEAA = 0o760600.
  Any untouched catalog initializes its first word to KEOF = 0o555555.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

from .bcd import (
    ASCII_TO_BCD,
    BCD_CR,
    BCD_EOM,
    BCD_FILL,
    BCD_LF,
    BCD_SPACE,
    encode_alf_word,
    pack_source_sectors,
)

SECTOR_WORDS = 64
KLIBA_ADDR = 0o760640
KTEAA_ADDR = 0o760600
KEOF = 0o555555

DEFAULT_NOTICE = "\rDARTMOUTH TIME-SHARING SYSTEM (GE-265, 1965)\rUSER NUMBER--"


def _pack_notice(message: str) -> List[int]:
    chars: List[int] = []
    for ch in message:
        if ch == "\r":
            chars.append(BCD_CR)
        elif ch == "\n":
            chars.append(BCD_LF)
        else:
            chars.append(ASCII_TO_BCD.get(ch.upper(), BCD_SPACE))
    chars.append(BCD_EOM)
    while len(chars) % 3 != 0:
        chars.append(BCD_FILL)
    words: List[int] = []
    for i in range(0, len(chars), 3):
        words.append((chars[i] << 12) | (chars[i + 1] << 6) | chars[i + 2])
    return words


def _length_class(n_sectors: int) -> int:
    """Compute D30Exec KLNGF size class (0..5 -> 1, 2, 4, 8, 16, 32 records)."""
    caps = (1, 2, 4, 8, 16, 32)
    for idx, cap in enumerate(caps):
        if n_sectors <= cap:
            return idx
    return 5


class DSU204:
    """Shared Dual-Access DSU-204 disk storage unit for Datanet-30 and GE-235."""

    def __init__(self, persist_path: Optional[str] = None) -> None:
        self.sectors: Dict[int, List[int]] = {}
        self.catalog_bases: Set[int] = {KLIBA_ADDR, KTEAA_ADDR}
        self.d30_seek_addr: int = 0
        self.persist_path: Optional[str] = persist_path
        self.dirty: bool = False

    # ------------------------------------------------------------------
    # Sector-level read / write (addresses step by +2 per 64-word record)
    # ------------------------------------------------------------------

    def read_sector(self, daddr: int) -> List[int]:
        key = daddr & ~1
        sec = self.sectors.get(key)
        if sec is not None:
            return list(sec)
        # Untouched catalog page automatically has KEOF (0o555555) in LIST2 (word 1)!
        if key in self.catalog_bases:
            out = [0] * SECTOR_WORDS
            out[1] = KEOF
            return out
        return [0] * SECTOR_WORDS

    def write_sector(self, daddr: int, words: List[int]) -> None:
        key = daddr & ~1
        buf = [w & 0o3777777 for w in words[:SECTOR_WORDS]]
        if len(buf) < SECTOR_WORDS:
            buf.extend([0] * (SECTOR_WORDS - len(buf)))
        self.sectors[key] = buf
        self.dirty = True

    def read_records(self, start_daddr: int, count: int) -> List[int]:
        out: List[int] = []
        daddr = start_daddr & ~1
        for _ in range(count):
            out.extend(self.read_sector(daddr))
            daddr = (daddr + 2) & 0o777776
        return out

    def write_records(self, start_daddr: int, words: List[int]) -> int:
        """Write words packed into 64-word sectors; returns number of sectors written."""
        n_sec = max(1, (len(words) + SECTOR_WORDS - 1) // SECTOR_WORDS)
        daddr = start_daddr & ~1
        for i in range(n_sec):
            chunk = words[i * SECTOR_WORDS : (i + 1) * SECTOR_WORDS]
            if len(chunk) < SECTOR_WORDS:
                chunk = list(chunk) + [0o777777] * (SECTOR_WORDS - len(chunk))
            self.write_sector(daddr, chunk)
            daddr = (daddr + 2) & 0o777776
        return n_sec

    # ------------------------------------------------------------------
    # Datanet-30 CSU / DSU-204 Hardware Interface (SEL & CSR 0)
    # ------------------------------------------------------------------

    def on_d30_csr(self, unit: int) -> int:
        # Bit 0 (1) = Controller Ready, bit 11 (0o4000) = 0 (no error)
        return 1

    def on_d30_sel(self, cpu) -> None:
        w3 = cpu.mem[3]
        w4 = cpu.mem[4]
        w5 = cpu.mem[5]

        # Seek command (mem[3] == 0o200, PRF = 0o510100)
        if w3 == 0o200:
            self.d30_seek_addr = w5 & 0o777776
            return

        # Read command (mem[3] == 0o100)
        if w3 == 0o100:
            # RAW relinquish dummy op (CRAW1 = 0o212040 -> low 6 bits = 0o40, bit 10 = 1)
            if (w4 & 0o002000) != 0:
                return
            nrec = max(1, w4 & 0o77)
            mem_addr = w5 & 0o37777
            words = self.read_records(self.d30_seek_addr, nrec)
            for i, w in enumerate(words):
                cpu.mem[(mem_addr + i) & 0o37777] = w & 0o777777
            return

        # Write command (mem[3] == 0o300)
        if w3 == 0o300:
            nrec = max(1, w4 & 0o77)
            mem_addr = w5 & 0o37777
            words = [cpu.mem[(mem_addr + i) & 0o37777] & 0o777777 for i in range(nrec * SECTOR_WORDS)]
            self.write_records(self.d30_seek_addr, words)
            return

    # ------------------------------------------------------------------
    # 1965 System Disk Formatter & Classic Library Installer
    # ------------------------------------------------------------------

    def register_catalog_bases(self, bases: Iterable[int]) -> None:
        for b in bases:
            if b:
                self.catalog_bases.add(b & ~1)

    def format_system_disk(
        self,
        *,
        date_str: str = "10/15/65",
        notice: str = DEFAULT_NOTICE,
        lib_dir: Optional[str] = None,
    ) -> None:
        """Initialize sector 0o400 (DLONG/DATE/IMAGE/NOTICE/DADD) and KLIBA library."""
        sec400 = [0] * SECTOR_WORDS
        # Free disk storage pool well clear of TTY areas (057000..261000) & catalogs
        sec400[0] = 0o410000  # DLONG (2K-aligned free storage pointer)
        sec400[2] = 0o000001  # DATE (coded date)

        # IMAGE (5 words = 15 chars, e.g. " 10/15/65      ")
        img_text = f" {date_str:<14}"[:15]
        for i in range(5):
            sec400[3 + i] = encode_alf_word(img_text[i * 3 : i * 3 + 3])

        # NOTICE (words 10..44 = up to 35 words)
        n_words = _pack_notice(notice)[:35]
        for i, w in enumerate(n_words):
            sec400[10 + i] = w

        # DADD[0..5] (words 45..50): free block pointers for sizes 1,2,4,8,16,32 records
        dadd_bases = (0o400000, 0o401000, 0o402000, 0o404000, 0o405000, 0o406000)
        for i, base in enumerate(dadd_bases):
            sec400[45 + i] = base

        self.write_sector(0o400, sec400)

        # Populate Library Catalog at KLIBA (0o760640)
        if lib_dir and os.path.isdir(lib_dir):
            self.install_library_programs(lib_dir)
        else:
            cat = [0] * (16 * SECTOR_WORDS)
            cat[1] = KEOF
            self.write_records(KLIBA_ADDR, cat)

    def install_library_programs(self, lib_dir: str) -> List[str]:
        """Install 1965 library source programs from lib_dir into KLIBA (0o760640)."""
        cat = [0] * (16 * SECTOR_WORDS)
        entry_idx = 0
        next_disk = 0o300000  # Library program storage area (0o300000..0o377776)
        installed: List[str] = []

        lib_u1 = encode_alf_word("LIB")
        lib_u2 = encode_alf_word("   ")

        for fname in sorted(os.listdir(lib_dir)):
            fpath = os.path.join(lib_dir, fname)
            if not os.path.isfile(fpath) or fname.startswith("."):
                continue
            prog_name = fname.upper()[:6]
            text = Path(fpath).read_text(encoding="latin-1")
            words = pack_source_sectors(text)
            n_sec = len(words) // SECTOR_WORDS

            start_daddr = next_disk
            self.write_records(start_daddr, words)
            end_daddr = (start_daddr + 2 * n_sec) & 0o777776
            # Advance to next 32-record (0o100) boundary for clean separation
            step = max(0o100, ((2 * n_sec + 0o77) // 0o100) * 0o100)
            next_disk = (next_disk + step) & 0o777776
            if (next_disk & 0o300) == 0o300:
                next_disk = (next_disk + 0o100) & 0o777776

            p1 = encode_alf_word(prog_name[:3])
            p2 = encode_alf_word(prog_name[3:6])
            base = entry_idx * 8
            if base + 8 >= len(cat):
                break
            cat[base + 0] = lib_u1
            cat[base + 1] = lib_u2
            cat[base + 2] = p1
            cat[base + 3] = p2
            cat[base + 4] = start_daddr
            cat[base + 5] = end_daddr
            cat[base + 6] = 1  # Coded usage / date
            cat[base + 7] = _length_class(n_sec)
            entry_idx += 1
            installed.append(prog_name)

        cat[entry_idx * 8 + 1] = KEOF
        self.write_records(KLIBA_ADDR, cat)
        return installed

    # ------------------------------------------------------------------
    # Optional Disk Persistence (JSON)
    # ------------------------------------------------------------------

    def save(self, path: Optional[str] = None) -> None:
        target = path or self.persist_path
        if not target:
            return
        data = {f"{k:06o}": v for k, v in sorted(self.sectors.items())}
        with open(target, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.dirty = False

    def load(self, path: Optional[str] = None) -> bool:
        target = path or self.persist_path
        if not target or not os.path.exists(target):
            return False
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.sectors = {int(k, 8): [int(x) for x in v] for k, v in data.items()}
        self.dirty = False
        return True
