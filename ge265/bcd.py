"""Canonical 1965 DTSS 6-bit BCD character encoding (from D30Exec.txt OTABLE).

All 1965 GE-265 software (Datanet-30 Executive, GE-235 Executive, BASIC Rev 1,
and Dartmouth ALGOL) stores text packed 3 characters per 18/20-bit word using
this exact 6-bit BCD code table.
"""

from __future__ import annotations

from typing import Dict, List

# Special 6-bit BCD control codes in 1965 DTSS
BCD_BELL = 0o32
BCD_CR = 0o37
BCD_XOFF = 0o52
BCD_EOM = 0o55
BCD_SPACE = 0o60
BCD_LF = 0o72
BCD_FILL = 0o77

# Exact 64-entry mapping from D30Exec.txt OTABLE (lines 943-1006)
BCD_TO_ASCII: Dict[int, str] = {
    0o00: "0", 0o01: "1", 0o02: "2", 0o03: "3",
    0o04: "4", 0o05: "5", 0o06: "6", 0o07: "7",
    0o10: "8", 0o11: "9", 0o12: "'", 0o13: ":",
    0o14: "(", 0o15: ";", 0o16: "=", 0o17: "\\",
    0o20: "+", 0o21: "A", 0o22: "B", 0o23: "C",
    0o24: "D", 0o25: "E", 0o26: "F", 0o27: "G",
    0o30: "H", 0o31: "I", 0o32: "\x07", 0o33: ".",
    0o34: '"', 0o35: "?", 0o36: "<", 0o37: "\r",
    0o40: "-", 0o41: "J", 0o42: "K", 0o43: "L",
    0o44: "M", 0o45: "N", 0o46: "O", 0o47: "P",
    0o50: "Q", 0o51: "R", 0o52: "",  0o53: "$",
    0o54: "*", 0o55: "",  0o56: ">", 0o57: "^",
    0o60: " ", 0o61: "/", 0o62: "S", 0o63: "T",
    0o64: "U", 0o65: "V", 0o66: "W", 0o67: "X",
    0o70: "Y", 0o71: "Z", 0o72: "\n", 0o73: ",",
    0o74: ")", 0o75: "[", 0o76: "]", 0o77: "",
}

ASCII_TO_BCD: Dict[str, int] = {
    ch: code for code, ch in BCD_TO_ASCII.items() if ch and code not in (0o52, 0o55, 0o77)
}
# Map up-arrow / caret and lowercase aliases
ASCII_TO_BCD["\n"] = BCD_LF
ASCII_TO_BCD["\r"] = BCD_CR


def encode_alf_word(text: str) -> int:
    """Pack up to 3 characters into an 18-bit DTSS BCD word (space-padded right)."""
    s = (text.upper() + "   ")[:3]
    c0 = ASCII_TO_BCD.get(s[0], BCD_SPACE)
    c1 = ASCII_TO_BCD.get(s[1], BCD_SPACE)
    c2 = ASCII_TO_BCD.get(s[2], BCD_SPACE)
    return (c0 << 12) | (c1 << 6) | c2


def pack_source_sectors(text: str) -> List[int]:
    """Pack ASCII source text into 64-word DSU-204 sectors in 1965 DTSS format.

    Each line has CR (0o37) placed in the rightmost character slot of its final
    word, padded before CR with FILL (0o77) as needed. File ends with EOM
    word 0o777755 and is padded to a multiple of 64 words with 0o777777.
    """
    words: List[int] = []
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not raw_line.strip():
            continue
        chars = [ASCII_TO_BCD.get(ch.upper(), BCD_SPACE) for ch in raw_line]
        rem = len(chars) % 3
        if rem == 0:
            chars.extend([BCD_FILL, BCD_FILL, BCD_CR])
        elif rem == 1:
            chars.extend([BCD_FILL, BCD_CR])
        else:
            chars.append(BCD_CR)
        for i in range(0, len(chars), 3):
            words.append((chars[i] << 12) | (chars[i + 1] << 6) | chars[i + 2])
    words.append(0o777755)
    while len(words) % 64 != 0:
        words.append(0o777777)
    return words


def decode_bcd_words(words: List[int]) -> str:
    """Decode DTSS packed BCD words until EOM (0o55), normalizing CR to newline."""
    out: List[str] = []
    for w in words:
        for shift in (12, 6, 0):
            ch = (w >> shift) & 0o77
            if ch == BCD_EOM:
                return "".join(out)
            if ch == BCD_CR:
                out.append("\n")
            elif ch in (BCD_LF, BCD_FILL, BCD_XOFF):
                continue
            else:
                out.append(BCD_TO_ASCII.get(ch, ""))
    return "".join(out)
