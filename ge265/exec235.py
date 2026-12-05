"""GE-235 Executive Mailbox Controller for the 1965 GE-265 DTSS.

Bridges the real 1965 Datanet-30 Executive (over the CIU-930 11-word mailbox
at GE-235 core locations 00214-00226 and shared DSU-204 disk) to our emulated
20-bit GE-235 CPU + 40-bit AAU running the real 1965 Dartmouth BASIC Rev. 1
and Stephen Garland's 1965 Dartmouth ALGOL Compiler + Runtime binaries.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .bcd import (
    BCD_CR,
    BCD_EOM,
    BCD_FILL,
    BCD_SPACE,
    decode_bcd_words,
    encode_alf_word,
    pack_source_sectors,
)
from .cpu235 import GE235CPU, GE235Halt
from .dsu import DSU204, SECTOR_WORDS

# GE-235 CIU-930 Mailbox locations (verified in D30Exec.txt L1571-1589)
MBX0 = 0o00214  # Command (bit 19=1 from D-30) / Reply (bit 19=0 from 235)
MBX1 = 0o00215  # System ID ('BAS' / 'ALG') in; Length or Runtime out
MBX2 = 0o00216  # Start disk addr / 6K swap addr in; List addr or $OUT flag out
MBX3 = 0o00217  # End disk addr / swap len in; List offset or $SWLEN out
MBX4 = 0o00220  # Selective list line hi / User num hi
MBX5 = 0o00221  # Selective list line lo / User num lo
MBX6 = 0o00222  # Problem name hi
MBX7 = 0o00223  # Problem name lo
MBX8 = 0o00224  # Real-time clock hi (e.g. ' 10')
MBX9 = 0o00225  # Real-time clock lo (e.g. ':15')
MBX10 = 0o00226 # Special mailbox

# D-30 -> GE-235 Mailbox Commands (low 18 bits when bit 19 == 1)
CMD_EDIT = 0
CMD_START = 1
CMD_CONT = 2
CMD_DUMP = 3
CMD_DSKRD = 4
CMD_DSKWR = 5
CMD_TEACH = 6
CMD_BATCH = 7

# GE-235 -> D-30 Reply codes (bit 19 == 0)
REP_ERROR = 1
REP_EDIT_OK = 2     # Also DSKRD OK
REP_DSKWR_OK = 3    # DSKWR OK
REP_SWAP = 4        # SCNTD: quantum expired, request DUMP
REP_TERM = 5        # SCNTT: terminal exit (SYSEX A=0)
REP_IOUT = 6        # SCNTO: intermediate output (SYSEX A=1)
REP_INPUT = 7       # SCNTI: real-time INPUT (SYSEX A=2)

SYS_BAS = encode_alf_word("BAS")
SYS_ALG = encode_alf_word("ALG")


def load_tru_image(path: str) -> Dict[int, int]:
    """Load a verified Dartmouth 20-bit octal .TRU memory image."""
    img: Dict[int, int] = {}
    with open(path, "r", encoding="latin-1") as f:
        for line in f:
            line = line.strip()
            if not line or "|" not in line:
                continue
            parts = line.split("|")
            img[int(parts[0], 8)] = int(parts[1], 8)
    return img


@dataclass
class SuspendedJob:
    """Saved GE-235 CPU/AAU state for a time-sliced, IOUT, or INPUT job."""

    swap_base: int
    system_id: int
    mem_6k: List[int]        # Core 04000..17777 (6K user area)
    mem_low: List[int]       # Core 00000..03777 (index groups + runtime constants)
    mem_hi: List[int]        # Core 20000..33777 (compiler/runtime overlay)
    P: int
    A: int
    Q: int
    N: int
    G: int
    C: int
    overflow: bool
    aau_mode: int
    aau_trpmode: bool
    AX: Tuple[int, int]
    QX: Tuple[int, int]
    waiting_for_input: bool = False
    runtime_ticks: int = 0


def _edit_source_lines(raw_text: str) -> List[Tuple[int, str]]:
    """Apply authentic 1965 DTSS line-number editing (merge, delete, sort)."""
    lines_by_num: Dict[int, str] = {}
    for raw in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^(\d+)(.*)$", s)
        if not m:
            continue
        num = int(m.group(1))
        rest = m.group(2).strip()
        if not rest:
            # Bare line number deletes that line!
            lines_by_num.pop(num, None)
        else:
            lines_by_num[num] = f"{num} {rest}"
    return sorted(lines_by_num.items(), key=lambda kv: kv[0])


def _decode_bcd_line_num(w1: int, w2: int) -> Optional[int]:
    """Decode selective-list line number from MBX4/MBX5 (0o777777 => full list)."""
    if (w1 & 0o777777) == 0o777777:
        return None
    s = decode_bcd_words([w1 & 0o777777, w2 & 0o777777]).strip()
    m = re.match(r"^(\d+)", s)
    return int(m.group(1)) if m else None


class GE235Executive:
    """GE-235 Executive handling CIU-930 mailbox commands & SYSEX traps."""

    def __init__(
        self,
        cpu: GE235CPU,
        dsu: DSU204,
        tru_dir: Optional[str] = None,
        quantum_steps: int = 250_000,
    ) -> None:
        self.cpu = cpu
        self.dsu = dsu
        self.quantum_steps = quantum_steps

        if tru_dir is None:
            tru_dir = os.path.join(os.path.dirname(__file__), "src1965", "tru")
        self.tru_dir = tru_dir

        # Load verified 1965 GE-235 machine images
        self.img_basic = load_tru_image(os.path.join(tru_dir, "BASICCOMPILER.TRU"))
        self.img_algol_comp = load_tru_image(os.path.join(tru_dir, "ALGOLCOMPILER.TRU"))
        self.img_algol_con = load_tru_image(os.path.join(tru_dir, "ALGOLCONSTANTS.TRU"))
        self.img_algol_rt = load_tru_image(os.path.join(tru_dir, "ALGOLRUNTIME.TRU"))

        # Currently buffered source in GE-235 core 06000.. (for DSKRD/EDIT -> DSKWR/START)
        self.loaded_sectors: int = 0
        self.jobs: Dict[int, SuspendedJob] = {}  # keyed by swap_base ($STAND + OM300)

        # Initialize mailbox to idle (MBX0 = 0, MBX10 = 0) and clock
        self.cpu.mem[MBX0] = 0
        self.cpu.mem[MBX10] = 0
        self.update_clock()

    def update_clock(self) -> None:
        """Keep MBX8/MBX9 updated with current HH:MM in DTSS BCD."""
        now = time.localtime()
        hh = f"{now.tm_hour:2d}"
        mm = f"{now.tm_min:02d}"
        # D30Exec masks top char of MBX9 and replaces it with ':'
        self.cpu.mem[MBX8] = encode_alf_word(" " + hh)
        self.cpu.mem[MBX9] = encode_alf_word(":" + mm)

    def on_api_interrupt(self) -> None:
        """Called when Datanet-30 executes DEF 9 on CIU-930 (PIC 61)."""
        self.update_clock()

        # Check Special Mailbox (MBX10) first: acknowledge if negative
        sp = self.cpu.mem[MBX10]
        if sp & 0o2000000:
            self.cpu.mem[MBX10] = 0

        # Check Regular Mailbox (MBX0): bit 19 == 1 means D-30 sent a command!
        mbx0 = self.cpu.mem[MBX0]
        if (mbx0 & 0o2000000) == 0:
            return

        cmd = mbx0 & 0o777777
        if cmd == CMD_EDIT:
            self._handle_edit()
        elif cmd == CMD_DSKRD:
            self._handle_dskrd()
        elif cmd == CMD_DSKWR:
            self._handle_dskwr()
        elif cmd == CMD_START:
            self._handle_start()
        elif cmd == CMD_CONT:
            self._handle_continue()
        elif cmd == CMD_DUMP:
            self._handle_dump()
        else:
            self._reply_error(0)

        # Tell D-30 via Special Mailbox MBX10 (SBR2 = 2) that GE-235 is done with DSU-204!
        self.cpu.mem[MBX10] = 2

    # ------------------------------------------------------------------
    # Mailbox Command Handlers
    # ------------------------------------------------------------------

    def _reply_error(self, code: int) -> None:
        self.cpu.mem[MBX1] = code & 0o777777
        self.cpu.mem[MBX0] = REP_ERROR

    def _handle_edit(self) -> None:
        start_daddr = self.cpu.mem[MBX2] & 0o777776
        end_daddr = self.cpu.mem[MBX3] & 0o777776
        if end_daddr <= start_daddr:
            self._reply_error(1)  # NO PROGRAM
            return

        n_in = (end_daddr - start_daddr) // 2
        raw_words = self.dsu.read_records(start_daddr, n_in)
        raw_text = decode_bcd_words(raw_words)
        sorted_lines = _edit_source_lines(raw_text)

        if not sorted_lines:
            # Empty program after deletions -> write single EOM sector
            out_words = [0o777755] + [0o777777] * (SECTOR_WORDS - 1)
            n_out = self.dsu.write_records(start_daddr, out_words)
            self._load_source_to_core(out_words)
            self.cpu.mem[MBX1] = 2 * n_out
            self.cpu.mem[MBX2] = start_daddr
            self.cpu.mem[MBX3] = 0
            self.cpu.mem[MBX0] = REP_EDIT_OK
            return

        # Selective LIST start line (MBX4/MBX5)
        sel_line = _decode_bcd_line_num(self.cpu.mem[MBX4], self.cpu.mem[MBX5])
        sel_word_idx = 0
        all_words: List[int] = []
        found_sel = sel_line is None

        for num, text in sorted_lines:
            if not found_sel and num >= sel_line:
                sel_word_idx = len(all_words)
                found_sel = True
            line_words = pack_source_sectors(text)
            # Strip trailing EOM + sector padding to concatenate lines cleanly
            eom_pos = line_words.index(0o777755)
            all_words.extend(line_words[:eom_pos])

        all_words.append(0o777755)
        while len(all_words) % SECTOR_WORDS != 0:
            all_words.append(0o777777)

        n_out = self.dsu.write_records(start_daddr, all_words)
        self._load_source_to_core(all_words)

        sel_daddr = (start_daddr + 2 * (sel_word_idx // SECTOR_WORDS)) & 0o777776
        sel_offset = sel_word_idx % SECTOR_WORDS

        self.cpu.mem[MBX1] = 2 * n_out
        self.cpu.mem[MBX2] = sel_daddr
        self.cpu.mem[MBX3] = sel_offset
        self.cpu.mem[MBX0] = REP_EDIT_OK

    def _handle_dskrd(self) -> None:
        start_daddr = self.cpu.mem[MBX2] & 0o777776
        end_daddr = self.cpu.mem[MBX3] & 0o777776
        if end_daddr <= start_daddr:
            self._reply_error(1)
            return
        n_sec = (end_daddr - start_daddr) // 2
        words = self.dsu.read_records(start_daddr, n_sec)
        self._load_source_to_core(words)
        self.cpu.mem[MBX1] = 2 * n_sec
        self.cpu.mem[MBX2] = start_daddr
        self.cpu.mem[MBX3] = 0
        self.cpu.mem[MBX0] = REP_EDIT_OK

    def _handle_dskwr(self) -> None:
        start_daddr = self.cpu.mem[MBX2] & 0o777776
        end_daddr = self.cpu.mem[MBX3] & 0o777776
        n_sec = max(self.loaded_sectors, max(0, (end_daddr - start_daddr) // 2))
        if n_sec <= 0:
            self._reply_error(1)
            return
        words = [self.cpu.mem[0o06000 + i] & 0o777777 for i in range(n_sec * SECTOR_WORDS)]
        self.dsu.write_records(start_daddr, words)
        self.cpu.mem[MBX0] = REP_DSKWR_OK

    def _load_source_to_core(self, words: List[int]) -> None:
        max_words = 0o12000  # 06000..17777 = 5120 words = 80 sectors
        trimmed = words[:max_words]
        for i, w in enumerate(trimmed):
            self.cpu.mem[0o06000 + i] = w & 0o777777
        self.loaded_sectors = max(1, (len(trimmed) + SECTOR_WORDS - 1) // SECTOR_WORDS)

    def _handle_start(self) -> None:
        sys_id = self.cpu.mem[MBX1] & 0o777777
        swap_base = self.cpu.mem[MBX2] & 0o777776

        if sys_id not in (SYS_BAS, SYS_ALG):
            self._reply_error(0)
            return

        # Save source already loaded at 06000.. before resetting GE-235 CPU
        n_sec = self.loaded_sectors
        if n_sec <= 0:
            self._reply_error(1)
            return
        src_words = [self.cpu.mem[0o06000 + i] for i in range(n_sec * SECTOR_WORDS)]

        # Fresh GE-235 execution state (preserve mailbox 00214..00226!)
        saved_mbx = [self.cpu.mem[a] for a in range(MBX0, MBX10 + 1)]
        self.cpu.reset()
        for idx, val in enumerate(saved_mbx):
            self.cpu.mem[MBX0 + idx] = val

        # Load verified 1965 compiler image into GE-235 core
        img = self.img_basic if sys_id == SYS_BAS else self.img_algol_comp
        for addr, word in img.items():
            self.cpu.mem[addr] = word

        # Restore user source at 06000.. and set system communication words
        for i, w in enumerate(src_words):
            self.cpu.mem[0o06000 + i] = w
        self.cpu.mem[0o04002] = n_sec
        self.cpu.mem[0o04003] = n_sec
        self.cpu.mem[0o04100] = 0o777755  # Empty output buffer sentinel
        self.cpu.mem[0o00203] = 0o20000   # API index group upper-8K bit
        self.cpu.P = 0o20001

        self._run_ge235_slice(swap_base=swap_base, sys_id=sys_id, prev_ticks=0)

    def _handle_continue(self) -> None:
        sys_id = self.cpu.mem[MBX1] & 0o777777
        swap_base = self.cpu.mem[MBX2] & 0o777776
        job = self.jobs.pop(swap_base, None)
        if job is None:
            self._reply_error(0)
            return

        # Restore suspended GE-235 state (preserving current mailbox)
        saved_mbx = [self.cpu.mem[a] for a in range(MBX0, MBX10 + 1)]
        self.cpu.mem[0o00000:0o04000] = job.mem_low
        self.cpu.mem[0o04000:0o20000] = job.mem_6k
        self.cpu.mem[0o20000:0o34000] = job.mem_hi
        for idx, val in enumerate(saved_mbx):
            self.cpu.mem[MBX0 + idx] = val

        self.cpu.P = job.P
        self.cpu.A = job.A
        self.cpu.Q = job.Q
        self.cpu.N = job.N
        self.cpu.G = job.G
        self.cpu.C = job.C
        self.cpu.overflow = job.overflow
        self.cpu.aau_mode = job.aau_mode
        self.cpu.aau_trpmode = job.aau_trpmode
        self.cpu.AX = job.AX
        self.cpu.QX = job.QX

        if job.waiting_for_input:
            # Read the 1-sector user INPUT line written by D30Exec INPTC1 at swap_base + 2
            in_sec = self.dsu.read_sector(swap_base + 2)
            for i in range(SECTOR_WORDS):
                self.cpu.mem[0o04100 + i] = in_sec[i] & 0o777777
        else:
            # Clear output buffer after intermediate flush
            self.cpu.mem[0o04001] = 0
            self.cpu.mem[0o04100] = 0o777755

        self._run_ge235_slice(swap_base=swap_base, sys_id=job.system_id, prev_ticks=job.runtime_ticks)

    def _handle_dump(self) -> None:
        swap_base = self.cpu.mem[MBX2] & 0o777776
        job = self.jobs.get(swap_base)
        ticks = job.runtime_ticks if job else 0
        self.cpu.mem[MBX1] = ticks & 0o777777
        self.cpu.mem[MBX2] = 0       # No output on swap dump
        self.cpu.mem[MBX3] = 0o300   # Swap length
        self.cpu.mem[MBX0] = REP_TERM  # Wait: D-30 expects SCNTD? No, DUMPM is sent on SCNTD!

    # ------------------------------------------------------------------
    # Real GE-235 Execution Loop + SYSEX Trap Handler
    # ------------------------------------------------------------------

    def _dump_output_to_disk(self, swap_base: int, *, use_exon: bool = False) -> int:
        """Copy GE-235 output buffer 04100.. to DSU at swap_base+2 ($STAND+OM276).

        Returns 1 if non-empty output was written, else 0.
        """
        max_words = 0o06000 - 0o04100
        if use_exon:
            exon = self.cpu.mem[0o04001] & 0o37777
            if exon == 0:
                return 0
            if 0o04100 <= exon < 0o06000:
                max_words = exon - 0o04100
            elif exon < max_words:
                max_words = exon

        out_words: List[int] = []
        found_eom = False
        for i in range(max_words):
            w = self.cpu.mem[0o04100 + i] & 0o777777
            out_words.append(w)
            c0, c1, c2 = (w >> 12) & 0o77, (w >> 6) & 0o77, w & 0o77
            if c0 == BCD_EOM or c1 == BCD_EOM or c2 == BCD_EOM:
                found_eom = True
                break
        if not found_eom:
            out_words.append(0o777755)
        text = decode_bcd_words(out_words)
        if not text:
            return 0
        self.dsu.write_records(swap_base + 2, out_words)
        return 1

    def _save_job(self, swap_base: int, sys_id: int, waiting_for_input: bool, ticks: int) -> None:
        self.jobs[swap_base] = SuspendedJob(
            swap_base=swap_base,
            system_id=sys_id,
            mem_low=list(self.cpu.mem[0o00000:0o04000]),
            mem_6k=list(self.cpu.mem[0o04000:0o20000]),
            mem_hi=list(self.cpu.mem[0o20000:0o34000]),
            P=self.cpu.P,
            A=self.cpu.A,
            Q=self.cpu.Q,
            N=self.cpu.N,
            G=self.cpu.G,
            C=self.cpu.C,
            overflow=self.cpu.overflow,
            aau_mode=self.cpu.aau_mode,
            aau_trpmode=self.cpu.aau_trpmode,
            AX=self.cpu.AX,
            QX=self.cpu.QX,
            waiting_for_input=waiting_for_input,
            runtime_ticks=ticks,
        )

    def _run_ge235_slice(self, *, swap_base: int, sys_id: int, prev_ticks: int) -> None:
        cpu = self.cpu
        steps = 0
        try:
            while steps < self.quantum_steps:
                if cpu.P in (0o20000, 0o17777):
                    code = cpu.A
                    total_ticks = prev_ticks + max(1, steps // 5000)

                    if code == 0:  # SYSEX A=0: Terminal Exit
                        has_out = self._dump_output_to_disk(swap_base)
                        self.jobs.pop(swap_base, None)
                        cpu.mem[MBX1] = total_ticks & 0o777777
                        cpu.mem[MBX2] = has_out
                        cpu.mem[MBX3] = 0
                        cpu.mem[MBX0] = REP_TERM
                        return

                    if code == 1:  # SYSEX A=1: Intermediate Output Flush
                        has_out = self._dump_output_to_disk(swap_base, use_exon=True)
                        ret_p = (cpu.mem[4 * cpu.G + 1] + 1) & 0o37777
                        cpu.P = ret_p
                        if has_out:
                            self._save_job(swap_base, sys_id, waiting_for_input=False, ticks=total_ticks)
                            cpu.mem[MBX1] = total_ticks & 0o777777
                            cpu.mem[MBX2] = 1
                            cpu.mem[MBX3] = 0o300
                            cpu.mem[MBX0] = REP_IOUT
                            return
                        cpu.mem[0o04001] = 0
                        cpu.mem[0o04100] = 0o777755
                        continue

                    if code == 2:  # SYSEX A=2: Real-Time INPUT
                        has_out = self._dump_output_to_disk(swap_base, use_exon=True)
                        cpu.mem[0o04001] = 0
                        ret_p = (cpu.mem[4 * cpu.G + 1] + 1) & 0o37777
                        cpu.P = ret_p
                        self._save_job(swap_base, sys_id, waiting_for_input=True, ticks=total_ticks)
                        cpu.mem[MBX1] = total_ticks & 0o777777
                        cpu.mem[MBX2] = has_out
                        cpu.mem[MBX3] = 0o300
                        cpu.mem[MBX0] = REP_INPUT
                        return

                    if code == 3:  # SYSEX A=3: System Overlay Call (ALGOLCONSTANTS / ALGOLRUNTIME)
                        x1 = cpu.get_x(1)
                        ov_raw = cpu.mem[(x1 + 2) & 0o37777]
                        ov_num = ov_raw & 0o777777
                        is_transfer = bool(ov_raw & 0o2000000)
                        if ov_num == 1:
                            for addr, word in self.img_algol_con.items():
                                cpu.mem[addr] = word
                        elif ov_num == 2:
                            for addr, word in self.img_algol_rt.items():
                                cpu.mem[addr] = word
                        else:
                            self._reply_error(0)
                            return
                        cpu.P = 0o20001 if is_transfer else ((x1 + 5) & 0o37777)
                        continue

                    if code == 8:  # Change dump length -> return to caller
                        cpu.P = (cpu.mem[4 * cpu.G + 1] + 1) & 0o37777
                        continue

                    # Any unknown SYSEX code -> terminal error
                    self._reply_error(0)
                    return

                cpu.step()
                steps += 1
        except GE235Halt:
            self._reply_error(0)
            return

        # Quantum expired (still computing, e.g. long loop): suspend & swap out!
        total_ticks = prev_ticks + max(1, steps // 5000)
        self._save_job(swap_base, sys_id, waiting_for_input=False, ticks=total_ticks)
        cpu.mem[MBX1] = total_ticks & 0o777777
        cpu.mem[MBX2] = 0
        cpu.mem[MBX3] = 0o300
        cpu.mem[MBX0] = REP_IOUT  # Use intermediate continue so D-30 re-schedules cleanly!
