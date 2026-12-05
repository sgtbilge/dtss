"""1965 GE-265 Dartmouth Time-Sharing System Bare-Metal Hardware Emulator.

Package contents:
- ``bcd``: Canonical 1965 DTSS 6-bit BCD character encoding (from D30Exec OTABLE)
- ``asm235``: 20-bit GE-235 GAP Assembler (BA-1..3, AC-1..4, AR-1..2)
- ``cpu235``: 20-bit GE-235 CPU + 40-bit Auxiliary Arithmetic Unit (AAU)
- ``asm_d30``: 18-bit Datanet-30 GAP Assembler (D30Exec.txt, 0 errors)
- ``cpu_d30``: 18-bit Datanet-30 CPU + BBU-931 scanner + CIU-930 DMA
- ``dsu``: Shared Dual-Access DSU-204 disk controller & 1965 library formatter
- ``exec235``: GE-235 Executive CIU-930 mailbox & SYSEX controller
- ``system``: Full dual-processor GE-265 system orchestrator
"""

from .asm235 import GE235Assembler
from .asm_d30 import Datanet30Assembler
from .cpu235 import GE235CPU
from .cpu_d30 import Datanet30CPU
from .dsu import DSU204
from .exec235 import GE235Executive
from .system import GE265System

__all__ = [
    "GE235Assembler",
    "Datanet30Assembler",
    "GE235CPU",
    "Datanet30CPU",
    "DSU204",
    "GE235Executive",
    "GE265System",
]
