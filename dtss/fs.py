"""DTSS File System, Catalog Tree, Master User Directory (:MUD), and Security Model.

Implements the 1979/1980 DTSS file system architecture described in Chapters 3 & 4
of Gordon M. Bull, "The Dartmouth Time-Sharing System" (1980):
- Hierarchical catalog tree rooted at :MFD (:MUD, :DLIBRARY, subcatalogs)
- User numbers (up to 8 chars; user group = first 5 characters) & passwords
- Dual access permission sets per file: unprotected (no password) and protected
  (with password), using authentic DTSS access letters:
  Files:    R (Read), W (Write), A (Append), L (List), X (Execute), C (Compile),
            P (Public), G (Group), F (Fetch), S (Shared), T (Trap)
  Catalogs: C (Catalog), O (Owner), S (Search), R (Read), W (Write), A (Append), F (Fetch)
- System codes (Table 4.7): DATA(0), BASIC(1), ALGOL(2), FORTRAN(3), ..., SBASIC(16)
- Tree-name resolution:
    MYFILE
    SUBCAT:MYFILE
    LIBPROG***
    SUBLIB***:PROG
    *431887:MYFILE
    *MYCAT
- Persistent JSON storage on disk.
"""

from __future__ import annotations

import datetime
import json
import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Table 4.7: System codes (octal values stored in bits 14-17 of access word)
SYSTEM_CODES: Dict[str, int] = {
    "DATA": 0o0,
    "BASIC": 0o1,
    "ALGOL": 0o2,
    "FORTRAN": 0o3,
    "LISP": 0o4,
    "APL": 0o5,
    "FORTRAN76": 0o6,
    "COBOL": 0o7,
    "SNOBOL": 0o10,
    "PL/I": 0o11,
    "CPS": 0o13,
    "DXPL": 0o14,
    "GMAP": 0o15,
    "SBASIC": 0o16,
    "DYNAMO": 0o17,
}

# Bit positions in each 18-bit half-word (Fig. 4.9 of DTSS 1980)
FILE_ACCESS_BITS: Dict[str, int] = {
    "T": 0o200000,
    "S": 0o010000,
    "F": 0o004000,
    "X": 0o002000,
    "A": 0o001000,
    "W": 0o000400,
    "R": 0o000200,
    "L": 0o000100,
    "C": 0o000040,
    "P": 0o000020,
    "G": 0o000010,
}

CATALOG_ACCESS_BITS: Dict[str, int] = {
    "C": 0o400000,
    "O": 0o010000,
    "F": 0o004000,
    "S": 0o002000,
    "A": 0o001000,
    "W": 0o000400,
    "R": 0o000200,
}

VALID_FILENAME_RE = re.compile(r"^[A-Za-z0-9.$\-]{1,8}$")
DEFAULT_PASSWORD = "        "  # 8 spaces, per Sec. 4.5.3


def today_str() -> str:
    """Return DTSS date string MM/DD/YY (using authentic DD MMM YY or MM/DD/YY)."""
    return datetime.datetime.now().strftime("%m/%d/%y")


def dtss_date_header() -> str:
    """Return DTSS header date like '04 DEC 80' or current date in DD MMM YY."""
    return datetime.datetime.now().strftime("%d %b %y").upper()


def dtss_time_header() -> str:
    """Return DTSS header time HH:MM."""
    return datetime.datetime.now().strftime("%H:%M")


def normalize_name(name: str) -> str:
    return name.strip().upper()


def validate_filename(name: str) -> bool:
    return bool(VALID_FILENAME_RE.match(name))


def canonical_perms(perms: str, *, is_catalog: bool = False) -> str:
    order = "COSRWAF" if is_catalog else "RWALXCPGFST"
    s = set(perms.upper())
    return "".join(ch for ch in order if ch in s)


def access_halfword_octal(perms: str, system: str = "DATA", *, is_catalog: bool = False) -> int:
    """Encode an 18-bit half of the DTSS 36-bit access word (Fig. 4.9)."""
    table = CATALOG_ACCESS_BITS if is_catalog else FILE_ACCESS_BITS
    val = 0
    for ch in perms.upper():
        if ch in table:
            val |= table[ch]
    if not is_catalog:
        val |= SYSTEM_CODES.get(system.upper(), 0) & 0o17
    return val


def format_octal_access(unprot: str, prot: str, system: str = "DATA", *, is_catalog: bool = False) -> str:
    hi = access_halfword_octal(unprot, system, is_catalog=is_catalog)
    lo = access_halfword_octal(prot, system, is_catalog=False)
    return f"{hi:06o}{lo:06o}"


def word_length(content: str) -> int:
    """DTSS file length in 36-bit words (4 ASCII characters per word)."""
    if not content:
        return 0
    return int(math.ceil(len(content) / 4.0))


@dataclass
class DTSSFile:
    """Represents a saved file or catalog entry in DTSS."""

    name: str
    content: str = ""
    system: str = "BASIC"
    password: str = DEFAULT_PASSWORD
    unprotected: str = "RWAL"
    protected: str = "RWAL"
    compiled: bool = False
    compiled_data: Optional[Dict[str, Any]] = None
    is_catalog: bool = False
    entries: Dict[str, "DTSSFile"] = field(default_factory=dict)
    dlm: str = field(default_factory=today_str)
    dlu: str = field(default_factory=today_str)
    use_count: int = 1
    owner_user: str = ""
    description: str = ""
    is_library: bool = False
    migrated: bool = False
    preference: int = 1

    @property
    def length_words(self) -> int:
        if self.is_catalog:
            # Catalog overhead + 8 words per entry
            return 64 + len(self.entries) * 8
        return word_length(self.content)

    def touch_used(self) -> None:
        t = today_str()
        if self.dlu != t:
            self.use_count += 1
            self.dlu = t

    def touch_modified(self) -> None:
        t = today_str()
        self.dlm = t
        self.dlu = t

    def effective_accesses(self, supplied_password: Optional[str], is_owner: bool = False) -> Set[str]:
        """Determine access permissions granted for the given password."""
        if is_owner:
            # Catalog OWNER permission ignores password protection (Sec. 4.5.2)
            base = set(self.unprotected) | set(self.protected) | {"R", "W", "A", "L", "X", "F"}
            if self.compiled:
                base.discard("L")
            return base
        if supplied_password is not None and supplied_password != "":
            # Password supplied: must match stored password
            if supplied_password == self.password.rstrip() or supplied_password == self.password:
                return set(self.protected.upper())
            # Wrong password -> only unprotected accesses? In DTSS, wrong password fails if password was required.
            return set()
        # No password supplied: unprotected accesses apply; if stored password is default (8 spaces),
        # unprotected and protected are typically identical.
        return set(self.unprotected.upper())

    def password_matches(self, supplied: Optional[str]) -> bool:
        if supplied is None:
            return self.password == DEFAULT_PASSWORD
        return supplied == self.password or supplied == self.password.rstrip()

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "name": self.name,
            "content": self.content,
            "system": self.system,
            "password": self.password,
            "unprotected": self.unprotected,
            "protected": self.protected,
            "compiled": self.compiled,
            "compiled_data": self.compiled_data,
            "is_catalog": self.is_catalog,
            "dlm": self.dlm,
            "dlu": self.dlu,
            "use_count": self.use_count,
            "owner_user": self.owner_user,
            "description": self.description,
            "is_library": self.is_library,
            "migrated": self.migrated,
            "preference": self.preference,
        }
        if self.is_catalog:
            d["entries"] = {k: v.to_dict() for k, v in self.entries.items()}
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "DTSSFile":
        f = cls(
            name=d["name"],
            content=d.get("content", ""),
            system=d.get("system", "BASIC"),
            password=d.get("password", DEFAULT_PASSWORD),
            unprotected=d.get("unprotected", "RWAL"),
            protected=d.get("protected", "RWAL"),
            compiled=d.get("compiled", False),
            compiled_data=d.get("compiled_data"),
            is_catalog=d.get("is_catalog", False),
            dlm=d.get("dlm", today_str()),
            dlu=d.get("dlu", today_str()),
            use_count=d.get("use_count", 1),
            owner_user=d.get("owner_user", ""),
            description=d.get("description", ""),
            is_library=d.get("is_library", False),
            migrated=d.get("migrated", False),
            preference=d.get("preference", 1),
        )
        if f.is_catalog and "entries" in d:
            f.entries = {k: cls.from_dict(v) for k, v in d["entries"].items()}
        return f


@dataclass
class MailMessage:
    sender: str
    date: str
    time: str
    body: str
    read: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sender": self.sender,
            "date": self.date,
            "time": self.time,
            "body": self.body,
            "read": self.read,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MailMessage":
        return cls(
            sender=d["sender"],
            date=d["date"],
            time=d["time"],
            body=d["body"],
            read=d.get("read", False),
        )


@dataclass
class UserAccount:
    """Validation record in :MUD (Sec. 4.5.1)."""

    user_number: str
    password: str
    name: str
    catalog_quota_words: int = 32768  # 32K words
    scratch_quota_words: int = 262144  # 256K words
    cru_limit: int = 64  # CRUs per run
    is_operator: bool = False
    is_librarian: bool = False
    mail_enabled: bool = True
    mail: List[MailMessage] = field(default_factory=list)
    total_connect_sec: float = 0.0
    total_cru: float = 0.0

    @property
    def group_id(self) -> str:
        """User group consists of all user numbers sharing the same first 5 chars (Sec. 4.5.2)."""
        return self.user_number[:5].upper()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_number": self.user_number,
            "password": self.password,
            "name": self.name,
            "catalog_quota_words": self.catalog_quota_words,
            "scratch_quota_words": self.scratch_quota_words,
            "cru_limit": self.cru_limit,
            "is_operator": self.is_operator,
            "is_librarian": self.is_librarian,
            "mail_enabled": self.mail_enabled,
            "mail": [m.to_dict() for m in self.mail],
            "total_connect_sec": self.total_connect_sec,
            "total_cru": self.total_cru,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "UserAccount":
        return cls(
            user_number=d["user_number"],
            password=d["password"],
            name=d.get("name", ""),
            catalog_quota_words=d.get("catalog_quota_words", 32768),
            scratch_quota_words=d.get("scratch_quota_words", 262144),
            cru_limit=d.get("cru_limit", 64),
            is_operator=d.get("is_operator", False),
            is_librarian=d.get("is_librarian", False),
            mail_enabled=d.get("mail_enabled", True),
            mail=[MailMessage.from_dict(m) for m in d.get("mail", [])],
            total_connect_sec=d.get("total_connect_sec", 0.0),
            total_cru=d.get("total_cru", 0.0),
        )


@dataclass
class ResolvedFile:
    """Result of resolving a DTSS tree name."""

    file: Optional[DTSSFile]
    parent_catalog: DTSSFile
    parent_path: str
    target_name: str
    supplied_password: Optional[str]
    same_owner_catalog: bool
    has_catalog_search: bool
    owner_user: str
    is_library: bool


class DTSSFileSystem:
    """Manages the persistent DTSS catalog tree, :MUD accounts, and :DLIBRARY."""

    STATE_FILE = "dtss_disk.json"

    def __init__(self, data_dir: Optional[str] = None) -> None:
        if data_dir is None:
            data_dir = os.path.expanduser("~/.dtss")
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.data_dir / self.STATE_FILE

        self.users: Dict[str, UserAccount] = {}
        self.user_catalogs: Dict[str, DTSSFile] = {}
        self.library: DTSSFile = DTSSFile(
            name="DLIBRARY",
            is_catalog=True,
            unprotected="CSR",
            protected="COSRA",
            is_library=True,
        )
        self.suggestions: List[Dict[str, str]] = []
        self.background_jobs: List[Dict[str, Any]] = []

        self._load_or_initialize()

    def _load_or_initialize(self) -> None:
        if self.state_path.exists():
            try:
                raw = json.loads(self.state_path.read_text(encoding="utf-8"))
                self.users = {
                    k.upper(): UserAccount.from_dict(v) for k, v in raw.get("users", {}).items()
                }
                self.user_catalogs = {
                    k.upper(): DTSSFile.from_dict(v)
                    for k, v in raw.get("user_catalogs", {}).items()
                }
                self.suggestions = raw.get("suggestions", [])
                self.background_jobs = raw.get("background_jobs", [])
                if "library" in raw:
                    self.library = DTSSFile.from_dict(raw["library"])
            except Exception:
                self._init_defaults()
        else:
            self._init_defaults()

        # Always ensure core system library entries exist (allows upgrades cleanly)
        from dtss.library import populate_library

        populate_library(self)
        self.save_disk()

    def _init_defaults(self) -> None:
        # Classic Dartmouth user numbers (431887 is directly from the 1972 DTSS User's Guide!)
        default_users = [
            UserAccount("431887", "KEM", "JOHN G. KEMENY", is_operator=True, is_librarian=True),
            UserAccount("431882", "KUR", "THOMAS E. KURTZ", is_librarian=True),
            UserAccount("123456", "STU", "DARTMOUTH STUDENT"),
            UserAccount("GUEST", "GUE", "VISITING GUEST"),
            UserAccount("000001", "OPR", "KIEWIT OPERATOR", is_operator=True, is_librarian=True),
        ]
        for acct in default_users:
            self.users[acct.user_number] = acct
            self.user_catalogs[acct.user_number] = DTSSFile(
                name=acct.user_number,
                is_catalog=True,
                unprotected="COSRWA",
                protected="COSRWA",
                owner_user=acct.user_number,
            )

        # Seed a welcome mail message for 123456 and 431887
        welcome = MailMessage(
            sender="000001",
            date="31 OCT 79",
            time="08:00",
            body=(
                "WELCOME TO DTSS (DARTMOUTH TIME-SHARING SYSTEM).\n"
                "TYPE 'LIST CCNEWS***' FOR SYSTEM NEWS, 'EXPLAIN TOPICS' FOR HELP,\n"
                "OR 'OLD LIBINDEX***' AND 'RUN' TO BROWSE THE PUBLIC PROGRAM LIBRARY."
            ),
        )
        self.users["123456"].mail.append(welcome)
        self.users["GUEST"].mail.append(
            MailMessage(
                sender="000001",
                date="31 OCT 79",
                time="08:00",
                body=welcome.body,
            )
        )

        # Seed a sample shared file in 431887 to demonstrate GROUP/PUBLIC permissions
        sample_pub = DTSSFile(
            name="HELLO",
            content='10 PRINT "HELLO FROM USER 431887 (JOHN KEMENY)!"\n20 PRINT "TRY: OLD *431887:GRPDEMO FOR A GROUP-PROTECTED FILE."\n30 END\n',
            system="BASIC",
            unprotected="RWALP",
            protected="RWALP",
            owner_user="431887",
        )
        sample_grp = DTSSFile(
            name="GRPDEMO",
            content='10 PRINT "THIS FILE IS ONLY ACCESSIBLE TO GROUP 43188 (E.G. 431887, 431882)!"\n20 END\n',
            system="BASIC",
            unprotected="RWALG",
            protected="RWALG",
            owner_user="431887",
        )
        sample_sec = DTSSFile(
            name="SECRET",
            content='10 PRINT "YOU SUPPLIED THE FILE PASSWORD \'KIEWIT\'!"\n20 END\n',
            system="BASIC",
            password="KIEWIT",
            unprotected="",
            protected="RWALPF",
            owner_user="431887",
        )
        self.user_catalogs["431887"].entries["HELLO"] = sample_pub
        self.user_catalogs["431887"].entries["GRPDEMO"] = sample_grp
        self.user_catalogs["431887"].entries["SECRET"] = sample_sec

    def save_disk(self) -> None:
        payload = {
            "users": {k: v.to_dict() for k, v in self.users.items()},
            "user_catalogs": {k: v.to_dict() for k, v in self.user_catalogs.items()},
            "library": self.library.to_dict(),
            "suggestions": self.suggestions,
            "background_jobs": self.background_jobs,
        }
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self.state_path)

    def authenticate(self, user_number: str, password: str) -> Optional[UserAccount]:
        u = user_number.strip().upper()
        acct = self.users.get(u)
        if acct is None:
            return None
        if acct.password.upper() != password.strip().upper():
            return None
        if u not in self.user_catalogs:
            self.user_catalogs[u] = DTSSFile(
                name=u,
                is_catalog=True,
                unprotected="COSRWA",
                protected="COSRWA",
                owner_user=u,
            )
            self.save_disk()
        return acct

    def create_user(self, user_number: str, password: str, name: str = "") -> UserAccount:
        u = user_number.strip().upper()
        if not validate_filename(u):
            raise ValueError("INVALID USER NUMBER")
        acct = UserAccount(user_number=u, password=password.strip().upper(), name=name.upper())
        self.users[u] = acct
        if u not in self.user_catalogs:
            self.user_catalogs[u] = DTSSFile(
                name=u,
                is_catalog=True,
                unprotected="COSRWA",
                protected="COSRWA",
                owner_user=u,
            )
        self.save_disk()
        return acct

    def get_catalog_by_path(self, user: UserAccount, path_spec: str) -> Optional[Tuple[DTSSFile, str]]:
        """Resolve a catalog specification for ENTER or CATALOG OF.

        Supports:
          *MYCAT -> user's own catalog
          *** or :DLIBRARY -> public library root
          SUBLIB*** -> sublibrary in :DLIBRARY
          *USERNUM -> another user's catalog (checked by caller)
          SUBCAT or A:B -> subcatalog inside user's catalog
        """
        spec = path_spec.strip().upper()
        if spec in ("*MYCAT", ""):
            return self.user_catalogs[user.user_number], f"*{user.user_number}"
        if spec in ("***", ":DLIBRARY", "DLIBRARY***"):
            return self.library, ":DLIBRARY"
        if spec.endswith("***"):
            subname = spec[:-3]
            entry = self.library.entries.get(subname)
            if entry and entry.is_catalog:
                return entry, f"{subname}***"
            return None
        if spec.startswith("*"):
            parts = spec[1:].split(":")
            uid = parts[0]
            cat = self.user_catalogs.get(uid)
            if cat is None:
                return None
            cur = cat
            built = f"*{uid}"
            for seg in parts[1:]:
                seg_name = seg.split(",")[0]
                nxt = cur.entries.get(seg_name)
                if nxt is None or not nxt.is_catalog:
                    return None
                cur = nxt
                built += f":{seg_name}"
            return cur, built
        # Relative to user's home catalog
        parts = spec.split(":")
        cur = self.user_catalogs[user.user_number]
        built = f"*{user.user_number}"
        for seg in parts:
            seg_name = seg.split(",")[0]
            nxt = cur.entries.get(seg_name)
            if nxt is None or not nxt.is_catalog:
                return None
            cur = nxt
            built += f":{seg_name}"
        return cur, built

    def resolve_treename(
        self,
        user: UserAccount,
        current_catalog: DTSSFile,
        current_catalog_path: str,
        raw_spec: str,
    ) -> Optional[ResolvedFile]:
        """Resolve a DTSS file specification (with optional password).

        Formats:
          FILE[,PASS]
          SUBCAT:FILE[,PASS]
          PROG***[,PASS]
          SUBLIB***:PROG[,PASS]
          *USERNUM:FILE[,PASS]
          *USERNUM:SUBCAT:FILE[,PASS]
        """
        spec = raw_spec.strip()
        if not spec:
            return None

        # Split trailing ",password" on the final component
        # Note: sublibrary password form SUBLIB***,PASS:FILE is also supported
        parts = spec.split(":")
        last_part = parts[-1]
        if "," in last_part:
            target_name, supplied_pw = last_part.split(",", 1)
            supplied_pw = supplied_pw.strip().upper()
        else:
            target_name, supplied_pw = last_part, None
        target_name = target_name.strip().upper()

        # Case 1: Main library PROG*** (no colon)
        if len(parts) == 1 and target_name.endswith("***"):
            lib_target = target_name[:-3]
            f = self.library.entries.get(lib_target)
            return ResolvedFile(
                file=f,
                parent_catalog=self.library,
                parent_path=":DLIBRARY",
                target_name=lib_target,
                supplied_password=supplied_pw,
                same_owner_catalog=user.is_librarian,
                has_catalog_search=True,
                owner_user="DLIBRARY",
                is_library=True,
            )

        # Case 2: Sublibrary SUBLIB***:PROG
        first = parts[0].strip().upper()
        first_base = first.split(",", 1)[0]
        if first_base.endswith("***"):
            sublib_name = first_base[:-3]
            cur = self.library.entries.get(sublib_name)
            if cur is None or not cur.is_catalog:
                return None
            built = f"{sublib_name}***"
            for mid in parts[1:-1]:
                mid_name = mid.split(",", 1)[0].strip().upper()
                nxt = cur.entries.get(mid_name)
                if nxt is None or not nxt.is_catalog:
                    return None
                cur = nxt
                built += f":{mid_name}"
            f = cur.entries.get(target_name)
            return ResolvedFile(
                file=f,
                parent_catalog=cur,
                parent_path=built,
                target_name=target_name,
                supplied_password=supplied_pw,
                same_owner_catalog=user.is_librarian,
                has_catalog_search=True,
                owner_user="DLIBRARY",
                is_library=True,
            )

        # Case 3: Another user's catalog *USERNUM:FILE
        if first_base.startswith("*"):
            target_uid = first_base[1:]
            if target_uid == "MYCAT":
                target_uid = user.user_number
            root_cat = self.user_catalogs.get(target_uid)
            if root_cat is None:
                return None
            cur = root_cat
            built = f"*{target_uid}"
            for mid in parts[1:-1]:
                mid_name = mid.split(",", 1)[0].strip().upper()
                nxt = cur.entries.get(mid_name)
                if nxt is None or not nxt.is_catalog:
                    return None
                cur = nxt
                built += f":{mid_name}"
            if len(parts) == 1:
                # Just *USERNUM without file -> invalid for file ops
                return None
            f = cur.entries.get(target_name)
            same_owner = (target_uid == user.user_number) or user.is_operator
            return ResolvedFile(
                file=f,
                parent_catalog=cur,
                parent_path=built,
                target_name=target_name,
                supplied_password=supplied_pw,
                same_owner_catalog=same_owner,
                has_catalog_search=same_owner,
                owner_user=target_uid,
                is_library=False,
            )

        # Case 4: Relative to current catalog (FILE or SUBCAT:FILE)
        cur = current_catalog
        built = current_catalog_path
        for mid in parts[:-1]:
            mid_name = mid.split(",", 1)[0].strip().upper()
            nxt = cur.entries.get(mid_name)
            if nxt is None or not nxt.is_catalog:
                return None
            cur = nxt
            built += f":{mid_name}"
        f = cur.entries.get(target_name)
        is_lib = cur.is_library or built.startswith(":DLIBRARY") or "***" in built
        same_owner = (
            (cur.owner_user == user.user_number)
            or (is_lib and user.is_librarian)
            or user.is_operator
        )
        return ResolvedFile(
            file=f,
            parent_catalog=cur,
            parent_path=built,
            target_name=target_name,
            supplied_password=supplied_pw,
            same_owner_catalog=same_owner,
            has_catalog_search=same_owner or is_lib or ("S" in cur.unprotected),
            owner_user=cur.owner_user,
            is_library=is_lib,
        )

    def check_file_access(
        self,
        user: UserAccount,
        res: ResolvedFile,
        operation: str,
    ) -> Tuple[bool, Set[str], str]:
        """Verify DTSS access permissions per Table 4.4 of DTSS 1980.

        Returns (allowed, granted_permissions, error_message).
        """
        f = res.file
        if f is None:
            if not res.same_owner_catalog and not res.is_library:
                return (
                    False,
                    set(),
                    f'"{res.target_name}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'',
                )
            return False, set(), f'"{res.target_name}" IS NOT SAVED'

        # Compute granted permissions from unprotected/protected sets
        if res.supplied_password is not None:
            if f.password_matches(res.supplied_password):
                perms = set(f.protected.upper())
            else:
                # Incorrect password
                if not res.same_owner_catalog:
                    return (
                        False,
                        set(),
                        f'"{res.target_name}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'',
                    )
                return False, set(), f'INCORRECT PASSWORD FOR "{res.target_name}"'
        else:
            perms = set(f.unprotected.upper())
            if user.is_operator and not res.is_library:
                perms |= set(f.protected.upper())

        # Determine cross-user visibility rules (Table 4.4)
        cross_user = not res.has_catalog_search
        same_group = (
            bool(res.owner_user)
            and res.owner_user != "DLIBRARY"
            and user.group_id == res.owner_user[:5].upper()
        )

        if operation == "OLD":
            if cross_user:
                has_visibility = ("P" in perms) or ("F" in perms) or ("G" in perms and same_group)
                if not has_visibility:
                    return (
                        False,
                        set(),
                        f'"{res.target_name}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'',
                    )
            if f.compiled:
                if not ("X" in perms and "C" in perms) and "R" not in perms:
                    return (
                        False,
                        set(),
                        f'"{res.target_name}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'',
                    )
            else:
                if "R" not in perms:
                    if not res.same_owner_catalog:
                        return (
                            False,
                            set(),
                            f'"{res.target_name}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'',
                        )
                    return False, set(), f'PASSWORD REQUIRED FOR "{res.target_name}"'
            return True, perms, ""

        if operation in ("REPLACE", "UNSAVE", "SCRATCH"):
            if cross_user and "F" not in perms:
                return (
                    False,
                    set(),
                    f'"{res.target_name}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'',
                )
            if not ({"R", "W", "A"} <= perms):
                if res.is_library and not user.is_librarian:
                    return False, set(), f'ACCESS DENIED TO LIBRARY FILE "{res.target_name}"'
                return False, set(), f'INSUFFICIENT ACCESS TO {operation} "{res.target_name}"'
            return True, perms, ""

        if operation == "FILE_READ":
            if cross_user and not (("P" in perms) or ("F" in perms) or ("G" in perms and same_group)):
                return False, set(), f'"{res.target_name}" IS NOT AVAILABLE'
            if "R" not in perms:
                return False, set(), f'NO READ ACCESS ON "{res.target_name}"'
            return True, perms, ""

        if operation == "FILE_WRITE":
            if cross_user and "F" not in perms:
                return False, set(), f'"{res.target_name}" IS NOT AVAILABLE'
            if "W" not in perms and "A" not in perms:
                return False, set(), f'NO WRITE ACCESS ON "{res.target_name}"'
            return True, perms, ""

        return True, perms, ""

    def parse_save_accesses(
        self,
        access_spec: Optional[str],
        password_supplied: bool,
        *,
        compiled: bool = False,
        is_replace: bool = False,
        existing: Optional[DTSSFile] = None,
        is_owner_override: bool = False,
    ) -> Tuple[str, str]:
        """Parse SAVE / REPLACE access permission strings per Tables 4.5 & 4.6.

        Examples:
          SAVE                        -> RWAL, RWAL
          SAVE,PASS                   -> "", RWAL
          SAVE;P                      -> RWALP, RWALP
          SAVE,PASS;RPL,RWAL          -> RPL, RWAL
          SAVE,PASS;,RWAL             -> "", RWAL
        """
        default_acc = "RWAXC" if compiled else "RWAL"

        if access_spec is None:
            if is_replace and existing is not None:
                return existing.unprotected, existing.protected
            if password_supplied:
                return "", default_acc
            return default_acc, default_acc

        spec = access_spec.strip().upper()
        if "," in spec:
            left, right = spec.split(",", 1)
            unprot = canonical_perms(left.strip())
            prot = canonical_perms(right.strip())
        else:
            # Appends to default permissions (Sec. 4.5.3: SAVE ;P -> RWALP, RWALP)
            combined = canonical_perms(default_acc + spec)
            unprot = "" if password_supplied else combined
            prot = combined

        if not is_owner_override:
            has_rwa = ({"R", "W", "A"} <= set(unprot)) or ({"R", "W", "A"} <= set(prot))
            if not has_rwa:
                raise ValueError("RWA ACCESS MUST BE PART OF AT LEAST ONE ACCESS SET; TYPE 'EXPLAIN ACCESS'")
        return unprot, prot

    def catalog_storage_words(self, cat: DTSSFile) -> int:
        total = 0
        for entry in cat.entries.values():
            if entry.is_catalog:
                total += entry.length_words + self.catalog_storage_words(entry)
            else:
                total += entry.length_words
        return total

    def send_mail(self, sender: str, recipient: str, body: str) -> Tuple[bool, str]:
        recip = recipient.strip().upper()
        acct = self.users.get(recip)
        if acct is None:
            return False, f'USER NUMBER "{recip}" IS NOT VALIDATED'
        if not acct.mail_enabled:
            return False, f'USER "{recip}" IS NOT ACCEPTING MAIL'
        acct.mail.append(
            MailMessage(
                sender=sender.upper(),
                date=dtss_date_header(),
                time=dtss_time_header(),
                body=body,
            )
        )
        self.save_disk()
        return True, f"MAIL SENT TO {recip}"
