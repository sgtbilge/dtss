"""GE Datanet-30 18-bit Data Communications Processor Emulator.

Emulates the 1965 Dartmouth Time-Sharing System Datanet-30 front-end processor:
- 18-bit words (000000-777777 octal), 16K core memory (00000-37777 octal)
- Registers: A (18-bit), B (18-bit), C (7-bit channel/index), P (14-bit PC),
  Q (18-bit real-time interval counter)
- Special flip-flops: ZERO, PLUS (sign), EVEN, CB1, CB2, PARITY (saved/restored
  by STF/LDF, controlled by DIF/NIS)
- Bank-switched 1024-word Program Banks, 512-word Common Data Bank,
  Channel Table addressing ($SYM | C), and Indirect/Indexed addressing (IND/INA/INB/INC)
- Hardware Q-counter real-time interrupt -> saves P to mem[0], branches to 10000 (INTER)
- Hardware Bit-Buffer Unit (BBU 931) scanner (SCN 1) for up to 40 Teletypes
- Computer Interface Unit (CIU-930 on channel PIC 61) with direct 20-bit DMA into
  GE-235 core memory and API interrupt trigger (DEF 9)
- Controller Selector Unit (CSU / DSU-204 Dual-Access Disk via SEL / CSR 0 / NIS 7)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, Dict, List, Optional

MASK18 = 0o777777
MASK14 = 0o37777
MASK10 = 0o1777
MASK9 = 0o777
MASK7 = 0o177
SIGN18 = 0o400000


def s18(v: int) -> int:
    v &= MASK18
    return v - 0o1000000 if (v & SIGN18) else v


def u18(v: int) -> int:
    return v & MASK18


def _parity_odd(v: int, width: int = 18) -> bool:
    return (v & ((1 << width) - 1)).bit_count() & 1 == 1


@dataclass
class BBUChannel:
    """State of one Bit-Buffer Unit (BBU-931) Teletype line."""

    channel: int
    connected: bool = False        # True when terminal is dialing / online
    ringing: bool = False          # Active incoming ring (until DTR asserted)
    dtr: bool = False              # Data Terminal Ready (DEF 4 sets, DEF 3 clears)
    echoplex: bool = True          # DEF 6 = input/echo mode, DEF 7 = output mode
    tx_ticks: int = 0              # Bit-time countdown for current 11-bit char
    rx_ticks: int = 0              # Bit-time pacing for incoming chars
    tx_queue: Deque[str] = field(default_factory=deque)
    rx_queue: Deque[int] = field(default_factory=deque)  # 7-bit ASCII ints (0 = BREAK)

    def dial_in(self) -> None:
        self.connected = True
        self.ringing = True

    def hang_up(self) -> None:
        self.connected = False
        self.ringing = False

    def send_ascii(self, text: str) -> None:
        for ch in text:
            code = ord(ch) & 0x7F
            if ch == "\n":
                code = 0x0D  # Teletype sends CR
            self.rx_queue.append(code)

    def send_break(self) -> None:
        self.rx_queue.append(0)


class D30Halt(Exception):
    """Raised on Datanet-30 HLT instruction when halt-enable is active."""


class Datanet30CPU:
    """18-bit GE Datanet-30 processor with BBU, CIU-930, and DSU-204 hooks."""

    def __init__(self) -> None:
        self.mem: List[int] = [0] * 16384  # 16K x 18-bit words (00000..37777)

        # Core registers
        self.A: int = 0
        self.B: int = 0
        self.C: int = 0
        self.P: int = 0
        self.Q: int = 0  # Real-time countdown timer (counts down to 0 -> INTER at 10000)

        # Branch flip-flops (set by Z-drivers!)
        self.ff_zero: bool = True    # True => Z == 0 (BZE taken), False => Z != 0 (BNZ taken)
        self.ff_plus: bool = True    # True => bit 18 == 0 (BPL taken), False => bit 18 == 1 (BMI taken)
        self.ff_even: bool = True    # True => bit 1 == 0 (BEV taken), False => bit 1 == 1 (BOD taken)

        # Special / I/O flip-flops (CB1, CB2, PARITY, BUZZER)
        self.cb1: bool = False       # Control Bit 1 (GE-235 bit 1 on CIU, DIF 8 / NIS 8)
        self.cb2: bool = False       # Control Bit 2 (GE-235 bit 0 sign on CIU, DIF 9 / NIS 9)
        self.parity_ff: bool = False # Parity flip-flop (DIF 0 / NIS 0)
        self.buzzer: bool = False

        # Console switches (18 bits: bit 0 = Switch 1 -> 1 suppresses HWE LOAD msg!)
        # Switch 18 (bit 17 = 0o400000) down pauses BOOT; Switch 17 (bit 16 = 0o200000) suppresses batch API
        self.switches: int = 0o000001  # Switch 1 UP (1) suppresses "THERE HAS BEEN A MALFUNCTION" on cold boot
        self.manual_mode: bool = False
        self.halt_disable: bool = False

        # Bit-Buffer Unit (40 Teletype lines: 1..40)
        self.bbu: Dict[int, BBUChannel] = {ch: BBUChannel(ch) for ch in range(1, 41)}
        # Default channel table bases (match D30Exec.txt; updated if symbols differ)
        self.sw1_base: int = 0o01000
        self.sw2_base: int = 0o01200
        self.sw3_base: int = 0o01400

        # CIU-930 state (connected to GE-235 core memory)
        self.ciu_addr: int = 0
        self.ciu_receive_mode: bool = False
        self.ge235_mem: Optional[List[int]] = None
        self.on_ciu_api: Optional[Callable[[], None]] = None

        # CSU / DSU-204 Dual-Access Disk hooks
        self.on_dsu_sel: Optional[Callable[[Datanet30CPU], None]] = None
        self.on_dsu_csr: Optional[Callable[[int], int]] = None
        self.on_hw_load: Optional[Callable[[Datanet30CPU], None]] = None
        self.on_tty_output: Optional[Callable[[int, str], None]] = None

        # Timing / execution counters
        self.cycles: int = 0
        self.instructions: int = 0
        self.q_armed: bool = False
        self.halted: bool = False
        self.interrupts_fired: int = 0

        # Last Z-driver value for word/char parity checks (NIS 1/2/3)
        self._last_z: int = 0

    # ------------------------------------------------------------------
    # Image & Memory helpers
    # ------------------------------------------------------------------

    def load_image(self, image: Dict[int, int], entry: int = 0) -> None:
        for addr, word in image.items():
            self.mem[addr & MASK14] = word & MASK18
        if entry:
            self.P = entry & MASK14

    def _set_z_flags(self, val: int) -> None:
        v = val & MASK18
        self._last_z = v
        self.ff_zero = (v == 0)
        self.ff_plus = ((v & SIGN18) == 0)
        self.ff_even = ((v & 1) == 0)

    def _eff_addr(self, instr: int, next_p: int) -> int:
        mode = (instr >> 9) & 7
        partial = instr & MASK9
        base_mode = mode & 3
        if base_mode == 0:
            ea = (next_p & 0o36000) | partial
        elif base_mode == 1:
            ea = (next_p & 0o36000) | 0o1000 | partial
        elif base_mode == 2:
            ea = partial  # Common Data Bank 00000-00777
        else:
            # Channel table addressing: (partial << 4) | C
            ea = ((partial << 4) | (self.C & MASK7)) & MASK14

        if mode & 4:  # Indirect addressing (with optional A/B/C indexing!)
            ptr = self.mem[ea]
            idx_mode = (ptr >> 15) & 7
            target = ptr & MASK14
            if idx_mode == 1:  # INA
                target = (target + self.A) & MASK14
            elif idx_mode == 2:  # INB
                target = (target + self.B) & MASK14
            elif idx_mode == 3:  # INC
                target = (target + self.C) & MASK14
            ea = target
        return ea & MASK14

    # ------------------------------------------------------------------
    # Single Instruction Execution
    # ------------------------------------------------------------------

    def step(self) -> int:
        """Execute one Datanet-30 instruction; return word-times consumed."""
        if self.halted:
            return 0

        # Check Q-counter hardware interrupt BEFORE instruction fetch!
        if self.q_armed and self.Q <= 0:
            self.q_armed = False
            self.mem[0] = self.P & MASK14
            self.P = 0o10000  # Hardware interrupt vector (INTER)
            self.interrupts_fired += 1

        cur_p = self.P & MASK14
        instr = self.mem[cur_p]
        next_p = (cur_p + 1) & MASK14
        self.P = next_p
        self.instructions += 1

        opc = (instr >> 12) & 0o77
        wt = self._execute(opc, instr, next_p)
        self.cycles += wt

        if self.q_armed:
            self.Q -= wt
            if self.Q < 0:
                self.Q = 0
        return wt

    def _execute(self, opc: int, instr: int, next_p: int) -> int:
        # ---- Group 00-07: Non-memory instructions ----
        if opc == 0o00:  # HLT
            if self.manual_mode and not self.halt_disable:
                self.halted = True
                raise D30Halt(f"Datanet-30 HLT {instr & MASK10:04o} at {(next_p - 1) & MASK14:05o}")
            if not self.manual_mode and self.on_hw_load:
                self.on_hw_load(self)
            return 1

        if opc == 0o01:  # C-Register immediate ops (AIC, PIC, NCZ, XCZ)
            sub = (instr >> 9) & 7
            imm = instr & MASK7
            if sub == 0:  # AIC I
                self.C = (self.C + imm) & MASK7
                self._set_z_flags(self.C)
            elif sub == 1:  # PIC I
                self.C = imm
                self._set_z_flags(self.C)
            elif sub == 2:  # NCZ I
                self._set_z_flags(self.C & imm)
            elif sub == 4:  # XCZ I
                self._set_z_flags(self.C ^ imm)
            return 1

        if opc == 0o02:  # NIS, NES, DIF, DEF
            sub = (instr >> 10) & 3
            mask = instr & MASK10
            if sub == 0:  # NIS I
                self._exec_nis(mask)
            elif sub == 1:  # NES I
                self._exec_nes(mask)
            elif sub == 2:  # DIF I
                self._exec_dif(mask)
            elif sub == 3:  # DEF I
                self._exec_def(mask)
            return 1

        if opc == 0o03:  # SCN / CSR
            sub = (instr >> 10) & 3
            imm = instr & MASK7
            if sub == 0:  # SCN I
                n_scanned = self._exec_scn(imm)
                return 1 + 3 * n_scanned
            elif sub == 1:  # CSR I
                if self.on_dsu_csr is not None:
                    status = self.on_dsu_csr(imm) & MASK18
                else:
                    status = 1  # Ready, no error
                self.B = status
                self._set_z_flags(status)
                return 2
            return 1

        if 0o04 <= opc <= 0o07:  # Register Transfer instructions
            self._exec_reg_transfer(instr)
            return 1

        # ---- Group 10-17: Branch instructions ----
        if 0o10 <= opc <= 0o17:
            # Note: Branch instructions do NOT modify branch flip-flops!
            ea = self._eff_addr(instr, next_p)
            if opc == 0o10:  # BRU M
                self.P = ea
                return 1
            if opc == 0o11:  # BRS M: store next_p in M, branch to mem[M+1]
                self.mem[ea] = next_p
                self.P = self.mem[(ea + 1) & MASK14] & MASK14
                return 3
            taken = False
            if opc == 0o12:  # BZE
                taken = self.ff_zero
            elif opc == 0o13:  # BNZ
                taken = not self.ff_zero
            elif opc == 0o14:  # BPL
                taken = self.ff_plus
            elif opc == 0o15:  # BMI
                taken = not self.ff_plus
            elif opc == 0o16:  # BEV
                taken = self.ff_even
            elif opc == 0o17:  # BOD
                taken = not self.ff_even
            if taken:
                self.P = ea
            return 1

        # ---- Memory-addressing data/ALU instructions (20-77) ----
        ea = self._eff_addr(instr, next_p)

        # Group 20-26: Special Load
        if opc == 0o20:  # LDC M
            val = self.mem[ea]
            self.C = val & MASK7
            self._set_z_flags(self.C)
            return 2
        if opc == 0o21:  # LDD M (A <- M, B <- M+1)
            self.A = self.mem[ea] & MASK18
            self.B = self.mem[(ea + 1) & MASK14] & MASK18
            self._set_z_flags(self.B)
            return 3
        if opc == 0o22:  # LDZ M (test M to Z drivers only)
            self._set_z_flags(self.mem[ea])
            return 2
        if opc == 0o23:  # LDQ M (load Q countdown timer)
            val = self.mem[ea] & MASK18
            self.Q = val
            self.q_armed = (val > 0)
            self._set_z_flags(val)
            return 2
        if opc == 0o25:  # LDT M (send M to transmit data drivers -> CIU address reg)
            val = self.mem[ea] & MASK18
            self._set_z_flags(val)
            if self.C == 61:  # CIU-930 address register load
                self.ciu_addr = val & MASK14
            return 2
        if opc == 0o26:  # LDF M (Load Special Flip-Flops from M: bits 18, 10, 9, 8, 2, 1)
            val = self.mem[ea]
            self.ff_even = not bool(val & (1 << 0))   # bit 1: 1=odd, 0=even
            self.ff_zero = not bool(val & (1 << 1))   # bit 2: 1=nonzero, 0=zero
            self.cb1 = bool(val & (1 << 7))           # bit 8
            self.cb2 = bool(val & (1 << 8))           # bit 9
            self.parity_ff = bool(val & (1 << 9))     # bit 10
            self.ff_plus = not bool(val & (1 << 17))  # bit 18: 1=minus, 0=plus
            return 2

        # Group 30-37: Special Store & RMW
        if opc == 0o30:  # STC M
            self.mem[ea] = self.C & MASK7
            self._set_z_flags(self.C)
            return 2
        if opc == 0o31:  # STD M (M <- A, M+1 <- B)
            self.mem[ea] = self.A & MASK18
            self.mem[(ea + 1) & MASK14] = self.B & MASK18
            self._set_z_flags(self.B)
            return 3
        if opc == 0o32:  # STZ M
            self.mem[ea] = 0
            self._set_z_flags(0)
            return 2
        if opc == 0o33:  # CMM M (M <- ~M, 1's complement)
            res = (~self.mem[ea]) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o34:  # ADO M (M <- M + 1)
            res = (self.mem[ea] + 1) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o35:  # SBO M (M <- M - 1)
            res = (self.mem[ea] - 1) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o36:  # STF M (Store Special Flip-Flops into M)
            word = 0
            if not self.ff_even:
                word |= 1 << 0
            if not self.ff_zero:
                word |= 1 << 1
            if self.cb1:
                word |= 1 << 7
            if self.cb2:
                word |= 1 << 8
            if self.parity_ff:
                word |= 1 << 9
            if not self.ff_plus:
                word |= 1 << 17
            self.mem[ea] = word
            return 2
        if opc == 0o37:  # AMD M (36-bit double add: (A,B) += (M, M+1))
            ab = ((self.A & MASK18) << 18) | (self.B & MASK18)
            mm = ((self.mem[ea] & MASK18) << 18) | (self.mem[(ea + 1) & MASK14] & MASK18)
            total = (ab + mm) & ((1 << 36) - 1)
            self.A = (total >> 18) & MASK18
            self.B = total & MASK18
            self._set_z_flags(self.A)
            self.ff_zero = (total == 0)
            self.ff_even = ((self.B & 1) == 0)
            return 3

        # Group 40-46: A-Register Load / ALU
        m = self.mem[ea] & MASK18
        if opc == 0o40:  # LDA
            self.A = m
            self._set_z_flags(m)
            return 2
        if opc == 0o41:  # CMA (A <- ~M)
            self.A = (~m) & MASK18
            self._set_z_flags(self.A)
            return 2
        if opc == 0o42:  # AMA (A <- A + M)
            self.A = (self.A + m) & MASK18
            self._set_z_flags(self.A)
            return 2
        if opc == 0o43:  # NMA (A <- A & M)
            self.A = (self.A & m) & MASK18
            self._set_z_flags(self.A)
            return 2
        if opc == 0o44:  # RMA (A <- A | M)
            self.A = (self.A | m) & MASK18
            self._set_z_flags(self.A)
            return 2
        if opc == 0o45:  # XMA (A <- A ^ M)
            self.A = (self.A ^ m) & MASK18
            self._set_z_flags(self.A)
            return 2
        if opc == 0o46:  # AAZ (Z <- A + M)
            self._set_z_flags((self.A + m) & MASK18)
            return 2

        # Group 50-57: A-Register Store / RMW / Test
        if opc == 0o50:  # STA
            self.mem[ea] = self.A & MASK18
            self._set_z_flags(self.A)
            return 2
        if opc == 0o51:  # CAM (M <- ~A)
            res = (~self.A) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o52:  # AAM (M <- M + A)
            res = (m + self.A) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 3
        if opc == 0o53:  # NAM (M <- M & A)
            res = (m & self.A) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o54:  # RAM (M <- M | A)
            res = (m | self.A) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o55:  # XAM (M <- M ^ A)
            res = (m ^ self.A) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o56:  # NAZ (Z <- A & M)
            self._set_z_flags(self.A & m)
            return 2
        if opc == 0o57:  # XAZ (Z <- A ^ M)
            self._set_z_flags(self.A ^ m)
            return 2

        # Group 60-66: B-Register Load / ALU
        if opc == 0o60:  # LDB
            self.B = m
            self._set_z_flags(m)
            return 2
        if opc == 0o61:  # CMB (B <- ~M)
            self.B = (~m) & MASK18
            self._set_z_flags(self.B)
            return 2
        if opc == 0o62:  # AMB (B <- B + M)
            self.B = (self.B + m) & MASK18
            self._set_z_flags(self.B)
            return 2
        if opc == 0o63:  # NMB (B <- B & M)
            self.B = (self.B & m) & MASK18
            self._set_z_flags(self.B)
            return 2
        if opc == 0o64:  # RMB (B <- B | M)
            self.B = (self.B | m) & MASK18
            self._set_z_flags(self.B)
            return 2
        if opc == 0o65:  # XMB (B <- B ^ M)
            self.B = (self.B ^ m) & MASK18
            self._set_z_flags(self.B)
            return 2
        if opc == 0o66:  # ABZ (Z <- B + M)
            self._set_z_flags((self.B + m) & MASK18)
            return 2

        # Group 70-77: B-Register Store / RMW / Test
        if opc == 0o70:  # STB
            self.mem[ea] = self.B & MASK18
            self._set_z_flags(self.B)
            return 2
        if opc == 0o71:  # CBM (M <- ~B)
            res = (~self.B) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o72:  # ABM (M <- M + B)
            res = (m + self.B) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 3
        if opc == 0o73:  # NBM (M <- M & B)
            res = (m & self.B) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o74:  # RBM (M <- M | B)
            res = (m | self.B) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o75:  # XBM (M <- M ^ B)
            res = (m ^ self.B) & MASK18
            self.mem[ea] = res
            self._set_z_flags(res)
            return 2
        if opc == 0o76:  # NBZ (Z <- B & M)
            self._set_z_flags(self.B & m)
            return 2
        if opc == 0o77:  # XBZ (Z <- B ^ M)
            self._set_z_flags(self.B ^ m)
            return 2

        raise D30Halt(f"UNIMPLEMENTED D-30 OPCODE {instr:06o} at {(next_p - 1) & MASK14:05o}")

    # ------------------------------------------------------------------
    # Register Transfer Instructions (040..072)
    # ------------------------------------------------------------------

    def _exec_reg_transfer(self, instr: int) -> None:
        sub = (instr >> 10) & 0o77  # bits 18..11 -> 0o20..0o35 (octal 040..072 >> 1)
        op_hi = (instr >> 10) & 0o77
        # Exact mapping from instr & 0o776000:
        op_code = instr & 0o776000
        bits = instr & MASK10

        # Build Y by ORing all selected FROM sources
        y = 0
        if bits & (1 << 9):  # A
            y |= self.A & MASK18
        if bits & (1 << 8):  # B
            y |= self.B & MASK18
        if bits & (1 << 7):  # C
            y |= self.C & MASK7
        if bits & (1 << 6):  # Q
            y |= self.Q & MASK18
        if bits & (1 << 5):  # R (Receive data lines -> CIU-930 read!)
            y |= self._read_receive_bus()
        if bits & (1 << 4):  # S (Console insert switches)
            y |= self.switches & MASK18

        # Apply transfer transformation Y -> Z
        if op_code == 0o060000:    # TRA
            z = y
        elif op_code == 0o062000:  # TRC
            z = (~y) & MASK18
        elif op_code == 0o040000:  # SL1
            z = (y << 1) & MASK18
        elif op_code == 0o042000:  # SR1
            z = (y >> 1) & MASK18
        elif op_code == 0o044000:  # SL6
            z = (y << 6) & MASK18
        elif op_code == 0o046000:  # SR6
            z = (y >> 6) & MASK18
        elif op_code == 0o050000:  # CL1
            z = ((y << 1) | (y >> 17)) & MASK18
        elif op_code == 0o052000:  # CR1
            z = ((y >> 1) | ((y & 1) << 17)) & MASK18
        elif op_code == 0o054000:  # CL6
            z = ((y << 6) | (y >> 12)) & MASK18
        elif op_code == 0o056000:  # CR6
            z = ((y >> 6) | ((y & 0o77) << 12)) & MASK18
        elif op_code == 0o070000:  # SLS (SL1 with B(18) entering bit 1)
            b18 = (self.B >> 17) & 1
            z = ((y << 1) | b18) & MASK18
        elif op_code == 0o072000:  # SRS (SR1 with A(1) entering bit 18)
            a1 = self.A & 1
            z = ((y >> 1) | (a1 << 17)) & MASK18
        elif op_code == 0o064000:  # BCO (8-level Friden -> 6-bit BCD)
            d1_4 = (y >> 1) & 0xF
            p_bit = (y >> 5) & 1
            d5_6 = (y >> 6) & 0x3
            c_bit = (y >> 8) & 1
            z = (d5_6 << 4) | d1_4
            self.cb1 = bool(c_bit)
            self.parity_ff = bool(p_bit)
        elif op_code == 0o066000:  # BC1 (6-bit BCD -> 8-level Friden)
            d1_4 = y & 0xF
            d5_6 = (y >> 4) & 0x3
            p_bit = 1 if _parity_odd(y & 0x3F, 6) else 0
            c_bit = 1 if self.cb1 else 0
            z = (0b111 << 9) | (c_bit << 8) | (d5_6 << 6) | (p_bit << 5) | (d1_4 << 1)
        else:
            z = y

        self._set_z_flags(z)

        # Store Z to all selected TO destinations
        if bits & (1 << 3):  # A
            self.A = z & MASK18
        if bits & (1 << 2):  # B
            self.B = z & MASK18
        if bits & (1 << 1):  # C
            self.C = z & MASK7
        if bits & (1 << 0):  # T (Transmit data lines -> CIU-930 write!)
            self._write_transmit_bus(z & MASK18)

    # ------------------------------------------------------------------
    # Internal / External Function & Status Lines (DIF, NIS, DEF, NES)
    # ------------------------------------------------------------------

    def _exec_dif(self, mask: int) -> None:
        if mask & (1 << 0):  # DIF 1: Reset CB1, CB2, Parity FF
            self.cb1 = False
            self.cb2 = False
            self.parity_ff = False
        if mask & (1 << 1):  # DIF 2: Reset buzzer
            self.buzzer = False
        if mask & (1 << 2):  # DIF 3: Set buzzer
            self.buzzer = True
        if mask & (1 << 3):  # DIF 4: Initiate hardware load
            if self.on_hw_load is not None:
                self.on_hw_load(self)
        if mask & (1 << 6):  # DIF 7: SEL (Controller Selector -> DSU-204!)
            if self.on_dsu_sel is not None:
                self.on_dsu_sel(self)
        if mask & (1 << 7):  # DIF 8: Set CB1
            self.cb1 = True
        if mask & (1 << 8):  # DIF 9: Set CB2
            self.cb2 = True
        if mask & (1 << 9):  # DIF 0: Set Parity FF
            self.parity_ff = True

    def _exec_nis(self, mask: int) -> None:
        status = 0
        if _parity_odd(self._last_z & 0o77, 6):
            status |= 1 << 0  # NIS 1: char parity
        if _parity_odd(self._last_z, 18):
            status |= 1 << 1  # NIS 2: word parity
        if self.cb2 == _parity_odd(self._last_z, 18):
            status |= 1 << 2  # NIS 3
        if self.manual_mode:
            status |= 1 << 3  # NIS 4: MANUAL switch
        # NIS 7: Controller Selector Ready (always ready in synchronous emulation)
        status |= 1 << 6
        if self.cb1:
            status |= 1 << 7  # NIS 8
        if self.cb2:
            status |= 1 << 8  # NIS 9
        if self.parity_ff:
            status |= 1 << 9  # NIS 0
        self._set_z_flags(status & mask)

    def _exec_def(self, mask: int) -> None:
        ch = self.C
        if ch == 61:  # CIU-930 external function drivers
            if mask & (1 << 9):  # DEF 0: Clear CIU address register
                self.ciu_addr = 0
                self.ciu_receive_mode = False
            if mask & (1 << 0):  # DEF 1: Set CIU receive mode
                self.ciu_receive_mode = True
            if mask & (1 << 1):  # DEF 2: Set CIU transmit mode
                self.ciu_receive_mode = False
            if mask & (1 << 8):  # DEF 9: Send API interrupt to GE-235!
                if self.on_ciu_api is not None:
                    self.on_ciu_api()
            return

        # BBU-931 Teletype channel control
        unit = self.bbu.get(ch)
        if unit is None:
            return
        if mask & (1 << 2):  # DEF 3: Clear DTR (hang up)
            unit.dtr = False
        if mask & (1 << 3):  # DEF 4: Set DTR (answer phone)
            unit.dtr = True
            unit.ringing = False
        if mask & (1 << 5):  # DEF 6: Echoplex / Input mode
            unit.echoplex = True
        if mask & (1 << 6):  # DEF 7: Output mode
            unit.echoplex = False

    def _exec_nes(self, mask: int) -> None:
        ch = self.C
        status = 0
        if ch == 61:  # CIU-930 external status
            # NES 1 = 1 -> CIU ready!
            status |= 1 << 0
            self._set_z_flags(status & mask)
            return

        # BBU-931 Teletype external status (active-LOW polarity in D30Exec!)
        # NES 9: 0 = RINGING, 1 = NO RING
        # NES 6: 0 = CARRIER ON, 1 = CARRIER OFF
        unit = self.bbu.get(ch)
        if unit is None:
            # No ring, no carrier
            status |= (1 << 8) | (1 << 5)
        else:
            if not unit.ringing:
                status |= 1 << 8  # NES 9 = 1 (not ringing)
            if not (unit.connected and unit.dtr):
                status |= 1 << 5  # NES 6 = 1 (carrier off)
        self._set_z_flags(status & mask)

    # ------------------------------------------------------------------
    # CIU-930 DMA Bus (20-bit GE-235 core <-> 18-bit D-30 + CB1/CB2)
    # ------------------------------------------------------------------

    def _read_receive_bus(self) -> int:
        if self.C != 61 or self.ge235_mem is None:
            return 0
        # CIU-930 pre-increments address register on every transfer!
        self.ciu_addr = (self.ciu_addr + 1) & MASK14
        w20 = self.ge235_mem[self.ciu_addr] & 0o3777777
        self.cb2 = bool(w20 & 0o2000000)  # GE-235 bit 0 (sign) -> CB2 (NIS 9)
        self.cb1 = bool(w20 & 0o1000000)  # GE-235 bit 1 -> CB1 (NIS 8)
        return w20 & MASK18

    def _write_transmit_bus(self, val18: int) -> None:
        if self.C != 61 or self.ge235_mem is None:
            return
        self.ciu_addr = (self.ciu_addr + 1) & MASK14
        w20 = (val18 & MASK18)
        if self.cb1:
            w20 |= 0o1000000
        if self.cb2:
            w20 |= 0o2000000
        self.ge235_mem[self.ciu_addr] = w20

    # ------------------------------------------------------------------
    # Hardware Bit-Buffer Unit Scanner (SCN 1)
    # ------------------------------------------------------------------

    def _exec_scn(self, start_ch: int) -> int:
        """Scan BBU channels 1..40 for one Teletype bit-time (9 ms = 1/11 char-time)."""
        scanned = 0
        for ch in range(max(1, start_ch), 41):
            scanned += 1
            unit = self.bbu[ch]
            sw1_addr = (self.sw1_base + ch) & MASK14
            sw2_addr = (self.sw2_base + ch) & MASK14
            sw3_addr = (self.sw3_base + ch) & MASK14

            sw1 = self.mem[sw1_addr]
            sw2 = self.mem[sw2_addr]
            sw3 = self.mem[sw3_addr]

            # ---- Transmit side ($SW2 low12 / $SW1 -> terminal, $SW2 bit 18 = xmit ready) ----
            # Only active when channel is in output mode (DEF 7 clears echoplex)
            if not unit.echoplex:
                sw2_lo = sw2 & 0o7777
                if sw2_lo != 0o7777:
                    # Direct character preloaded in $SW2 (e.g. INPTB1 '?' prompt!)
                    unit.tx_ticks += 1
                    if unit.tx_ticks >= 11:
                        unit.tx_ticks = 0
                        if (sw2_lo & 1) == 0:
                            ascii_code = (sw2_lo >> 1) & 0x7F
                            if ascii_code not in (0x00, 0x04, 0x7F):
                                out_ch = chr(ascii_code)
                                unit.tx_queue.append(out_ch)
                                if self.on_tty_output is not None:
                                    self.on_tty_output(ch, out_ch)
                        self.mem[sw2_addr] = (sw2 & 0o770000) | 0o7777
                elif (sw2 & SIGN18) == 0:
                    unit.tx_ticks += 1
                    if unit.tx_ticks >= 11:
                        unit.tx_ticks = 0
                        # Bit 0 == 0 means a start bit was loaded by CIRC1 (not mark-hold 0o7777)
                        if (sw1 & 1) == 0:
                            ascii_code = (sw1 >> 1) & 0x7F
                            # Ignore RUBOUT (0x7F), NUL (0x00), and EOT (0x04)
                            if ascii_code not in (0x00, 0x04, 0x7F):
                                out_ch = chr(ascii_code)
                                unit.tx_queue.append(out_ch)
                                if self.on_tty_output is not None:
                                    self.on_tty_output(ch, out_ch)
                        # Reset shift register to mark-hold and signal XMIT READY
                        self.mem[sw1_addr] = 0o7777
                        self.mem[sw2_addr] = sw2 | SIGN18

            # ---- Receive side (terminal -> $SW3 bit 18 = recv ready) ----
            if unit.rx_queue and (sw3 & SIGN18) == 0:
                unit.rx_ticks += 1
                if unit.rx_ticks >= 11:
                    unit.rx_ticks = 0
                    code = unit.rx_queue.popleft() & 0x7F
                    # 11-bit frame: bit 0 = start(0), bits 1..7 = 7-bit ASCII
                    # Bit 18 (SIGN18) = Receive Character Flag for CIRC2X!
                    self.mem[sw3_addr] = SIGN18 | (code << 1)
            else:
                unit.rx_ticks = 0

        return scanned
