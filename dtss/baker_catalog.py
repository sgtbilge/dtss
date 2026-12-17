"""Dartmouth College Library — Experimental Online Catalog (1979-1982 BRS/DTSS Pilot).

Combines:
1. A curated offline 1979-1982 Baker Library & Dartmouth branch catalog
   (Baker Stacks, Baker Reference, Baker Special Collections, Kresge, Feldberg,
   Dana, Sanborn, Sherman Art, Paddock Music) with real pre-1982 books and
   authentic Library of Congress call numbers.
2. A live pre-1983 bridge to Dartmouth College Library's real public Ex Libris
   Alma SRU server (https://na01.alma.exlibrisgroup.com/view/sru/01DCL_INST),
   returning genuine Dartmouth (NhD) MARC21 records and real shelf holdings
   filtered to publication_year <= 1982 (configurable via SET YEAR).
"""

from __future__ import annotations

import datetime
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from dtss.tty import DTSSInterrupt, Terminal

DARTMOUTH_SRU_URL = "https://na01.alma.exlibrisgroup.com/view/sru/01DCL_INST"

SRU_NS = {
    "srw": "http://www.loc.gov/zing/srw/",
    "m": "http://www.loc.gov/MARC21/slim",
}


@dataclass
class Holding:
    library: str
    location: str
    call_number: str
    status: str = "AVAILABLE"


@dataclass
class CatalogRecord:
    rec_id: str
    author: str
    title: str
    imprint: str
    year: int
    collation: str
    call_number: str
    holdings: List[Holding] = field(default_factory=list)
    subjects: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    source: str = "BAKER 1981 (LOCAL)"
    marc_fields: List[Tuple[str, str]] = field(default_factory=list)

    def primary_library(self) -> str:
        if self.holdings:
            return self.holdings[0].library
        return "BAKER STACKS"

    def primary_call_number(self) -> str:
        if self.call_number:
            return self.call_number
        for h in self.holdings:
            if h.call_number:
                return h.call_number
        return "UNCLASSED"

    def to_marc_fields(self) -> List[Tuple[str, str]]:
        if self.marc_fields:
            return self.marc_fields
        fields: List[Tuple[str, str]] = [
            ("001", self.rec_id),
            ("040", "$a NhD $c NhD"),
        ]
        if self.call_number:
            fields.append(("050", f"$a {self.call_number}"))
        if self.author:
            fields.append(("100", f"$a {self.author}"))
        fields.append(("245", f"$a {self.title}"))
        if self.imprint:
            fields.append(("260", f"$a {self.imprint}"))
        if self.collation:
            fields.append(("300", f"$a {self.collation}"))
        for n in self.notes:
            fields.append(("500", f"$a {n}"))
        for s in self.subjects:
            fields.append(("650", f"$a {s}"))
        for h in self.holdings:
            fields.append(
                (
                    "AVA",
                    f"$b {h.library} $c {h.location} $d {h.call_number} $e {h.status.lower()}",
                )
            )
        return fields


# ----------------------------------------------------------------------
# Curated Offline 1979-1982 Dartmouth College Library Holdings
# ----------------------------------------------------------------------

def _rec(
    rec_id: str,
    author: str,
    title: str,
    imprint: str,
    year: int,
    collation: str,
    call_number: str,
    library: str,
    location: str,
    subjects: Sequence[str],
    notes: Sequence[str] = (),
    status: str = "AVAILABLE",
    extra_holdings: Sequence[Holding] = (),
) -> CatalogRecord:
    holdings = [Holding(library, location, call_number, status), *extra_holdings]
    return CatalogRecord(
        rec_id=rec_id,
        author=author,
        title=title,
        imprint=imprint,
        year=year,
        collation=collation,
        call_number=call_number,
        holdings=holdings,
        subjects=list(subjects),
        notes=list(notes),
        source="BAKER 1981 (LOCAL)",
    )


OFFLINE_BAKER_CATALOG: List[CatalogRecord] = [
    # --- DTSS, Dartmouth Computing & BASIC ---
    _rec(
        "NhD-0001",
        "Kemeny, John G. and Thomas E. Kurtz",
        "BASIC: a manual for BASIC, the elementary algebraic language designed for use with the Dartmouth Time Sharing System",
        "Hanover, N.H. : Dartmouth College Computation Center, 1966.",
        1966,
        "1 v. ; 28 cm.",
        "QA76.5 .K4",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["BASIC (Computer program language)", "Dartmouth Time-Sharing System", "Time-sharing computer systems"],
        ["Original Hanover printing used at Kiewit Computation Center."],
        extra_holdings=[Holding("BAKER SPECIAL COLL.", "D.C. HISTORY", "QA76.5 .K4", "AVAILABLE")],
    ),
    _rec(
        "NhD-0002",
        "Kemeny, John G. and Thomas E. Kurtz",
        "BASIC programming",
        "New York : Wiley, 1971. (2nd ed.; 3rd ed. 1980)",
        1980,
        "x, 334 p. : ill. ; 26 cm.",
        "QA76.73.B3 K45 1980",
        "KRESGE LIBRARY",
        "PHYSICAL SCIENCES",
        ["BASIC (Computer program language)", "Computer programming", "Dartmouth College"],
        ["Standard Dartmouth College text for Mathematics 1 & Computing."],
        extra_holdings=[Holding("BAKER LIBRARY", "RESERVE DESK", "QA76.73.B3 K45 1980", "2-HR RESERVE")],
    ),
    _rec(
        "NhD-0003",
        "Bull, Gordon M.",
        "The Dartmouth Time-Sharing System",
        "Chichester, Eng. : Ellis Horwood ; New York : Halsted Press, 1980.",
        1980,
        "240 p. : ill. ; 24 cm.",
        "QA76.53 .B84",
        "KRESGE LIBRARY",
        "COMPUTER SCIENCE",
        ["Dartmouth Time-Sharing System", "Time-sharing computer systems", "SIMON (Monitor)", "SBASIC"],
        ["Comprehensive architectural study of DTSS on the Honeywell 66/DPS at Kiewit."],
        extra_holdings=[Holding("BAKER LIBRARY", "MAIN STACKS", "QA76.53 .B84", "AVAILABLE")],
    ),
    _rec(
        "NhD-0004",
        "Kemeny, John G.",
        "Man and the computer",
        "New York : Scribner, 1972.",
        1972,
        "viii, 151 p. ; 24 cm.",
        "QA76.5 .K38",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Computers and civilization", "Time-sharing computer systems", "Artificial intelligence", "Libraries -- Automation"],
        ["Based on the Man and Nature Lectures at the American Museum of Natural History; envisions national automated library networks."],
    ),
    _rec(
        "NhD-0005",
        "Kemeny, John G., J. Laurie Snell, and Gerald L. Thompson",
        "Introduction to finite mathematics",
        "Englewood Cliffs, N.J. : Prentice-Hall, 1974. (3rd ed.)",
        1974,
        "xi, 484 p. : ill. ; 24 cm.",
        "QA39.2 .K46 1974",
        "KRESGE LIBRARY",
        "MATHEMATICS",
        ["Mathematics", "Matrices", "Markov processes", "Probability", "Linear programming"],
        ["Landmark Dartmouth Mathematics Department textbook."],
    ),
    _rec(
        "NhD-0006",
        "Garland, Stephen J.",
        "Dartmouth ALGOL compiler notes",
        "Hanover, N.H. : Dartmouth College Computation Center, 1965.",
        1965,
        "42 leaves ; 28 cm.",
        "QA76.73.A24 G37",
        "BAKER SPECIAL COLL.",
        "D.C. HISTORY",
        ["ALGOL (Computer program language)", "Compilers (Computer programs)", "GE-235", "Dartmouth Time-Sharing System"],
        ["Documents the 1964/1965 Dartmouth ALGOL 60 compiler for the GE-265."],
    ),
    _rec(
        "NhD-0007",
        "Mather, David and R. Hart",
        "A user's guide to the DTSS program library (TM 010)",
        "Hanover, N.H. : Kiewit Computation Center, Dartmouth College, 1972.",
        1972,
        "68 p. ; 28 cm.",
        "QA76.53 .M38",
        "KRESGE LIBRARY",
        "REFERENCE",
        ["Dartmouth Time-Sharing System", "Computer programs -- Catalogs", "Kiewit Computation Center"],
        ["Technical Memorandum TM 010 describing ***, SUBLIBS***, LIBINDEX***, MATHLIB***, STATLIB***, and IMPRESS."],
    ),
    _rec(
        "NhD-0008",
        "Fayen, Emily Gallup",
        "The online catalog: improving public access to library materials",
        "White Plains, N.Y. : Knowledge Industry Publications, 1982.",
        1982,
        "148 p. : ill. ; 24 cm.",
        "Z699 .F38 1982",
        "BAKER LIBRARY",
        "REFERENCE",
        ["Online bibliographic searching", "Dartmouth College Library", "BRS (Information retrieval system)", "Catalogs, On-line"],
        ["Documents Dartmouth Baker Library's pioneering 1979-1982 BRS online catalog pilot."],
    ),
    # --- Computing, Math & Cybernetics Classics ---
    _rec(
        "NhD-0009",
        "Knuth, Donald Ervin",
        "The art of computer programming. Vol. 1: Fundamental algorithms",
        "Reading, Mass. : Addison-Wesley, 1973. (2nd ed.)",
        1973,
        "xxii, 634 p. : ill. ; 25 cm.",
        "QA76.6 .K64 v.1",
        "KRESGE LIBRARY",
        "COMPUTER SCIENCE",
        ["Computer programming", "Algorithms", "Data structures"],
        ["Volumes 1-3 held in Kresge Physical Sciences Library."],
    ),
    _rec(
        "NhD-0010",
        "Knuth, Donald Ervin",
        "The art of computer programming. Vol. 3: Sorting and searching",
        "Reading, Mass. : Addison-Wesley, 1973.",
        1973,
        "xi, 722 p. : ill. ; 25 cm.",
        "QA76.6 .K64 v.3",
        "KRESGE LIBRARY",
        "COMPUTER SCIENCE",
        ["Sorting (Electronic computers)", "Searching, Bibliographical", "Algorithms"],
    ),
    _rec(
        "NhD-0011",
        "Weizenbaum, Joseph",
        "Computer power and human reason: from judgment to calculation",
        "San Francisco : W. H. Freeman, 1976.",
        1976,
        "xii, 300 p. : ill. ; 24 cm.",
        "QA76.9.C66 W44",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Computers and civilization", "Artificial intelligence", "ELIZA (Computer program)", "Ethics"],
        ["Reflections by the creator of ELIZA / DOCTOR."],
    ),
    _rec(
        "NhD-0012",
        "Hofstadter, Douglas R.",
        "Godel, Escher, Bach: an eternal golden braid",
        "New York : Basic Books, 1979.",
        1979,
        "xxi, 777 p. : ill. ; 24 cm.",
        "QA9.8 .H63",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Metamathematics", "Artificial intelligence", "Symmetry", "Bach, Johann Sebastian", "Escher, M. C."],
        ["Pulitzer Prize for General Nonfiction, 1980."],
        status="CHECKED OUT (DUE 11/14/81)",
    ),
    _rec(
        "NhD-0013",
        "Brooks, Frederick P., Jr.",
        "The mythical man-month: essays on software engineering",
        "Reading, Mass. : Addison-Wesley, 1975.",
        1975,
        "xi, 195 p. : ill. ; 24 cm.",
        "QA76.6 .B75",
        "FELDBERG LIBRARY",
        "ENGINEERING",
        ["Software engineering", "Computer programming management", "IBM 360 (Computer)"],
    ),
    _rec(
        "NhD-0014",
        "Kernighan, Brian W. and Dennis M. Ritchie",
        "The C programming language",
        "Englewood Cliffs, N.J. : Prentice-Hall, 1978.",
        1978,
        "x, 228 p. ; 24 cm.",
        "QA76.73.C15 K47",
        "KRESGE LIBRARY",
        "COMPUTER SCIENCE",
        ["C (Computer program language)", "UNIX (Computer operating system)"],
    ),
    _rec(
        "NhD-0015",
        "Ahl, David H., ed.",
        "BASIC computer games: microcomputer edition",
        "Morristown, N.J. : Creative Computing Press, 1978.",
        1978,
        "xvi, 185 p. : ill. ; 28 cm.",
        "GV1469.2 .B37 1978",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Computer games", "BASIC (Computer program language)", "Star Trek", "Hamurabi", "Wumpus"],
        ["Includes many classics originally circulated on Dartmouth DTSS."],
    ),
    _rec(
        "NhD-0016",
        "Shannon, Claude Elwood and Warren Weaver",
        "The mathematical theory of communication",
        "Urbana : University of Illinois Press, 1949.",
        1949,
        "117 p. : diagrs. ; 24 cm.",
        "TK5101 .S45",
        "FELDBERG LIBRARY",
        "ENGINEERING",
        ["Information theory", "Telecommunication", "Mathematics"],
    ),
    _rec(
        "NhD-0017",
        "Wiener, Norbert",
        "Cybernetics; or, Control and communication in the animal and the machine",
        "Cambridge, Mass. : M.I.T. Press, 1961. (2nd ed.)",
        1961,
        "xvi, 212 p. : diagrs. ; 24 cm.",
        "Q310 .W5 1961",
        "KRESGE LIBRARY",
        "PHYSICAL SCIENCES",
        ["Cybernetics", "Feedback control systems", "Information theory"],
    ),
    _rec(
        "NhD-0018",
        "Naur, Peter, ed.",
        "Revised report on the algorithmic language ALGOL 60",
        "Copenhagen : Regnecentralen ; New York : ACM, 1963.",
        1963,
        "43 p. ; 25 cm.",
        "QA76.73.A24 R48",
        "KRESGE LIBRARY",
        "COMPUTER SCIENCE",
        ["ALGOL (Computer program language)", "Programming languages (Electronic computers)"],
    ),
    # --- Dartmouth Systems Dynamics, Economics & Tuck ---
    _rec(
        "NhD-0019",
        "Meadows, Donella H., Dennis L. Meadows, Jorgen Randers, and William W. Behrens III",
        "The limits to growth: a report for the Club of Rome's project on the predicament of mankind",
        "New York : Universe Books, 1972.",
        1972,
        "205 p. : ill. ; 21 cm.",
        "HC59 .L54",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Economic history -- 1945-", "Economic development -- Mathematical models", "Population", "World dynamics", "System dynamics"],
        ["Dennis and Donella Meadows joined Dartmouth's Thayer School & Resource Policy Center; WORLD3 ran on DTSS."],
        extra_holdings=[Holding("FELDBERG LIBRARY", "BUSINESS & ENG.", "HC59 .L54", "AVAILABLE")],
    ),
    _rec(
        "NhD-0020",
        "Samuelson, Paul A.",
        "Economics",
        "New York : McGraw-Hill, 1976. (10th ed.)",
        1976,
        "xxvii, 917 p. : ill. ; 25 cm.",
        "HB171.5 .S25 1976",
        "FELDBERG LIBRARY",
        "TUCK BUSINESS",
        ["Economics", "Macroeconomics", "Microeconomics"],
    ),
    _rec(
        "NhD-0021",
        "Drucker, Peter F.",
        "Management: tasks, responsibilities, practices",
        "New York : Harper & Row, 1974.",
        1974,
        "xvi, 839 p. ; 24 cm.",
        "HD31 .D773",
        "FELDBERG LIBRARY",
        "TUCK BUSINESS",
        ["Management", "Industrial organization", "Business administration"],
    ),
    # --- Dartmouth History, Hanover & Alumni Authors ---
    _rec(
        "NhD-0022",
        "Richardson, Leon Burr",
        "History of Dartmouth College",
        "Hanover, N.H. : Dartmouth College Publications, 1932.",
        1932,
        "2 v. (854 p.) ; 25 cm.",
        "LD1438 .R5",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Dartmouth College -- History", "Hanover (N.H.) -- History", "Higher education -- New Hampshire"],
        ["Standard two-volume history of Dartmouth College."],
        extra_holdings=[Holding("BAKER SPECIAL COLL.", "D.C. HISTORY", "LD1438 .R5", "AVAILABLE")],
    ),
    _rec(
        "NhD-0023",
        "Hill, Ralph Nading",
        "The college on the hill: a Dartmouth chronicle",
        "Hanover, N.H. : Dartmouth Publications, 1964.",
        1964,
        "357 p. : ill., ports. ; 29 cm.",
        "LD1438 .H5",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Dartmouth College -- History", "Dartmouth College -- Pictorial works"],
    ),
    _rec(
        "NhD-0024",
        "Wheelock, Eleazar",
        "A plain and faithful narrative of the original design, rise, progress and present state of the Indian Charity-School at Lebanon, in Connecticut",
        "Boston : Printed by Richard and Samuel Draper, 1763.",
        1763,
        "55 p. ; 20 cm.",
        "E97.6.M5 W54",
        "BAKER SPECIAL COLL.",
        "RARE BOOKS",
        ["Moor's Indian Charity School", "Dartmouth College -- History", "Wheelock, Eleazar, 1711-1779"],
        ["Library use only in Baker Special Collections (Treasure Room)."],
        status="SPECIAL COLL. (IN-LIBRARY USE)",
    ),
    _rec(
        "NhD-0025",
        "Webster, Daniel",
        "The works of Daniel Webster",
        "Boston : Little, Brown and Company, 1851.",
        1851,
        "6 v. : ports. ; 24 cm.",
        "E337.8 .W24",
        "BAKER SPECIAL COLL.",
        "D.C. HISTORY",
        ["United States -- Politics and government -- 1815-1861", "Dartmouth College v. Woodward", "Oratory"],
        ["Includes the 1818 Supreme Court argument in Trustees of Dartmouth College v. Woodward."],
    ),
    _rec(
        "NhD-0026",
        "Frost, Robert",
        "Complete poems of Robert Frost",
        "New York : Holt, Rinehart and Winston, 1949.",
        1949,
        "xxi, 666 p. : port. ; 22 cm.",
        "PS3511.R94 A17 1949",
        "SANBORN LIBRARY",
        "ENGLISH HOUSE",
        ["American poetry -- 20th century", "New England -- Poetry", "Frost, Robert, 1874-1963"],
        ["Robert Frost attended Dartmouth College (Class of 1896) and returned as Ticknor Fellow."],
        extra_holdings=[Holding("BAKER LIBRARY", "MAIN STACKS", "PS3511.R94 A17 1949", "AVAILABLE")],
    ),
    _rec(
        "NhD-0027",
        "Seuss, Dr. (Theodor Seuss Geisel)",
        "The cat in the hat",
        "New York : Random House, 1957.",
        1957,
        "61 p. : col. ill. ; 24 cm.",
        "PZ8.3.G276 Cat",
        "BAKER SPECIAL COLL.",
        "ALUMNI COLLECTION",
        ["Children's poetry, American", "Cats -- Juvenile fiction", "Geisel, Theodor Seuss, 1904-1991"],
        ["Author is Dartmouth Class of 1925 and former editor-in-chief of the Dartmouth Jack-O-Lantern."],
    ),
    # --- Physics, Astronomy, Biology & Medicine ---
    _rec(
        "NhD-0028",
        "Feynman, Richard P., Robert B. Leighton, and Matthew Sands",
        "The Feynman lectures on physics",
        "Reading, Mass. : Addison-Wesley, 1963-1965.",
        1963,
        "3 v. : ill. ; 29 cm.",
        "QC23 .F47",
        "KRESGE LIBRARY",
        "PHYSICAL SCIENCES",
        ["Physics", "Quantum mechanics", "Electromagnetism"],
    ),
    _rec(
        "NhD-0029",
        "Sagan, Carl",
        "Cosmos",
        "New York : Random House, 1980.",
        1980,
        "xvi, 365 p. : ill. (some col.) ; 26 cm.",
        "QB44.2 .S235",
        "KRESGE LIBRARY",
        "ASTRONOMY",
        ["Astronomy", "Cosmology", "Science -- History", "Life on other planets"],
        extra_holdings=[Holding("BAKER LIBRARY", "MAIN STACKS", "QB44.2 .S235", "AVAILABLE")],
    ),
    _rec(
        "NhD-0030",
        "Kuhn, Thomas S.",
        "The structure of scientific revolutions",
        "Chicago : University of Chicago Press, 1970. (2nd ed., enl.)",
        1970,
        "xii, 210 p. ; 23 cm.",
        "Q175 .K95 1970",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Science -- Philosophy", "Science -- History", "Paradigms (Social sciences)"],
    ),
    _rec(
        "NhD-0031",
        "Watson, James D.",
        "The double helix: a personal account of the discovery of the structure of DNA",
        "New York : Atheneum, 1968.",
        1968,
        "xvi, 226 p. : ill., ports. ; 22 cm.",
        "QH506 .W37",
        "DANA LIBRARY",
        "BIOMEDICAL",
        ["DNA", "Molecular biology -- History", "Genetics"],
    ),
    _rec(
        "NhD-0032",
        "Gray, Henry",
        "Anatomy of the human body",
        "Philadelphia : Lea & Febiger, 1973. (29th American ed.)",
        1973,
        "xviii, 1466 p. : ill. ; 27 cm.",
        "QM23.2 .G73 1973",
        "DANA LIBRARY",
        "REFERENCE",
        ["Human anatomy", "Medicine"],
    ),
    _rec(
        "NhD-0033",
        "Darwin, Charles",
        "On the origin of species by means of natural selection",
        "London : John Murray, 1859. (Facsimile ed., Cambridge, Mass. : Harvard Univ. Press, 1964)",
        1964,
        "xxvii, 502 p. ; 21 cm.",
        "QH365 .O2 1964",
        "DANA LIBRARY",
        "BIOMEDICAL",
        ["Evolution (Biology)", "Natural selection"],
        extra_holdings=[Holding("BAKER LIBRARY", "MAIN STACKS", "QH365 .O2 1964", "AVAILABLE")],
    ),
    # --- Literature, History, Art (Orozco!), Music ---
    _rec(
        "NhD-0034",
        "Orozco, Jose Clemente",
        "The Orozco frescoes at Dartmouth",
        "Hanover, N.H. : Dartmouth College Publications, 1934. (Rev. ed. 1962)",
        1962,
        "24 p. : ill. ; 28 cm.",
        "ND259.O7 D37",
        "SHERMAN ART LIB.",
        "ART STACKS",
        ["Orozco, Jose Clemente, 1883-1949", "Mural painting and decoration -- New Hampshire -- Hanover", "Baker Memorial Library"],
        ["Documents 'The Epic of American Civilization' painted in Baker Library Reserve Corridor (1932-1934)."],
        extra_holdings=[Holding("BAKER LIBRARY", "REFERENCE", "ND259.O7 D37", "AVAILABLE")],
    ),
    _rec(
        "NhD-0035",
        "Gombrich, E. H.",
        "The story of art",
        "London ; New York : Phaidon, 1972. (12th ed., enl. and redesigned)",
        1972,
        "vi, 498 p. : ill. (some col.) ; 25 cm.",
        "N5300 .G643 1972",
        "SHERMAN ART LIB.",
        "ART STACKS",
        ["Art -- History", "Painting", "Sculpture"],
    ),
    _rec(
        "NhD-0036",
        "Grout, Donald Jay",
        "A history of Western music",
        "New York : Norton, 1980. (3rd ed.)",
        1980,
        "xii, 849 p. : ill., music ; 25 cm.",
        "ML160 .G87 1980",
        "PADDOCK MUSIC",
        "HOPKINS CENTER",
        ["Music -- History and criticism", "Western music"],
    ),
    _rec(
        "NhD-0037",
        "Tolkien, J. R. R.",
        "The lord of the rings",
        "Boston : Houghton Mifflin, 1965. (2nd ed., 3 v.)",
        1965,
        "3 v. : maps ; 23 cm.",
        "PR6039.O32 L6 1965",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Fantasy fiction, English", "Middle Earth (Imaginary place)", "Adventure"],
        ["Frequently cited by Kiewit ADVENT*** and XCALIBER*** players."],
    ),
    _rec(
        "NhD-0038",
        "Malory, Thomas, Sir",
        "Le morte d'Arthur",
        "London : Oxford University Press, 1971. (Ed. Eugene Vinaver)",
        1971,
        "xv, 811 p. ; 22 cm.",
        "PR2041 .V5 1971",
        "SANBORN LIBRARY",
        "ENGLISH HOUSE",
        ["Arthurian romances", "Camelot", "Excalibur", "Knights and knighthood"],
    ),
    _rec(
        "NhD-0039",
        "Orwell, George",
        "Nineteen eighty-four: a novel",
        "New York : Harcourt, Brace, 1949.",
        1949,
        "314 p. ; 21 cm.",
        "PR6029.R8 N5 1949",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Totalitarianism -- Fiction", "Dystopias", "English fiction -- 20th century"],
    ),
    _rec(
        "NhD-0040",
        "Melville, Herman",
        "Moby-Dick; or, The whale",
        "New York : Norton, 1967. (Norton Critical Edition, ed. Hayford & Parker)",
        1967,
        "xix, 728 p. : ill. ; 21 cm.",
        "PS2384 .M6 1967",
        "SANBORN LIBRARY",
        "ENGLISH HOUSE",
        ["Whaling -- Fiction", "Sea stories", "American fiction -- 19th century"],
    ),
    _rec(
        "NhD-0041",
        "Shakespeare, William",
        "The Riverside Shakespeare",
        "Boston : Houghton Mifflin, 1974. (Ed. G. Blakemore Evans)",
        1974,
        "xvi, 1902 p. : ill. ; 26 cm.",
        "PR2754 .E9 1974",
        "SANBORN LIBRARY",
        "REFERENCE",
        ["English drama -- Early modern and Elizabethan, 1500-1600", "Shakespeare, William, 1564-1616"],
    ),
    _rec(
        "NhD-0042",
        "Tuchman, Barbara W.",
        "The guns of August",
        "New York : Macmillan, 1962.",
        1962,
        "xii, 511 p. : ill., maps ; 24 cm.",
        "D530 .T8",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["World War, 1914-1918 -- Campaigns -- Western Front", "Military history"],
    ),
    _rec(
        "NhD-0043",
        "Catton, Bruce",
        "The Civil War",
        "New York : American Heritage Press, 1971.",
        1971,
        "341 p. : ill., maps ; 22 cm.",
        "E468 .C29",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["United States -- History -- Civil War, 1861-1865"],
    ),
    _rec(
        "NhD-0044",
        "Parkman, Francis",
        "The Oregon Trail: sketches of prairie and Rocky-Mountain life",
        "Madison : University of Wisconsin Press, 1969. (Ed. E. N. Feltskog)",
        1969,
        "lxxv, 758 p. : ill. ; 24 cm.",
        "F592 .P284 1969",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Oregon National Historic Trail", "West (U.S.) -- Description and travel", "Frontier and pioneer life"],
    ),
    _rec(
        "NhD-0045",
        "Dartmouth College. Office of the Registrar",
        "Dartmouth College bulletin: Organization, regulations and courses, 1980-1981",
        "Hanover, N.H. : Dartmouth College, 1980.",
        1980,
        "412 p. ; 23 cm.",
        "LD1427 .D37 1980/81",
        "BAKER LIBRARY",
        "REFERENCE",
        ["Dartmouth College -- Curricula", "Dartmouth College -- Catalogs", "Hanover (N.H.)"],
        ["Official course catalog for the 1980-1981 academic year (ORC)."],
    ),
    # --- Bregman Electronic Music Studio, Digital Synthesis & XPL/DXPL ---
    _rec(
        "NhD-0046",
        "Appleton, Jon H., and Ronald C. Perera, eds.",
        "The development and practice of electronic music",
        "Englewood Cliffs, N.J. : Prentice-Hall, 1975.",
        1975,
        "ix, 384 p. : ill. ; 24 cm.",
        "ML1092 .A66",
        "PADDOCK MUSIC",
        "HOPKINS CENTER",
        ["Electronic music -- History and criticism", "Musical instruments, Electronic", "Computer music"],
        ["Edited by Jon Appleton, Director of the Bregman Electronic Music Studio at Dartmouth."],
    ),
    _rec(
        "NhD-0047",
        "Appleton, Jon H., Lars-Gunnar Bodin, Russell Pinkston, and William Brunson",
        "The Dartmouth Digital Synthesizer [sound recording]",
        "New York : Folkways Records, 1976. (FTS 33442)",
        1976,
        "1 sound disc : 33 1/3 rpm, stereo. ; 12 in.",
        "M1473 .D37",
        "PADDOCK MUSIC",
        "LISTENING ROOM",
        ["Electronic music", "Computer music", "Dartmouth Digital Synthesizer"],
        ["Includes 'Georganna's Farewell' (Appleton), 'Bilder' (Bodin), 'Emergence' (Pinkston), and 'Tapestry I' (Brunson)."],
    ),
    _rec(
        "NhD-0048",
        "Appleton, Jon H.",
        "Music for Synclavier and other digital systems [sound recording]",
        "New York : Folkways Records, 1978. (FTS 33445)",
        1978,
        "1 sound disc : 33 1/3 rpm, stereo. ; 12 in.",
        "M1473 .A66",
        "PADDOCK MUSIC",
        "LISTENING ROOM",
        ["Electronic music", "Synclavier music", "Computer music"],
        ["Includes 'The Sydsing Camklang' (1976), honoring Sydney Alonso, Cameron Jones, SING, and KLANG."],
    ),
    _rec(
        "NhD-0049",
        "Alonso, Sydney A., Jon H. Appleton, and Cameron W. Jones",
        "A special purpose digital system for the instruction, composition and performance of music",
        "Hanover, N.H. : Thayer School of Engineering / Bregman Studio, 1976.",
        1976,
        "18 p. : ill. ; 28 cm.",
        "ML1092 .A46",
        "FELDBERG LIBRARY",
        "ENGINEERING STACKS",
        ["Computer music", "Digital synthesizers", "Dartmouth Digital Synthesizer", "Computer-assisted instruction"],
        ["Technical paper describing the Dartmouth Digital Synthesizer and Sloan Foundation CAI music system."],
        extra_holdings=[Holding("PADDOCK MUSIC", "HOPKINS CENTER", "ML1092 .A46", "AVAILABLE")],
    ),
    _rec(
        "NhD-0050",
        "McKeeman, William M., James J. Horning, and David B. Wortman",
        "A compiler generator",
        "Englewood Cliffs, N.J. : Prentice-Hall, 1970.",
        1970,
        "xi, 527 p. : ill. ; 25 cm.",
        "QA76.5 .M1874",
        "KRESGE LIBRARY",
        "MATHEMATICS STACKS",
        ["Compiling (Electronic computers)", "XPL (Computer program language)"],
        ["Defines the XPL systems programming language and translator writing system used as the basis for DTSS DXPL."],
    ),
    _rec(
        "NhD-0051",
        "New England Digital Corporation",
        "Scientific XPL for New England Digital Corporation's ABLE series computers",
        "Norwich, Vt. : New England Digital Corp., 1978.",
        1978,
        "1 v. (loose-leaf) : ill. ; 29 cm.",
        "QA76.73 .X65 N48",
        "FELDBERG LIBRARY",
        "ENGINEERING STACKS",
        ["XPL (Computer program language)", "ABLE (Computer)", "Synclavier", "Real-time programming"],
        ["Reference manual for Scientific XPL on the 16-bit ABLE minicomputer and Synclavier / NEDCo systems."],
    ),
    # --- Dartmouth Physics, Astronomy, Chemistry & Mathematics (Kresge Library) ---
    _rec(
        "NhD-0052",
        "Wegner, Gary A.",
        "New gravitational redshift for the white dwarf o2 Eri B",
        "New York : American Institute of Physics, 1980. (The Astronomical Journal, v. 85, no. 9, pp. 1255-1261)",
        1980,
        "p. 1255-1261 : ill. ; 28 cm.",
        "QB843.W5 W44",
        "KRESGE LIBRARY",
        "ASTRONOMY",
        ["White dwarfs", "Red shift", "Astronomical spectroscopy"],
        ["Observational measurement of the gravitational redshift of 40 Eridani B (o2 Eri B)."],
    ),
    _rec(
        "NhD-0053",
        "Wegner, Gary A.",
        "Ultraviolet spectrum synthesis of the helium white dwarf Ross 640",
        "Chicago : University of Chicago Press, 1981. (The Astrophysical Journal, v. 245, pp. L27-L30)",
        1981,
        "p. L27-L30 : ill. ; 28 cm.",
        "QB843.W5 W45",
        "KRESGE LIBRARY",
        "ASTRONOMY",
        ["White dwarfs", "Ultraviolet spectroscopy", "Stellar atmospheres"],
        ["IUE ultraviolet spectrum synthesis of Ross 640."],
    ),
    _rec(
        "NhD-0054",
        "Spencer, Thomas A., M. C. R. Kendall, and I. D. Reingold",
        "Amine catalysis of elimination of hydrogen chloride from 9-fluorenylmethyl chloride",
        "Washington, D.C. : American Chemical Society, 1972. (J. Am. Chem. Soc., v. 94, no. 2, pp. 512-518)",
        1972,
        "p. 512-518 : ill. ; 28 cm.",
        "QD305.A8 S64",
        "KRESGE LIBRARY",
        "CHEMISTRY",
        ["Organic chemistry", "Reaction mechanisms", "Catalysis", "Amines"],
        ["Dartmouth College Department of Chemistry study of amine-catalyzed elimination kinetics."],
    ),
    _rec(
        "NhD-0055",
        "Hupe, D. J., M. C. R. Kendall, G. T. Sinner, and Thomas A. Spencer",
        "Amine catalysis of beta-ketol dehydration. I. Catalysis by aqueous solutions of tertiary amines",
        "Washington, D.C. : American Chemical Society, 1973. (J. Am. Chem. Soc., v. 95, no. 7, pp. 2260-2270)",
        1973,
        "p. 2260-2270 : ill. ; 28 cm.",
        "QD505 .H86",
        "KRESGE LIBRARY",
        "CHEMISTRY",
        ["Chemical kinetics", "Catalysis", "Organic chemistry", "Amines"],
        ["Dartmouth College Chemistry kinetic investigation of tertiary amine catalysis."],
    ),
    _rec(
        "NhD-0056",
        "Ditchfield, Robert, W. J. Hehre, and J. A. Pople",
        "Self-consistent molecular-orbital methods. IX. An extended Gaussian-type basis for molecular-orbital studies of organic molecules",
        "New York : American Institute of Physics, 1971. (J. Chem. Phys., v. 54, pp. 724-728)",
        1971,
        "p. 724-728 : ill. ; 28 cm.",
        "QD461 .D58",
        "KRESGE LIBRARY",
        "CHEMISTRY",
        ["Molecular orbitals", "Quantum chemistry", "Gaussian basis sets"],
        ["Introduces the 4-31G split-valence Gaussian basis set for computational organic chemistry."],
    ),
    _rec(
        "NhD-0057",
        "Ditchfield, Robert",
        "Self-consistent perturbation theory of diamagnetism. I. A gauge-invariant LCAO method for N.M.R. chemical shifts",
        "London : Taylor & Francis, 1974. (Molecular Physics, v. 27, no. 4, pp. 789-807)",
        1974,
        "p. 789-807 : ill. ; 25 cm.",
        "QD96.N8 D58",
        "KRESGE LIBRARY",
        "CHEMISTRY",
        ["Nuclear magnetic resonance spectroscopy", "Quantum chemistry", "Gauge-invariant atomic orbitals"],
        ["Foundational GIAO ab initio method for NMR chemical shifts by Dartmouth chemist Robert Ditchfield."],
    ),
    _rec(
        "NhD-0058",
        "Merrill, John R.",
        "Using computers in physics",
        "Boston : Houghton Mifflin, 1976.",
        1976,
        "xi, 258 p. : ill. ; 24 cm.",
        "QC20.8 .M47",
        "KRESGE LIBRARY",
        "PHYSICAL SCIENCES",
        ["Physics -- Data processing", "Physics -- Computer-assisted instruction", "Dartmouth Time-Sharing System"],
        ["Based on Dartmouth Physics & Project COEXIST DTSS BASIC curriculum."],
    ),
    _rec(
        "NhD-0059",
        "Huggins, Elisha R.",
        "Physics 1",
        "New York : W. A. Benjamin, 1968.",
        1968,
        "xvi, 624 p. : ill. ; 25 cm.",
        "QC21 .H83",
        "KRESGE LIBRARY",
        "PHYSICAL SCIENCES",
        ["Physics", "Mechanics", "Relativity (Physics)"],
        ["Dartmouth introductory physics textbook integrating early computational methods."],
    ),
    _rec(
        "NhD-0060",
        "Luehrmann, Arthur W., Jr., and Donald L. Kreider",
        "Project COEXIST: Computer-oriented experiment in introductory science teaching",
        "Hanover, N.H. : Dartmouth College, 1971.",
        1971,
        "96 p. : ill. ; 28 cm.",
        "QC30 .L84",
        "KRESGE LIBRARY",
        "PHYSICAL SCIENCES",
        ["Science -- Study and teaching", "Computer-assisted instruction", "Dartmouth Time-Sharing System"],
        ["NSF-funded Dartmouth curriculum integrating DTSS and BASIC into physics and mathematics."],
    ),
    _rec(
        "NhD-0061",
        "Kemeny, John G., and J. Laurie Snell",
        "Finite Markov chains",
        "New York : Springer-Verlag, 1976. (Undergraduate Texts in Mathematics)",
        1976,
        "ix, 210 p. ; 24 cm.",
        "QA274.7 .K45 1976",
        "KRESGE LIBRARY",
        "MATHEMATICS STACKS",
        ["Markov processes", "Probability", "Mathematics"],
        ["Classic Dartmouth Mathematics text including the Land of Oz weather transition matrix."],
    ),
    _rec(
        "NhD-0062",
        "Kreider, Donald L., Robert G. Kuller, Donald R. Ostberg, and Fred W. Perkins",
        "An introduction to linear analysis",
        "Reading, Mass. : Addison-Wesley, 1966.",
        1966,
        "xvii, 773 p. : ill. ; 24 cm.",
        "QA401 .K74",
        "KRESGE LIBRARY",
        "MATHEMATICS STACKS",
        ["Mathematical analysis", "Differential equations", "Linear operators"],
        ["Dartmouth Mathematics textbook covering differential equations and linear operators."],
    ),
    # --- Thayer Engineering, Social Sciences, Biology, Earth Sciences & Humanities ---
    _rec(
        "NhD-0063",
        "Tribus, Myron",
        "Rational descriptions, decisions and designs",
        "New York : Pergamon Press, 1969.",
        1969,
        "xix, 478 p. : ill. ; 24 cm.",
        "TA174 .T74",
        "FELDBERG LIBRARY",
        "ENGINEERING STACKS",
        ["Engineering design", "Statistical decision", "Information theory"],
        ["By Dean Myron Tribus of Dartmouth's Thayer School of Engineering."],
    ),
    _rec(
        "NhD-0064",
        "Wallis, Graham B.",
        "One-dimensional two-phase flow",
        "New York : McGraw-Hill, 1969.",
        1969,
        "xxi, 408 p. : ill. ; 24 cm.",
        "QA922 .W3",
        "FELDBERG LIBRARY",
        "ENGINEERING STACKS",
        ["Two-phase flow", "Fluid dynamics"],
        ["Foundational fluid mechanics monograph by Thayer School professor Graham B. Wallis."],
    ),
    _rec(
        "NhD-0065",
        "Meyers, Edmund D., Jr.",
        "Time-sharing computation in the social sciences",
        "Englewood Cliffs, N.J. : Prentice-Hall, 1973.",
        1973,
        "xiv, 409 p. : ill. ; 24 cm.",
        "H61 .M494",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Social sciences -- Data processing", "Time-sharing computer systems", "Project IMPRESS"],
        ["Describes Project IMPRESS and interactive social-science survey analysis on DTSS."],
    ),
    _rec(
        "NhD-0066",
        "Likens, Gene E., F. Herbert Bormann, Robert S. Pierce, John S. Eaton, and Noye M. Johnson",
        "Biogeochemistry of a forested ecosystem",
        "New York : Springer-Verlag, 1977.",
        1977,
        "xii, 146 p. : ill. ; 24 cm.",
        "QH105.N4 B56",
        "DANA LIBRARY",
        "BIOMEDICAL STACKS",
        ["Forest ecology -- New Hampshire -- Hubbard Brook", "Biogeochemistry"],
        ["Landmark Hubbard Brook Ecosystem Study co-authored by Dartmouth researchers Bormann and Johnson."],
    ),
    _rec(
        "NhD-0067",
        "Stoiber, Richard E., and Stearns A. Morse",
        "Microscopic identification of crystals",
        "New York : Ronald Press, 1972.",
        1972,
        "vii, 278 p. : ill. ; 24 cm.",
        "QD941 .S77",
        "KRESGE LIBRARY",
        "EARTH SCIENCES",
        ["Crystal optics", "Mineralogy, Determinative"],
        ["Classic optical mineralogy textbook co-authored by Dartmouth geologist Richard E. Stoiber."],
    ),
    _rec(
        "NhD-0068",
        "Baird, John C., and Elliot Noma",
        "Fundamentals of scaling and psychophysics",
        "New York : Wiley, 1978.",
        1978,
        "x, 287 p. : ill. ; 24 cm.",
        "BF237 .B29",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Psychophysics", "Scaling (Social sciences)", "Psychology -- Mathematical models"],
        ["By Dartmouth Psychology professor John C. Baird."],
    ),
    _rec(
        "NhD-0069",
        "Waite, Stephen V. F., ed.",
        "Calculi: newsletter of the Department of Classics, Dartmouth College",
        "Hanover, N.H. : Dartmouth College, Dept. of Classics, 1967-1979.",
        1979,
        "1 v. ; 28 cm.",
        "PA74 .C3",
        "BAKER SPECIAL COLL.",
        "D.C. HISTORY",
        ["Classical philology -- Data processing", "Humanities computing", "Dartmouth Time-Sharing System"],
        ["Pioneering humanities computing newsletter edited on DTSS by Stephen V. F. Waite."],
    ),
    _rec(
        "NhD-0070",
        "Rassias, John A., and Jacqueline de La Chapelle-Skubly",
        "Le Français: départ-arrivée",
        "New York : Harper & Row, 1980.",
        1980,
        "xxi, 586 p. : ill. ; 24 cm.",
        "PC2112 .R34",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["French language -- Grammar", "Rassias method"],
        ["Textbook embodying Dartmouth professor John Rassias's intensive language-instruction method."],
    ),
    _rec(
        "NhD-0071",
        "Gert, Bernard",
        "The moral rules: a new rational foundation for morality",
        "New York : Harper & Row, 1970.",
        1970,
        "x, 215 p. ; 22 cm.",
        "BJ1012 .G45",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Ethics", "Philosophy"],
        ["Foundational moral philosophy work by Dartmouth professor Bernard Gert."],
    ),
    _rec(
        "NhD-0072",
        "Huke, Robert E.",
        "Shadows on the land: an economic geography of the Philippines",
        "Manila : Bookmark, 1963.",
        1963,
        "xi, 428 p. : ill., maps ; 24 cm.",
        "HC455 .H8",
        "BAKER LIBRARY",
        "MAIN STACKS",
        ["Philippines -- Economic conditions", "Economic geography"],
        ["By Dartmouth Geography professor Robert E. Huke ('48)."],
    ),
]


# ----------------------------------------------------------------------
# Live Dartmouth College Library Alma SRU Bridge (01DCL_INST)
# ----------------------------------------------------------------------

def _extract_year(text: str) -> int:
    m = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", text or "")
    return int(m.group(1)) if m else 0


def _era_library_name(code: str, full_name: str, era_cap: Optional[int]) -> str:
    """Format Alma holding library name cleanly for a 1981 DTSS terminal."""
    c = (code or "").upper().strip()
    fn = (full_name or "").strip()
    if era_cap and era_cap <= 1985:
        mapping = {
            "BAKER": "BAKER LIBRARY",
            "RAUNER": "BAKER SPECIAL COLL.",
            "KRESGE": "KRESGE LIBRARY",
            "FELDBERG": "FELDBERG LIBRARY",
            "DANA": "DANA LIBRARY",
            "SHERMAN": "SHERMAN ART LIB.",
            "PADDOCK": "PADDOCK MUSIC",
            "SANBORN": "SANBORN LIBRARY",
            "STORAGE": "BAKER ANNEX",
        }
        if c in mapping:
            return mapping[c]
    if fn:
        return fn.upper()
    return c or "BAKER LIBRARY"


def parse_marcxml_records(
    xml_bytes: bytes,
    *,
    era_cap: Optional[int] = 1982,
    source_label: str = "LIVE DARTMOUTH SRU (NhD)",
) -> Tuple[int, List[CatalogRecord]]:
    """Parse an Alma/LOC SRU MARCXML searchRetrieveResponse into CatalogRecords."""
    root = ET.fromstring(xml_bytes)
    total_text = root.findtext(".//srw:numberOfRecords", default="0", namespaces=SRU_NS)
    try:
        total = int(total_text.strip())
    except ValueError:
        total = 0

    records: List[CatalogRecord] = []
    for rec_el in root.findall(".//m:record", SRU_NS):
        rec_id = (rec_el.findtext("m:controlfield[@tag='001']", default="", namespaces=SRU_NS) or "").strip()
        cf008 = (rec_el.findtext("m:controlfield[@tag='008']", default="", namespaces=SRU_NS) or "")

        author_parts: List[str] = []
        title_parts: List[str] = []
        imprint_parts: List[str] = []
        collation_parts: List[str] = []
        subjects: List[str] = []
        notes: List[str] = []
        holdings: List[Holding] = []
        call_no = ""
        marc_fields: List[Tuple[str, str]] = []

        if rec_id:
            marc_fields.append(("001", rec_id))

        for df in rec_el.findall("m:datafield", SRU_NS):
            tag = df.attrib.get("tag", "")
            submap: List[Tuple[str, str]] = [
                (sf.attrib.get("code", ""), (sf.text or "").strip())
                for sf in df.findall("m:subfield", SRU_NS)
                if (sf.text or "").strip()
            ]
            if not submap:
                continue

            if tag in ("050", "090", "100", "110", "245", "260", "264", "300", "500", "520", "600", "610", "650", "651", "700", "AVA"):
                marc_str = " ".join(f"${c} {v}" for c, v in submap if c != "0")
                if marc_str:
                    marc_fields.append((tag, marc_str))

            if tag in ("050", "090") and not call_no:
                cn = " ".join(v for c, v in submap if c in ("a", "b")).strip()
                if cn:
                    call_no = cn
            elif tag in ("100", "110") and not author_parts:
                author_parts.append(" ".join(v for c, v in submap if c in ("a", "b", "c", "d")).rstrip(", "))
            elif tag == "245" and not title_parts:
                title_parts.append(" ".join(v for c, v in submap if c in ("a", "b", "c", "k", "f")).strip())
            elif tag in ("260", "264") and not imprint_parts:
                imprint_parts.append(" ".join(v for c, v in submap if c in ("a", "b", "c")).strip())
            elif tag == "300" and not collation_parts:
                collation_parts.append(" ".join(v for c, v in submap if c in ("a", "b", "c")).strip())
            elif tag in ("500", "520"):
                txt = " ".join(v for c, v in submap if c == "a").strip()
                if txt:
                    notes.append(txt)
            elif tag in ("600", "610", "650", "651"):
                subj = " -- ".join(v.rstrip(".") for c, v in submap if c in ("a", "b", "x", "y", "z", "v")).strip()
                if subj and subj not in subjects:
                    subjects.append(subj)
            elif tag == "AVA":
                sdict = {c: v for c, v in submap}
                lib_label = _era_library_name(sdict.get("b", ""), sdict.get("q", ""), era_cap)
                subloc = (sdict.get("c") or "STACKS").upper()
                h_cn = sdict.get("d", "") or call_no
                status = (sdict.get("e") or "AVAILABLE").upper()
                holdings.append(Holding(lib_label, subloc, h_cn, status))
                if not call_no and h_cn:
                    call_no = h_cn

        imprint = imprint_parts[0] if imprint_parts else ""
        year = _extract_year(imprint)
        if not year and len(cf008) >= 11:
            year = _extract_year(cf008[7:11])
        if era_cap is not None and year and year > era_cap:
            continue

        title = title_parts[0] if title_parts else "(UNTITLED RECORD)"
        author = author_parts[0] if author_parts else ""
        if not holdings:
            holdings.append(Holding("BAKER LIBRARY", "MAIN STACKS", call_no or "UNCLASSED", "ON FILE"))

        records.append(
            CatalogRecord(
                rec_id=rec_id or f"NhD-LIVE-{len(records) + 1}",
                author=author,
                title=title,
                imprint=imprint,
                year=year,
                collation=collation_parts[0] if collation_parts else "",
                call_number=call_no,
                holdings=holdings,
                subjects=subjects,
                notes=notes,
                source=source_label,
                marc_fields=marc_fields,
            )
        )

    return total, records


def build_dartmouth_cql(field_name: str, query_text: str, era_cap: Optional[int] = 1982) -> str:
    """Convert a BRS/Dartmouth search query into Alma SRU CQL."""
    cleaned = query_text.replace("$", "*").replace('"', "").strip()
    idx_map = {
        "AUTHOR": "alma.creator",
        "AU": "alma.creator",
        "TITLE": "alma.title",
        "TI": "alma.title",
        "SUBJECT": "alma.subjects",
        "SU": "alma.subjects",
        "DE": "alma.subjects",
        "CALL": "alma.permanent_call_number",
        "CN": "alma.permanent_call_number",
    }
    index = idx_map.get(field_name.upper(), "alma.all_for_ui")

    # Preserve simple Boolean clauses while scoping each term to the chosen index
    parts = re.split(r"\b(AND|OR|NOT)\b", cleaned, flags=re.IGNORECASE)
    cql_parts: List[str] = []
    for part in parts:
        p = part.strip()
        if not p:
            continue
        up = p.upper()
        if up in ("AND", "OR", "NOT"):
            cql_parts.append(up.lower())
        else:
            # Handle inline BRS paragraph suffix like KEMENY.AU. or BASIC.TI.
            m_brs = re.match(r"^(.+?)\.(AU|TI|DE|SU|CN)\.?$", p, flags=re.IGNORECASE)
            if m_brs:
                term = m_brs.group(1).strip()
                sub_idx = idx_map.get(m_brs.group(2).upper(), index)
                cql_parts.append(f'{sub_idx}="{term}"')
            else:
                cql_parts.append(f'{index}="{p}"')

    base = " ".join(cql_parts) if cql_parts else f'{index}="{cleaned}"'
    if era_cap is not None:
        return f"{base} and alma.main_pub_date<={era_cap}"
    return base


def query_dartmouth_sru(
    field_name: str,
    query_text: str,
    *,
    era_cap: Optional[int] = 1982,
    max_records: int = 15,
    timeout: float = 8.0,
) -> Tuple[int, List[CatalogRecord]]:
    """Query Dartmouth College Library's live public Alma SRU server."""
    cql = build_dartmouth_cql(field_name, query_text, era_cap=era_cap)
    params = urllib.parse.urlencode(
        {
            "version": "1.2",
            "operation": "searchRetrieve",
            "maximumRecords": str(max_records),
            "query": cql,
        }
    )
    url = f"{DARTMOUTH_SRU_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "DTSS-BakerCatalog/1981"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return parse_marcxml_records(raw, era_cap=era_cap, source_label="LIVE DARTMOUTH SRU (NhD)")


# ----------------------------------------------------------------------
# Offline BRS / Boolean / Truncation Query Evaluator
# ----------------------------------------------------------------------

def _term_matches(term: str, haystack: str) -> bool:
    t = term.lower().strip()
    if not t:
        return True
    if t.endswith("$") or t.endswith("*"):
        prefix = re.escape(t[:-1])
        return bool(re.search(r"\b" + prefix, haystack))
    if " " in t:
        return t in haystack
    return bool(re.search(r"\b" + re.escape(t) + r"\b", haystack))


def _record_field_text(rec: CatalogRecord, field_name: str) -> str:
    fn = field_name.upper()
    if fn in ("AUTHOR", "AU"):
        return rec.author.lower()
    if fn in ("TITLE", "TI"):
        return rec.title.lower()
    if fn in ("SUBJECT", "SU", "DE"):
        return " ".join(rec.subjects).lower()
    if fn in ("CALL", "CN"):
        return " ".join([rec.call_number, *(h.call_number for h in rec.holdings)]).lower()
    return " ".join(
        [
            rec.author,
            rec.title,
            rec.imprint,
            rec.call_number,
            " ".join(rec.subjects),
            " ".join(rec.notes),
            " ".join(h.library + " " + h.location for h in rec.holdings),
        ]
    ).lower()


def search_offline_catalog(
    field_name: str,
    query_text: str,
    *,
    era_cap: Optional[int] = 1982,
    sets: Optional[Dict[int, List[CatalogRecord]]] = None,
) -> List[CatalogRecord]:
    """Evaluate a BRS-style query (AND / OR / NOT, $ truncation, .TI./.AU., S1) locally."""
    universe = [r for r in OFFLINE_BAKER_CATALOG if era_cap is None or r.year <= era_cap]
    tokens = re.split(r"\b(AND|OR|NOT)\b", query_text.strip(), flags=re.IGNORECASE)

    def eval_atom(atom: str) -> List[CatalogRecord]:
        a = atom.strip().strip('"').strip("'")
        if not a:
            return []
        # Previous search set reference: S1 or #1
        m_set = re.match(r"^[S#](\d+)$", a, flags=re.IGNORECASE)
        if m_set and sets is not None:
            return list(sets.get(int(m_set.group(1)), []))
        # Inline BRS paragraph suffix: KEMENY.AU., BASIC.TI., COMPUTER$.DE.
        target_field = field_name
        m_brs = re.match(r"^(.+?)\.(AU|TI|DE|SU|CN)\.?$", a, flags=re.IGNORECASE)
        if m_brs:
            a = m_brs.group(1).strip()
            target_field = m_brs.group(2).upper()
        # Multi-word atom without explicit AND: require all words to match
        words = a.split()
        out: List[CatalogRecord] = []
        for rec in universe:
            hay = _record_field_text(rec, target_field)
            if all(_term_matches(w, hay) for w in words):
                out.append(rec)
        return out

    current: Optional[List[CatalogRecord]] = None
    op: Optional[str] = None
    for tok in tokens:
        t = tok.strip()
        if not t:
            continue
        up = t.upper()
        if up in ("AND", "OR", "NOT"):
            op = up
            continue
        matched = eval_atom(t)
        if current is None:
            current = matched
        elif op == "OR":
            seen = {r.rec_id for r in current}
            current = current + [r for r in matched if r.rec_id not in seen]
        elif op == "NOT":
            excl = {r.rec_id for r in matched}
            current = [r for r in current if r.rec_id not in excl]
        else:  # AND (default)
            keep = {r.rec_id for r in matched}
            current = [r for r in current if r.rec_id in keep]
        op = None

    return current or []


# ----------------------------------------------------------------------
# Interactive 1979-1982 BRS / Dartmouth Online Catalog Session
# ----------------------------------------------------------------------

class BakerCatalogSession:
    """Interactive BRS / Dartmouth College Library Online Catalog terminal session."""

    def __init__(
        self,
        term: Terminal,
        *,
        live_mode: bool = False,
        era_cap: Optional[int] = 1982,
        live_fetcher: Optional[Callable[..., Tuple[int, List[CatalogRecord]]]] = None,
    ) -> None:
        self.term = term
        self.live_mode = live_mode
        self.era_cap = era_cap
        self.live_fetcher = live_fetcher or query_dartmouth_sru
        self.sets: Dict[int, List[CatalogRecord]] = {}
        self.set_queries: Dict[int, str] = {}
        self.next_set: int = 1
        self.current_results: List[CatalogRecord] = []

    def run(self, initial_query: str = "") -> None:
        self._print_banner()
        if initial_query.strip():
            self._handle_command(initial_query.strip())

        from dtss.complete import make_baker_completer

        baker_completer = make_baker_completer()
        while True:
            mode_tag = "LIVE" if self.live_mode else "LOCAL"
            prompt = f"BRS/{mode_tag} ({self.next_set})-- "
            try:
                line = self.term.readline(prompt, completer=baker_completer)
            except DTSSInterrupt:
                self.term.writeln("STOP")
                break
            except EOFError:
                break
            cmd = line.strip()
            if not cmd:
                continue
            if not self._handle_command(cmd):
                break

        self.term.writeln("BRS/DARTMOUTH LIBRARY LINK CLOSED -- RETURNING TO SIMON.")

    def _print_banner(self) -> None:
        now = datetime.datetime.now().strftime("%H:%M")
        era_txt = f"HOLDINGS THROUGH {self.era_cap}" if self.era_cap else "ALL PUBLICATION YEARS"
        mode_txt = (
            "LIVE DARTMOUTH COLLEGE LIBRARY SRU (01DCL_INST)"
            if self.live_mode
            else f"OFFLINE BAKER 1981 ARCHIVE ({len(OFFLINE_BAKER_CATALOG)} CURATED VOLUMES)"
        )
        self.term.writeln("")
        self.term.writeln("======================================================================")
        self.term.writeln("  DARTMOUTH COLLEGE LIBRARY -- EXPERIMENTAL ONLINE CATALOG (1981)")
        self.term.writeln("  BAKER MEMORIAL LIBRARY  /  KIEWIT COMPUTATION CENTER  /  BRS PILOT")
        self.term.writeln("======================================================================")
        self.term.writeln(f"  CONNECTED AT {now}  |  ERA FILTER: {era_txt}")
        self.term.writeln(f"  DATA SOURCE: {mode_txt}")
        self.term.writeln("----------------------------------------------------------------------")
        self.term.writeln("  COMMANDS: FIND [AUTHOR|TITLE|SUBJECT|CALL] <QUERY>")
        self.term.writeln("            DISPLAY [SHORT|LONG|MARC] [N | N-M | ALL]")
        self.term.writeln("            BROWSE [BAKER|KRESGE|FELDBERG|DANA|SANBORN|SHERMAN|PADDOCK]")
        self.term.writeln("            HISTORY  |  LIVE ON/OFF  |  SET YEAR <YYYY|ALL>  |  HELP  |  BYE")
        self.term.writeln("  BRS TIPS: Use AND / OR / NOT, $ truncation (COMPUT$), S1 AND S2,")
        self.term.writeln("            or paragraph tags like KEMENY.AU. and BASIC.TI.")
        self.term.writeln("")

    def _handle_command(self, raw: str) -> bool:
        up = raw.upper().strip()
        parts = raw.split()
        verb = parts[0].upper()
        rest = raw[len(parts[0]) :].strip() if len(parts) > 1 else ""

        if verb in ("BYE", "QUIT", "EXIT", "STOP", "END", "OFF"):
            return False

        if verb in ("HELP", "?", "EXPLAIN"):
            self._cmd_help()
            return True

        if verb in ("HISTORY", "SETS"):
            self._cmd_history()
            return True

        if verb in ("LIVE", "ONLINE"):
            arg = rest.upper()
            if arg in ("OFF", "FALSE", "0"):
                self.live_mode = False
                self.term.writeln("DATA SOURCE SET TO OFFLINE BAKER 1981 ARCHIVE.")
            else:
                self.live_mode = True
                self.term.writeln(
                    "DATA SOURCE SET TO LIVE DARTMOUTH COLLEGE LIBRARY SRU (01DCL_INST)."
                )
            return True

        if verb == "OFFLINE":
            self.live_mode = False
            self.term.writeln("DATA SOURCE SET TO OFFLINE BAKER 1981 ARCHIVE.")
            return True

        if verb == "SET":
            self._cmd_set(rest)
            return True

        if verb in ("BROWSE", "BRANCH", "BRANCHES"):
            self._cmd_browse(rest)
            return True

        if verb in ("DISPLAY", "D", "PRINT", "SHOW", "TYPE"):
            self._cmd_display(rest)
            return True

        if verb.isdigit():
            self._cmd_display(f"LONG {verb}")
            return True

        if verb in ("FIND", "F", "SEARCH", "S"):
            self._cmd_find(rest)
            return True

        # Allow direct BRS-style queries (e.g. "KEMENY.AU." or "S1 AND S2")
        self._cmd_find(raw)
        return True

    def _cmd_help(self) -> None:
        self.term.writeln("")
        self.term.writeln("DARTMOUTH COLLEGE LIBRARY ONLINE CATALOG (BRS/DTSS PILOT) HELP")
        self.term.writeln("--------------------------------------------------------------")
        self.term.writeln("  FIND <query>             Free-text keyword search across all fields")
        self.term.writeln("  FIND AUTHOR <name>       Search author/creator index (or NAME.AU.)")
        self.term.writeln("  FIND TITLE <words>       Search title index (or WORDS.TI.)")
        self.term.writeln("  FIND SUBJECT <term>      Search subject headings (or TERM.DE.)")
        self.term.writeln("  FIND CALL <prefix>       Search LC call number (e.g. QA76)")
        self.term.writeln("  Boolean & Truncation:    AND, OR, NOT, $ suffix (e.g. COMPUT$)")
        self.term.writeln("  Combine Search Sets:     FIND S1 AND S2   (see HISTORY)")
        self.term.writeln("  DISPLAY [SHORT|LONG|MARC] [N | N-M | ALL]")
        self.term.writeln("                           Show matching records (or just type a #)")
        self.term.writeln("  BROWSE [library]         Browse Baker, Kresge, Feldberg, Dana,")
        self.term.writeln("                           Sanborn, Sherman, Paddock, Special")
        self.term.writeln("  LIVE ON / LIVE OFF       Toggle live Dartmouth Alma SRU (01DCL_INST)")
        self.term.writeln("  SET YEAR <YYYY | ALL>    Set publication year cutoff (default 1982)")
        self.term.writeln("  BYE                      Disconnect from BRS and return to SIMON")
        self.term.writeln("")

    def _cmd_history(self) -> None:
        if not self.sets:
            self.term.writeln("NO SEARCH SETS RECORDED IN THIS SESSION.")
            return
        self.term.writeln("")
        self.term.writeln("SET   HITS   QUERY")
        self.term.writeln("---   ----   -----")
        for sid in sorted(self.sets):
            self.term.writeln(f"S{sid:<4} {len(self.sets[sid]):<6} {self.set_queries[sid]}")
        self.term.writeln("")

    def _cmd_set(self, rest: str) -> None:
        parts = rest.upper().split()
        if len(parts) >= 2 and parts[0] == "LIVE":
            self.live_mode = parts[1] in ("ON", "TRUE", "1")
            state = "LIVE DARTMOUTH SRU (01DCL_INST)" if self.live_mode else "OFFLINE BAKER 1981 ARCHIVE"
            self.term.writeln(f"DATA SOURCE: {state}.")
            return
        if len(parts) >= 2 and parts[0] == "YEAR":
            if parts[1] in ("ALL", "NONE", "OFF"):
                self.era_cap = None
                self.term.writeln("PUBLICATION YEAR FILTER REMOVED (ALL YEARS).")
            elif parts[1].isdigit() and 1500 <= int(parts[1]) <= 2100:
                self.era_cap = int(parts[1])
                self.term.writeln(f"PUBLICATION YEAR CUTOFF SET TO <= {self.era_cap}.")
            else:
                self.term.writeln("USAGE: SET YEAR <YYYY | ALL>")
            return
        self.term.writeln("USAGE: SET LIVE ON|OFF   OR   SET YEAR <YYYY|ALL>")

    def _cmd_browse(self, rest: str) -> None:
        target = rest.upper().strip()
        universe = [r for r in OFFLINE_BAKER_CATALOG if self.era_cap is None or r.year <= self.era_cap]
        if not target:
            counts: Dict[str, int] = {}
            for rec in universe:
                lib = rec.primary_library()
                counts[lib] = counts.get(lib, 0) + 1
            self.term.writeln("")
            self.term.writeln("DARTMOUTH COLLEGE LIBRARY SYSTEM BRANCHES (LOCAL ARCHIVE):")
            for lib in sorted(counts):
                self.term.writeln(f"  {lib:<24} {counts[lib]:>3} VOLUMES")
            self.term.writeln("TYPE 'BROWSE BAKER' OR 'BROWSE KRESGE' TO LIST A BRANCH.")
            self.term.writeln("")
            return

        matches = [
            rec
            for rec in universe
            if any(target in h.library.upper() or target in h.location.upper() for h in rec.holdings)
        ]
        if not matches:
            self.term.writeln(f'NO LOCAL HOLDINGS MATCHING BRANCH "{target}".')
            return
        sid = self._store_set(f"BROWSE {target}", matches)
        self.term.writeln(f"RESULT SET S{sid}: {len(matches)} VOLUMES IN {target}.")
        self._display_short(matches, 1, min(len(matches), 12))

    def _cmd_find(self, rest: str) -> None:
        if not rest.strip():
            self.term.writeln("USAGE: FIND [AUTHOR|TITLE|SUBJECT|CALL] <QUERY>")
            return

        parts = rest.split(None, 1)
        first_up = parts[0].upper()
        field_name = "ANY"
        query_text = rest.strip()
        if first_up in ("AUTHOR", "AU", "TITLE", "TI", "SUBJECT", "SU", "DE", "CALL", "CN", "TOPIC") and len(parts) > 1:
            field_name = first_up
            query_text = parts[1].strip()

        # Set combination (S1 AND S2) always runs over local session sets
        uses_sets = bool(re.search(r"\b[S#]\d+\b", query_text, flags=re.IGNORECASE))
        total_reported: Optional[int] = None
        results: List[CatalogRecord] = []

        if self.live_mode and not uses_sets:
            self.term.writeln(f"QUERYING DARTMOUTH COLLEGE LIBRARY SRU (01DCL_INST)...")
            try:
                total_reported, results = self.live_fetcher(
                    field_name, query_text, era_cap=self.era_cap, max_records=15
                )
            except (urllib.error.URLError, TimeoutError, ET.ParseError, OSError) as exc:
                self.term.writeln(f"*** LIVE BRS/SRU LINK UNAVAILABLE ({exc})")
                self.term.writeln("*** FALLING BACK TO LOCAL BAKER 1981 CATALOG...")
                results = search_offline_catalog(
                    field_name, query_text, era_cap=self.era_cap, sets=self.sets
                )
        else:
            results = search_offline_catalog(
                field_name, query_text, era_cap=self.era_cap, sets=self.sets
            )

        sid = self._store_set(
            f"{field_name + ' ' if field_name != 'ANY' else ''}{query_text}",
            results,
        )
        if not results:
            self.term.writeln(f"RESULT SET S{sid}: 0 DOCUMENTS FOUND.")
            return

        extra = ""
        if total_reported is not None and total_reported > len(results):
            extra = f" (SHOWING FIRST {len(results)} OF {total_reported} MATCHING NhD RECORDS)"
        self.term.writeln(f"RESULT SET S{sid}: {len(results)} DOCUMENT(S) FOUND{extra}.")
        self._display_short(results, 1, min(len(results), 10))
        if len(results) > 10:
            self.term.writeln("TYPE 'DISPLAY 11-15' OR 'DISPLAY LONG 1' FOR FULL RECORD.")
        else:
            self.term.writeln("TYPE A NUMBER (E.G. '1') OR 'DISPLAY LONG 1' / 'DISPLAY MARC 1'.")

    def _store_set(self, query_desc: str, results: List[CatalogRecord]) -> int:
        sid = self.next_set
        self.next_set += 1
        self.sets[sid] = results
        self.set_queries[sid] = query_desc
        self.current_results = results
        return sid

    def _cmd_display(self, rest: str) -> None:
        if not self.current_results:
            self.term.writeln("NO ACTIVE RESULT SET. USE 'FIND <QUERY>' FIRST.")
            return

        fmt = "SHORT"
        tokens = rest.upper().split()
        range_tok: Optional[str] = None
        for t in tokens:
            if t in ("SHORT", "BRIEF"):
                fmt = "SHORT"
            elif t in ("LONG", "FULL", "MEDIUM"):
                fmt = "LONG"
            elif t == "MARC":
                fmt = "MARC"
            else:
                range_tok = t

        n = len(self.current_results)
        start, end = 1, min(n, 10)
        if range_tok == "ALL":
            start, end = 1, n
        elif range_tok:
            m_rng = re.match(r"^(\d+)-(\d+)$", range_tok)
            if m_rng:
                start = max(1, int(m_rng.group(1)))
                end = min(n, int(m_rng.group(2)))
            elif range_tok.isdigit():
                idx = int(range_tok)
                if 1 <= idx <= n:
                    start = end = idx
                    if fmt == "SHORT" and len(tokens) == 1:
                        fmt = "LONG"
                else:
                    self.term.writeln(f"RECORD NUMBER OUT OF RANGE (1-{n}).")
                    return
            else:
                self.term.writeln("USAGE: DISPLAY [SHORT|LONG|MARC] [N | N-M | ALL]")
                return

        if fmt == "SHORT":
            self._display_short(self.current_results, start, end)
        elif fmt == "MARC":
            self._display_marc(self.current_results, start, end)
        else:
            self._display_long(self.current_results, start, end)

    def _display_short(self, recs: List[CatalogRecord], start: int, end: int) -> None:
        self.term.writeln("")
        for idx in range(start, end + 1):
            rec = recs[idx - 1]
            yr = str(rec.year) if rec.year else "n.d."
            auth = (rec.author[:26] + "...") if len(rec.author) > 29 else rec.author
            title = (rec.title[:58] + "...") if len(rec.title) > 61 else rec.title
            self.term.writeln(
                f"  {idx:>2}. [{rec.primary_call_number()}]  {title} ({yr})"
            )
            if auth:
                self.term.writeln(f"      BY: {auth:<32}  LOC: {rec.primary_library()}")
            else:
                self.term.writeln(f"      LOC: {rec.primary_library()}")
        self.term.writeln("")

    def _display_long(self, recs: List[CatalogRecord], start: int, end: int) -> None:
        for idx in range(start, end + 1):
            rec = recs[idx - 1]
            self.term.writeln("")
            self.term.writeln(f"--- RECORD {idx} OF {len(recs)}  ({rec.rec_id} | {rec.source}) ---")
            if rec.author:
                self.term.writeln(f"AUTHOR:     {rec.author}")
            self.term.writeln(f"TITLE:      {rec.title}")
            if rec.imprint:
                self.term.writeln(f"IMPRINT:    {rec.imprint}")
            if rec.collation:
                self.term.writeln(f"COLLATION:  {rec.collation}")
            self.term.writeln(f"CALL NO.:   {rec.primary_call_number()}")
            if rec.subjects:
                self.term.writeln(f"SUBJECTS:   {'; '.join(rec.subjects)}")
            for note in rec.notes:
                self.term.writeln(f"NOTE:       {note}")
            self.term.writeln("HOLDINGS:")
            for h in rec.holdings:
                self.term.writeln(
                    f"  * {h.library:<22} {h.location:<18} {h.call_number:<22} [{h.status}]"
                )
        self.term.writeln("")

    def _display_marc(self, recs: List[CatalogRecord], start: int, end: int) -> None:
        for idx in range(start, end + 1):
            rec = recs[idx - 1]
            self.term.writeln("")
            self.term.writeln(f"=== MARC21 RECORD {idx} ({rec.rec_id} | {rec.source}) ===")
            for tag, text in rec.to_marc_fields():
                self.term.writeln(f"  {tag:<4} {text}")
        self.term.writeln("")
