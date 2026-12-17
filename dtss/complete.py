"""Context-aware Tab completion helpers for DTSS (1979/80), DDS, Baker, and GE-265."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Iterable, List, Optional, Sequence, Tuple

from dtss.tty import Completer, CompletionResult

if TYPE_CHECKING:
    from dtss.fs import DTSSFile, DTSSFileSystem, UserAccount
    from dtss.music import DartmouthSynthSession
    from dtss.simon import SIMON
    from ge265.system import GE265System


SIMON_NO_ARG_COMMANDS = frozenset({
    "BACK",
    "BRIEF",
    "BUILD",
    "BYE",
    "COMPILE",
    "EXIT",
    "FULL",
    "GOODBYE",
    "HALF",
    "HELLO",
    "IGNORE",
    "LENGTH",
    "NBRIEF",
    "QUIT",
    "SCRATCH",
    "STATUS",
    "STOP",
    "TIME",
    "TTY",
    "USERS",
})

EDIT_FUNCTIONS = [
    "APPEND",
    "DELETE",
    "DESEQUENCE",
    "DUPLICATE",
    "EXPLAIN",
    "EXTRACT",
    "HELP",
    "INSERT",
    "JOIN",
    "LIST",
    "LOCATE",
    "MERGE",
    "MOVE",
    "PAGE",
    "PRINT",
    "RESEQUENCE",
    "SEQUENCE",
    "STRING",
]

CONFERENCE_ROOMS = ["CAMELOT", "FANTASIE", "KIEWIT", "SPECTRE", "XYZ"]

BAKER_COMMANDS = [
    "BROWSE",
    "BYE",
    "DISPLAY",
    "EXIT",
    "FIND",
    "HELP",
    "HISTORY",
    "LIVE",
    "OFFLINE",
    "QUIT",
    "SEARCH",
    "SET",
    "SETS",
    "SHOW",
]

DDS_COMMANDS = [
    "BYE",
    "CLEAR",
    "EXPLAIN",
    "HELP",
    "LIST",
    "LOAD",
    "PITCH",
    "PLAY",
    "PLOT",
    "PRESETS",
    "QUIT",
    "RENDER",
    "RHYTHM",
    "SCORE",
    "SET",
    "SPECTRUM",
    "STOP",
    "STORE",
    "STUDIES",
    "STUDY",
    "TIMBRE",
    "WAVE",
]

DDS_SET_PARAMS = [
    "ALGORITHM",
    "ATTACK",
    "CARRIER",
    "CARRIER_RATIO",
    "DECAY",
    "FM_INDEX",
    "INDEX",
    "MOD",
    "MOD_RATIO",
    "PARTIAL",
    "RELEASE",
    "SUSTAIN",
    "TEMPO",
    "VIB_DEPTH",
    "VIB_RATE",
]

CALCULATE_TOKENS = [
    "ABS(",
    "ATN(",
    "BYE",
    "COS(",
    "EXP(",
    "INT(",
    "LOG(",
    "SIN(",
    "SQR(",
    "STOP",
    "TAN(",
]

GE265_COMMANDS = [
    "BYE",
    "CATALOG",
    "GOODBYE",
    "HELLO",
    "LIST",
    "LISTNH",
    "NEW",
    "OLD",
    "RENAME",
    "RUN",
    "RUNNH",
    "SAVE",
    "SCRATCH",
    "STOP",
    "SYSTEM",
    "UNSAVE",
]

GE265_SYSTEMS = ["ALGOL", "BASIC"]


def prefix_matches(prefix: str, candidates: Iterable[str]) -> List[str]:
    """Return sorted unique candidates matching prefix case-insensitively."""
    up = prefix.upper()
    seen = set()
    out: List[str] = []
    for cand in candidates:
        if cand in seen:
            continue
        if cand.upper().startswith(up):
            seen.add(cand)
            out.append(cand)
    return sorted(out, key=str.upper)


def _tokenize_with_offsets(text: str) -> Tuple[List[Tuple[str, int, int]], bool]:
    """Return ([(token, start, end), ...], trailing_space)."""
    tokens = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    trailing_space = bool(text) and text[-1].isspace()
    return tokens, trailing_space


def _catalog_entry_candidates(cat: "DTSSFile", *, catalogs_only: bool) -> List[str]:
    out: List[str] = []
    for name, entry in sorted(cat.entries.items()):
        if entry.is_catalog:
            out.append(name if catalogs_only else f"{name}:")
        elif not catalogs_only:
            out.append(name)
    return out


def complete_dtss_treename(
    fs: "DTSSFileSystem",
    user: Optional["UserAccount"],
    current_catalog: Optional["DTSSFile"],
    token: str,
    token_start: int,
    *,
    catalogs_only: bool = False,
) -> Optional[CompletionResult]:
    """Complete a DTSS treename or catalog specification."""
    up = token.upper()

    # Sublibrary or catalog path with colon(s)
    if ":" in up:
        colon_idx = up.rfind(":")
        cat_part = up[:colon_idx]
        leaf_prefix = up[colon_idx + 1 :]
        if user is None:
            return None
        resolved = fs.get_catalog_by_path(user, cat_part)
        if resolved is None:
            return None
        cat_obj, _ = resolved
        cands = _catalog_entry_candidates(cat_obj, catalogs_only=catalogs_only)
        matches = prefix_matches(leaf_prefix, cands)
        if not matches:
            return None
        return CompletionResult(
            replace_start=token_start + colon_idx + 1,
            matches=matches,
            append_space=not catalogs_only,
        )

    cands: List[str] = []
    if catalogs_only:
        cands.extend(["***", ":DLIBRARY", "*MYCAT"])
        if current_catalog is not None:
            cands.extend(_catalog_entry_candidates(current_catalog, catalogs_only=True))
        for name, entry in sorted(fs.library.entries.items()):
            if entry.is_catalog:
                cands.append(f"{name}***")
        for uid in sorted(fs.users):
            cands.append(f"*{uid}")
    else:
        if current_catalog is not None:
            cands.extend(_catalog_entry_candidates(current_catalog, catalogs_only=False))
        for name, entry in sorted(fs.library.entries.items()):
            if entry.is_catalog:
                cands.append(f"{name}***:")
            else:
                cands.append(f"{name}***")
        if up.startswith("*"):
            cands.append("*MYCAT:")
            for uid in sorted(fs.users):
                cands.append(f"*{uid}:")

    matches = prefix_matches(up, cands)
    if not matches:
        return None
    return CompletionResult(
        replace_start=token_start,
        matches=matches,
        append_space=not catalogs_only,
    )


def _complete_explain(rest_tokens: List[Tuple[str, int, int]], prefix: str, replace_start: int) -> Optional[CompletionResult]:
    from dtss.explain import EXPLAIN_TOPICS

    keys = sorted(EXPLAIN_TOPICS.keys())
    if not rest_tokens:
        # Completing first topic word
        first_words = sorted({k.split()[0] for k in keys})
        matches = prefix_matches(prefix, first_words)
        if not matches:
            return None
        return CompletionResult(replace_start=replace_start, matches=matches, append_space=False)

    # Completing second word of a multi-word topic (e.g. EXPLAIN EDIT APPEND)
    first = rest_tokens[0][0].upper()
    second_words = sorted({k.split(None, 1)[1] for k in keys if k.startswith(first + " ")})
    if not second_words:
        return None
    matches = prefix_matches(prefix, second_words)
    if not matches:
        return None
    return CompletionResult(replace_start=replace_start, matches=matches, append_space=False)


def make_simon_completer(simon: "SIMON") -> Completer:
    """Create a context-aware Tab completer for the SIMON command loop."""
    from dtss.music import BUILTIN_STUDIES
    from dtss.simon import SUPPORTED_SYSTEMS

    def completer(line: str) -> Optional[CompletionResult]:
        stripped = line.lstrip()
        if not stripped:
            return CompletionResult(
                replace_start=len(line),
                matches=sorted(simon.COMMANDS),
                append_space=False,
            )

        # Handle '/' chained command sequences (e.g. /OLD LIB*** /RUN)
        if stripped.startswith("/") or "/" in line:
            slash_idx = line.rfind("/")
            seg_offset = slash_idx + 1
            segment = line[seg_offset:]
        else:
            seg_offset = 0
            segment = line

        seg_stripped = segment.lstrip()
        if seg_stripped and seg_stripped[0].isdigit():
            return None

        tokens, trailing_space = _tokenize_with_offsets(segment)
        if not tokens:
            return CompletionResult(
                replace_start=seg_offset + len(segment),
                matches=sorted(simon.COMMANDS),
                append_space=False,
            )

        # Completing token 0 (SIMON command verb)
        if len(tokens) == 1 and not trailing_space:
            tok0, s0, _ = tokens[0]
            matches = prefix_matches(tok0, simon.COMMANDS)
            if not matches:
                return None
            append_space = len(matches) == 1 and matches[0] not in SIMON_NO_ARG_COMMANDS
            return CompletionResult(
                replace_start=seg_offset + s0,
                matches=matches,
                append_space=append_space,
            )

        cmd_word = tokens[0][0]
        cmd = simon._resolve_command_name(cmd_word)
        if cmd is None:
            return None

        if trailing_space:
            cur_tok = ""
            cur_start = seg_offset + len(segment)
            arg_tokens = tokens[1:]
        else:
            cur_tok, s_cur, _ = tokens[-1]
            cur_start = seg_offset + s_cur
            arg_tokens = tokens[1:-1]

        if cmd in ("NEW", "RENAME", "CREATE"):
            return None

        if cmd in ("OLD", "RUN", "RUNNH", "EXECUTE", "PERFORM", "SAVE", "REPLACE", "UNSAVE", "PERMIT", "VALIDATE"):
            if arg_tokens:
                return None
            return complete_dtss_treename(
                simon.fs,
                simon.user,
                simon.current_catalog,
                cur_tok,
                cur_start,
                catalogs_only=False,
            )

        if cmd == "ENTER":
            if arg_tokens:
                return None
            return complete_dtss_treename(
                simon.fs,
                simon.user,
                simon.current_catalog,
                cur_tok,
                cur_start,
                catalogs_only=True,
            )

        if cmd == "CATALOG":
            if not arg_tokens:
                res = complete_dtss_treename(
                    simon.fs,
                    simon.user,
                    simon.current_catalog,
                    cur_tok,
                    cur_start,
                    catalogs_only=True,
                )
                extra = prefix_matches(cur_tok, ["OF"])
                merged = sorted(set((res.matches if res else []) + extra), key=str.upper)
                if not merged:
                    return None
                return CompletionResult(
                    replace_start=res.replace_start if res else cur_start,
                    matches=merged,
                    append_space=(len(merged) == 1 and merged[0] == "OF"),
                )
            if len(arg_tokens) == 1 and arg_tokens[0][0].upper() == "OF":
                return complete_dtss_treename(
                    simon.fs,
                    simon.user,
                    simon.current_catalog,
                    cur_tok,
                    cur_start,
                    catalogs_only=True,
                )
            return None

        if cmd == "EDIT":
            if not arg_tokens:
                matches = prefix_matches(cur_tok, EDIT_FUNCTIONS)
                if not matches:
                    return None
                return CompletionResult(replace_start=cur_start, matches=matches, append_space=True)
            sub_fn = arg_tokens[0][0].upper()
            if sub_fn == "EXPLAIN" and len(arg_tokens) == 1:
                matches = prefix_matches(cur_tok, EDIT_FUNCTIONS)
                if not matches:
                    return None
                return CompletionResult(replace_start=cur_start, matches=matches, append_space=False)
            if sub_fn in ("APPEND", "JOIN", "MERGE") and len(arg_tokens) == 1:
                return complete_dtss_treename(
                    simon.fs,
                    simon.user,
                    simon.current_catalog,
                    cur_tok,
                    cur_start,
                    catalogs_only=False,
                )
            return None

        if cmd in ("EXPLAIN", "HELP"):
            return _complete_explain(arg_tokens, cur_tok, cur_start)

        if cmd == "SYSTEM":
            if arg_tokens:
                return None
            cands = sorted(set(SUPPORTED_SYSTEMS) | {"XPL"})
            matches = prefix_matches(cur_tok, cands)
            if not matches:
                return None
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=False)

        if cmd in ("SYNTH", "DDS", "MUSIC", "SCRIPT"):
            if arg_tokens:
                return None
            study_matches = prefix_matches(cur_tok, BUILTIN_STUDIES.keys())
            file_res = complete_dtss_treename(
                simon.fs,
                simon.user,
                simon.current_catalog,
                cur_tok,
                cur_start,
                catalogs_only=False,
            )
            if file_res is not None and ":" in cur_tok:
                return file_res
            merged = sorted(set(study_matches + (file_res.matches if file_res else [])), key=str.upper)
            if not merged:
                return None
            return CompletionResult(replace_start=cur_start, matches=merged, append_space=False)

        if cmd in ("JOIN", "LINK", "XCALIBER", "XCALIBUR"):
            if arg_tokens:
                return None
            matches = prefix_matches(cur_tok, CONFERENCE_ROOMS)
            if not matches:
                return None
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=False)

        if cmd in ("BAKER", "LIBRARY", "DCIS", "OPAC"):
            if arg_tokens:
                return None
            matches = prefix_matches(cur_tok, ["BROWSE", "FIND", "LIVE", "OFFLINE"])
            if not matches:
                return None
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=True)

        if cmd == "MAIL":
            if arg_tokens:
                return None
            matches = prefix_matches(cur_tok, simon.fs.users.keys())
            if not matches:
                return None
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=False)

        return None

    return completer


def make_login_user_completer(fs: "DTSSFileSystem") -> Completer:
    """Complete valid user numbers at USER NUMBER--."""
    def completer(line: str) -> Optional[CompletionResult]:
        if "," in line:
            return None
        stripped = line.lstrip()
        lead = len(line) - len(stripped)
        matches = prefix_matches(stripped, fs.users.keys())
        if not matches:
            return None
        return CompletionResult(replace_start=lead, matches=matches, append_space=False)

    return completer


def make_new_or_old_completer() -> Completer:
    """Complete NEW / OLD at NEW OR OLD--."""
    def completer(line: str) -> Optional[CompletionResult]:
        tokens, trailing_space = _tokenize_with_offsets(line)
        if not tokens:
            return CompletionResult(replace_start=len(line), matches=["NEW", "OLD"], append_space=True)
        if len(tokens) == 1 and not trailing_space:
            tok, s0, _ = tokens[0]
            matches = prefix_matches(tok, ["NEW", "OLD"])
            if not matches:
                return None
            return CompletionResult(replace_start=s0, matches=matches, append_space=True)
        return None

    return completer


def make_old_file_completer(simon: "SIMON") -> Completer:
    """Complete treenames at OLD FILE NAME--."""
    def completer(line: str) -> Optional[CompletionResult]:
        stripped = line.lstrip()
        lead = len(line) - len(stripped)
        return complete_dtss_treename(
            simon.fs,
            simon.user,
            simon.current_catalog,
            stripped,
            lead,
            catalogs_only=False,
        )

    return completer


def make_calculate_completer() -> Completer:
    """Complete functions & STOP/BYE inside CALCULATE mode."""
    def completer(line: str) -> Optional[CompletionResult]:
        m = re.search(r"([A-Za-z]+)$", line)
        if not m:
            if not line.strip():
                return CompletionResult(replace_start=len(line), matches=CALCULATE_TOKENS, append_space=False)
            return None
        matches = prefix_matches(m.group(1), CALCULATE_TOKENS)
        if not matches:
            return None
        return CompletionResult(replace_start=m.start(1), matches=matches, append_space=False)

    return completer


def make_dds_completer(studio: "DartmouthSynthSession") -> Completer:
    """Complete commands, studies, timbres, and parameters at DDS>."""
    from dtss.music import BUILTIN_STUDIES, TIMBRE_PRESETS

    def completer(line: str) -> Optional[CompletionResult]:
        tokens, trailing_space = _tokenize_with_offsets(line)
        if not tokens:
            return CompletionResult(replace_start=len(line), matches=DDS_COMMANDS, append_space=False)
        if len(tokens) == 1 and not trailing_space:
            tok0, s0, _ = tokens[0]
            matches = prefix_matches(tok0, DDS_COMMANDS)
            if not matches:
                return None
            no_arg = {"BYE", "CLEAR", "EXPLAIN", "HELP", "LIST", "PLAY", "PLOT", "PRESETS", "QUIT", "RENDER", "SCORE", "SPECTRUM", "STOP", "STUDIES", "WAVE"}
            return CompletionResult(
                replace_start=s0,
                matches=matches,
                append_space=(len(matches) == 1 and matches[0] not in no_arg),
            )

        verb = tokens[0][0].upper()
        cur_tok = "" if trailing_space else tokens[-1][0]
        cur_start = len(line) if trailing_space else tokens[-1][1]
        arg_count = len(tokens) - 1 if trailing_space else len(tokens) - 2
        if arg_count > 0:
            return None

        if verb == "STUDY":
            matches = prefix_matches(cur_tok, BUILTIN_STUDIES.keys())
            return CompletionResult(replace_start=cur_start, matches=matches) if matches else None
        if verb == "TIMBRE":
            matches = prefix_matches(cur_tok, TIMBRE_PRESETS.keys())
            return CompletionResult(replace_start=cur_start, matches=matches) if matches else None
        if verb == "SET":
            matches = prefix_matches(cur_tok, DDS_SET_PARAMS)
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=True) if matches else None
        if verb in ("LOAD", "STORE") and studio.fs is not None:
            return complete_dtss_treename(
                studio.fs,
                studio.user,
                studio.current_catalog,
                cur_tok,
                cur_start,
                catalogs_only=False,
            )
        return None

    return completer


def make_baker_completer() -> Completer:
    """Complete commands and subcommands inside the Baker Library BRS prompt."""
    def completer(line: str) -> Optional[CompletionResult]:
        tokens, trailing_space = _tokenize_with_offsets(line)
        if not tokens:
            return CompletionResult(replace_start=len(line), matches=BAKER_COMMANDS, append_space=False)
        if len(tokens) == 1 and not trailing_space:
            tok0, s0, _ = tokens[0]
            matches = prefix_matches(tok0, BAKER_COMMANDS)
            if not matches:
                return None
            no_arg = {"BYE", "EXIT", "HELP", "HISTORY", "OFFLINE", "QUIT", "SETS"}
            return CompletionResult(
                replace_start=s0,
                matches=matches,
                append_space=(len(matches) == 1 and matches[0] not in no_arg),
            )

        verb = tokens[0][0].upper()
        cur_tok = "" if trailing_space else tokens[-1][0]
        cur_start = len(line) if trailing_space else tokens[-1][1]
        arg_tokens = tokens[1:] if trailing_space else tokens[1:-1]

        if not arg_tokens:
            if verb in ("FIND", "F", "SEARCH", "S"):
                cands = ["AUTHOR", "CALL", "SUBJECT", "TITLE"]
            elif verb in ("DISPLAY", "D", "PRINT", "SHOW", "TYPE"):
                cands = ["ALL", "LONG", "MARC", "SHORT"]
            elif verb in ("BROWSE", "BRANCH", "BRANCHES"):
                cands = ["BAKER", "DANA", "FELDBERG", "KRESGE", "PADDOCK", "SANBORN", "SHERMAN"]
            elif verb in ("LIVE", "ONLINE"):
                cands = ["OFF", "ON"]
            elif verb == "SET":
                cands = ["YEAR"]
            else:
                return None
            matches = prefix_matches(cur_tok, cands)
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=True) if matches else None

        if verb == "SET" and len(arg_tokens) == 1 and arg_tokens[0][0].upper() == "YEAR":
            matches = prefix_matches(cur_tok, ["1979", "1980", "1981", "1982", "ALL"])
            return CompletionResult(replace_start=cur_start, matches=matches, append_space=False) if matches else None

        return None

    return completer


def _ge265_program_matches(prefix: str, sys_em: "GE265System") -> List[str]:
    lib_entries = [f"{name:<6}***" for name in sys_em.library_names()]
    saved = sorted(getattr(sys_em, "_saved_names", set()))
    all_entries = sorted(set(lib_entries + saved), key=str.upper)
    up = prefix.upper()
    if not up:
        return all_entries
    # Match against padded string OR bare library name so "PIE" matches "PIE   ***"
    out: List[str] = []
    for entry in all_entries:
        bare = entry[:-3].strip() if entry.endswith("***") else entry
        if entry.upper().startswith(up) or (not up.endswith("*") and bare.upper().startswith(up)):
            out.append(entry)
    return out


def make_ge265_completer(sys_em: "GE265System") -> Completer:
    """Create a heuristic host-side Tab completer for bare-metal 1965 GE-265."""
    def completer(line: str) -> Optional[CompletionResult]:
        prompt = getattr(sys_em, "last_prompt_text", "").upper()

        if "NEW PROBLEM NAME" in prompt or prompt.lstrip().startswith("?"):
            return None

        if "USER NUMBER" in prompt:
            stripped = line.lstrip()
            lead = len(line) - len(stripped)
            matches = prefix_matches(stripped, ["000001", "123456", "431882", "431887"])
            return CompletionResult(replace_start=lead, matches=matches) if matches else None

        if "SYSTEM" in prompt:
            stripped = line.lstrip()
            lead = len(line) - len(stripped)
            matches = prefix_matches(stripped, GE265_SYSTEMS)
            return CompletionResult(replace_start=lead, matches=matches) if matches else None

        if "NEW OR OLD" in prompt:
            stripped = line.lstrip()
            lead = len(line) - len(stripped)
            matches = prefix_matches(stripped, ["NEW", "OLD"])
            return CompletionResult(replace_start=lead, matches=matches) if matches else None

        if "OLD PROBLEM NAME" in prompt:
            stripped = line.lstrip()
            lead = len(line) - len(stripped)
            matches = _ge265_program_matches(stripped, sys_em)
            return CompletionResult(replace_start=lead, matches=matches) if matches else None

        # Command mode (READY. or similar)
        stripped = line.lstrip()
        if stripped and stripped[0].isdigit():
            return None

        tokens, trailing_space = _tokenize_with_offsets(line)
        if not tokens:
            return CompletionResult(replace_start=len(line), matches=GE265_COMMANDS, append_space=False)

        if len(tokens) == 1 and not trailing_space:
            tok0, s0, _ = tokens[0]
            matches = prefix_matches(tok0, GE265_COMMANDS)
            if not matches:
                return None
            no_arg = {"BYE", "CATALOG", "GOODBYE", "HELLO", "LIST", "LISTNH", "RUN", "RUNNH", "SAVE", "SCRATCH", "STOP"}
            return CompletionResult(
                replace_start=s0,
                matches=matches,
                append_space=(len(matches) == 1 and matches[0] not in no_arg),
            )

        verb = tokens[0][0].upper()
        cur_tok = "" if trailing_space else tokens[-1][0]
        cur_start = len(line) if trailing_space else tokens[-1][1]
        arg_tokens = tokens[1:] if trailing_space else tokens[1:-1]
        if arg_tokens:
            return None

        if verb in ("OLD", "UNSAVE"):
            matches = _ge265_program_matches(cur_tok, sys_em)
            return CompletionResult(replace_start=cur_start, matches=matches) if matches else None
        if verb == "SYSTEM":
            matches = prefix_matches(cur_tok, GE265_SYSTEMS)
            return CompletionResult(replace_start=cur_start, matches=matches) if matches else None

        return None

    return completer
