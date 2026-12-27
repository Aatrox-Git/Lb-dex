#!/usr/bin/env python3
"""Generate FireRed Expansion Pokedex data files from pokeemerald-decap-2 sources.

Run inside WSL (or wherever arm-none-eabi-cpp + python3 are available):
    python3 generate_dex.py [--repo /home/aatrox/decomps/pokeemerald-decap-2]
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

DEFAULT_REPO = "/home/aatrox/decomps/pokeemerald-decap-2"
HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
TEMPLATE_DATA_DIR = HERE.parent / "nulldex-main" / "data"

CPP_FLAGS = ["-P", "-DMODERN=1", "-DTESTING=0", "-DFIRERED", "-DTRUE=1", "-DFALSE=0", "-std=gnu17", "-I", "include", "-I", "src"]

PREAMBLE_CONSTANTS = r"""
#ifndef TRUE
#define TRUE 1
#endif
#ifndef FALSE
#define FALSE 0
#endif
#define _(x) "__STR__(" x ")"
#define COMPOUND_STRING(x) "__STR__(" x ")"
#include "metaprogram.h"
#undef COMPOUND_STRING_SIZE_LIMIT
#define COMPOUND_STRING_SIZE_LIMIT(str, limit) "__STR__(" str ")"
#include "constants/global.h"
#include "config/general.h"
#include "config/battle.h"
#include "config/pokemon.h"
#include "config/species_enabled.h"
#include "config/item.h"
#include "config/overworld.h"
#include "config/caps.h"
#include "config/wild_encounter.h"
#include "config/bxpy.h"
#include "constants/pokemon.h"
#include "constants/pokedex.h"
#include "constants/species.h"
#include "constants/moves.h"
#include "constants/abilities.h"
#include "constants/items.h"
#include "constants/tms_hms.h"
#include "constants/battle.h"
#include "constants/battle_move_effects.h"
#include "constants/region_map_sections.h"
#include "constants/form_change_types.h"
"""

FORM_SUFFIX_MAP = {
    "MEGA": "Mega",
    "MEGA_X": "Mega-X",
    "MEGA_Y": "Mega-Y",
    "MEGA_Z": "Mega-Z",
    "PRIMAL": "Primal",
    "ALOLA": "Alola",
    "GALAR": "Galar",
    "HISUI": "Hisui",
    "PALDEA": "Paldea",
    "GMAX": "Gmax",
    "ETERNAMAX": "Eternamax",
    "ORIGIN": "Origin",
    "THERIAN": "Therian",
    "SKY": "Sky",
    "BLACK": "Black",
    "WHITE": "White",
    "RESOLUTE": "Resolute",
    "PIROUETTE": "Pirouette",
    "BLADE": "Blade",
    "UNBOUND": "Unbound",
    "COMPLETE": "Complete",
    "10_POWER_CONSTRUCT": "10%",
    "10_AURA_BREAK": "10%",
    "50_POWER_CONSTRUCT": "Power-Construct",
    "POWER_CONSTRUCT": "Power-Construct",
    "ASH": "Ash",
    "BOND": "Bond",
    "DUSK": "Dusk",
    "DAWN": "Dawn",
    "DUSK_MANE": "Dusk-Mane",
    "DAWN_WINGS": "Dawn-Wings",
    "ULTRA": "Ultra",
    "CROWNED": "Crowned",
    "ICE_RIDER": "Ice",
    "SHADOW_RIDER": "Shadow",
    "ICE": "Ice",
    "SHADOW": "Shadow",
    "RAPID_STRIKE": "Rapid-Strike",
    "RAPID_STRIKE_GMAX": "Rapid-Strike-Gmax",
    "SINGLE_STRIKE": "",
    "SINGLE_STRIKE_GMAX": "Gmax",
    "AMPED_GMAX": "Gmax",
    "LOW_KEY_GMAX": "Low-Key-Gmax",
    "ZEN": "Zen",
    "ZEN_GALAR": "Galar-Zen",
    "MIDNIGHT": "Midnight",
    "DUSK_FORM": "Dusk",
    "SCHOOL": "School",
    "BUSTERED": "Busted",
    "BUSTED": "Busted",
    "NOICE": "Noice",
    "HANGED": "Hangry",
    "HANGRY": "Hangry",
    "BLOODMOON": "Bloodmoon",
    "HERO": "Hero",
    "TERASTAL": "Terastal",
    "STELLAR": "Stellar",
    "CORNERSTONE_MASK": "Cornerstone",
    "HEARTHFLAME_MASK": "Hearthflame",
    "WELLSPRING_MASK": "Wellspring",
    "TEAL_MASK": "Teal-Tera",
    "ETERNAL_FLOWER": "Eternal",
    "FAN": "Fan",
    "FROST": "Frost",
    "HEAT": "Heat",
    "MOW": "Mow",
    "WASH": "Wash",
    "SUNNY": "Sunny",
    "RAINY": "Rainy",
    "SNOWY": "Snowy",
    "SANDY": "Sandy",
    "TRASH": "Trash",
    "FEMALE": "F",
    "MALE": "M",
    "PAU": "Pa'u",
    "POM_POM": "Pom-Pom",
    "SENSU": "Sensu",
    "BAILE": "Baile",
    "LOW_KEY": "Low-Key",
    "AMPED": "Amped",
    "PALDEA_COMBAT": "Paldea-Combat",
    "PALDEA_BLAZE": "Paldea-Blaze",
    "PALDEA_AQUA": "Paldea-Aqua",
    "WHITE_STRIPED": "White-Striped",
    "APEX": "Apex",
    "THREE": "",
    "FOUR": "Four",
    "THREE_SEGMENT": "Three-Segment",
    "FAMILY_OF_THREE": "",
    "FAMILY_OF_FOUR": "Four",
    "NEUTRAL": "Neutral",
    "ACTIVE": "",
}

TYPE_NAME_MAP = {
    "TYPE_NORMAL": "Normal",
    "TYPE_FIGHTING": "Fighting",
    "TYPE_FLYING": "Flying",
    "TYPE_POISON": "Poison",
    "TYPE_GROUND": "Ground",
    "TYPE_ROCK": "Rock",
    "TYPE_BUG": "Bug",
    "TYPE_GHOST": "Ghost",
    "TYPE_STEEL": "Steel",
    "TYPE_FIRE": "Fire",
    "TYPE_WATER": "Water",
    "TYPE_GRASS": "Grass",
    "TYPE_ELECTRIC": "Electric",
    "TYPE_PSYCHIC": "Psychic",
    "TYPE_ICE": "Ice",
    "TYPE_DRAGON": "Dragon",
    "TYPE_DARK": "Dark",
    "TYPE_FAIRY": "Fairy",
    "TYPE_STELLAR": "Stellar",
    "TYPE_MYSTERY": "???",
    "TYPE_NONE": "???",
}

EGG_GROUP_MAP = {
    "EGG_GROUP_MONSTER": "Monster",
    "EGG_GROUP_WATER_1": "Water 1",
    "EGG_GROUP_BUG": "Bug",
    "EGG_GROUP_FLYING": "Flying",
    "EGG_GROUP_FIELD": "Field",
    "EGG_GROUP_FAIRY": "Fairy",
    "EGG_GROUP_GRASS": "Grass",
    "EGG_GROUP_HUMAN_LIKE": "Human-Like",
    "EGG_GROUP_WATER_3": "Water 3",
    "EGG_GROUP_MINERAL": "Mineral",
    "EGG_GROUP_AMORPHOUS": "Amorphous",
    "EGG_GROUP_WATER_2": "Water 2",
    "EGG_GROUP_DITTO": "Ditto",
    "EGG_GROUP_DRAGON": "Dragon",
    "EGG_GROUP_NO_EGGS_DISCOVERED": "Undiscovered",
    "EGG_GROUP_NONE": "Undiscovered",
}


def to_id(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def clean_decap(text: str) -> str:
    if not text:
        return ""
    text = text.replace("[", "").replace("]", "")
    text = text.replace("{PKMN}", "Pokémon")
    text = text.replace("{POKEBLOCK}", "Pokéblock")
    text = text.replace("{PLAYER}", "Player")
    text = re.sub(r"\{[A-Z0-9_]+\}", "", text)
    text = text.replace("\\n", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def run_cpp(repo: Path, snippet: str) -> str:
    proc = subprocess.run(
        ["arm-none-eabi-cpp", *CPP_FLAGS, "-"],
        input=snippet,
        text=True,
        capture_output=True,
        cwd=str(repo),
    )
    if proc.returncode != 0:
        raise RuntimeError(f"arm-none-eabi-cpp failed ({proc.returncode}):\n{proc.stderr[:2000]}")
    return proc.stdout


def extract_decap_string_literals(expr: str) -> str:
    """Extract concatenated C string literals inside __STR__(...) or raw quotes."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', expr)
    if not parts:
        return ""
    joined = "".join(bytes(p, "utf-8").decode("unicode_escape") for p in parts)
    # Remove wrapper prefix __STR__( if macro passed literal concatenation cleanly
    joined = re.sub(r"__STR__\((.*)\)$", r"\1", joined, flags=re.S)
    return clean_decap(joined)


def preprocess_raw_c_expr(expr: str) -> str:
    # Strip C comments and line continuations
    expr = re.sub(r"//[^\n]*", "", expr)
    expr = re.sub(r"/\*.*?\*/", "", expr, flags=re.S)
    return expr.strip()


def eval_c_int(expr: str, env: dict[str, int]) -> int | None:
    """Safely evaluate integer / ternary C expressions using known enum/define env."""
    expr = preprocess_raw_c_expr(expr)
    if not expr:
        return None
    # Strip casts like (u16), (const struct ...), etc.
    expr = re.sub(r"\(\s*(?:const\s+)?(?:u8|u16|u32|s8|s16|s32|int|bool8|bool32|enum\s+\w+)\s*\)", "", expr)
    # Convert C ternary a ? b : c into Python (b if a else c) for simple non-nested or chained ternaries
    # Replace C literals & ops
    expr = re.sub(r"\b(\d+)[uUlL]+\b", r"\1", expr)
    expr = expr.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
    # Note: keep != intact
    expr = expr.replace(" not =", " != ")

    # Iteratively resolve ternary from innermost/rightmost
    def replace_ternary(s: str) -> str:
        # Tokenize ? and : respecting parentheses
        def helper(sub: str) -> str:
            depth = 0
            q_idx = -1
            for i, ch in enumerate(sub):
                if ch in "([{":
                    depth += 1
                elif ch in ")]}":
                    depth -= 1
                elif depth == 0 and ch == "?" and q_idx == -1:
                    q_idx = i
            if q_idx == -1:
                return sub
            depth = 0
            c_idx = -1
            for i in range(q_idx + 1, len(sub)):
                ch = sub[i]
                if ch in "([{":
                    depth += 1
                elif ch in ")]}":
                    depth -= 1
                elif depth == 0 and ch == ":":
                    c_idx = i
                    break
            if c_idx == -1:
                return sub
            cond = sub[:q_idx].strip()
            t_br = helper(sub[q_idx + 1 : c_idx].strip())
            f_br = helper(sub[c_idx + 1 :].strip())
            return f"({t_br} if ({cond}) else {f_br})"

        # Also handle inside parentheses
        out = helper(s)
        return out

    # Replace min(a, b) / max(a, b)
    py_expr = replace_ternary(expr)
    # Resolve parenthesized ternary subexpressions too
    for _ in range(4):
        new_expr = re.sub(r"\(([^()]*\?[^()]*:[^()]*)\)", lambda m: f"({replace_ternary(m.group(1))})", py_expr)
        if new_expr == py_expr:
            break
        py_expr = new_expr

    # Replace / with // only if all ints, wait: PERCENT_FEMALE(12.5) uses float 12.5!
    # Handle integer division inside ((percent * 255) / 100) by keeping / and int() if UQ_4_12
    safe_env: dict[str, Any] = {
        "__builtins__": {},
        "min": min,
        "max": max,
        "TRUE": 1,
        "FALSE": 0,
        "true": 1,
        "false": 0,
        "UQ_4_12": lambda x: int(round(x * 4096)),
    }
    safe_env.update(env)
    try:
        val = eval(py_expr, safe_env, {})
        if isinstance(val, bool):
            return 1 if val else 0
        if isinstance(val, (int, float)):
            return int(val)
    except Exception:
        return None
    return None


def parse_enums_and_defines(repo: Path) -> dict[str, int]:
    """Parse preprocessed constants headers + direct #defines into a constant dictionary."""
    const_files = [
        "include/constants/global.h",
        "include/config/general.h",
        "include/config/battle.h",
        "include/config/pokemon.h",
        "include/config/species_enabled.h",
        "include/config/item.h",
        "include/config/overworld.h",
        "include/config/caps.h",
        "include/config/wild_encounter.h",
        "include/config/bxpy.h",
        "include/constants/pokemon.h",
        "include/constants/pokedex.h",
        "include/constants/species.h",
        "include/constants/moves.h",
        "include/constants/abilities.h",
        "include/constants/items.h",
        "include/constants/battle.h",
        "include/constants/battle_move_effects.h",
        "include/constants/region_map_sections.h",
        "include/constants/form_change_types.h",
    ]
    env: dict[str, int] = {"TRUE": 1, "FALSE": 0, "FIRERED": 1, "MODERN": 1}

    # First run cpp with -dM to collect all active macro constants!
    src = "\n".join(f'#include "{f}"' for f in const_files) + "\n"
    proc_dm = subprocess.run(
        ["arm-none-eabi-cpp", "-dM", "-DMODERN=1", "-DTESTING=0", "-DFIRERED", "-std=gnu17", "-I", "include", "-I", "src", "-"],
        input=src,
        text=True,
        capture_output=True,
        cwd=str(repo),
        check=True,
    )
    pending_macros: list[tuple[str, str]] = []
    for line in proc_dm.stdout.splitlines():
        m = re.match(r"^#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+(.+)$", line)
        if m:
            name, body = m.group(1), m.group(2).strip()
            if "(" not in line.split(name, 1)[1][:1]:
                pending_macros.append((name, body))

    # Multi-pass resolve simple macro constants
    for _ in range(5):
        changed = False
        for name, body in pending_macros:
            if name in env:
                continue
            v = eval_c_int(body, env)
            if v is not None:
                env[name] = v
                changed = True
        if not changed:
            break

    # Now preprocess enums (handling __attribute__((...)) modifiers)
    pp_enums = run_cpp(repo, src)
    for m in re.finditer(r"\benum\b[^{;]*\{(.*?)\}", pp_enums, flags=re.S):
        body = m.group(1)
        cur = 0
        for item in body.split(","):
            item = item.strip()
            if not item:
                continue
            if "=" in item:
                k, val_expr = item.split("=", 1)
                k = k.strip()
                v = eval_c_int(val_expr.strip(), env)
                if v is not None:
                    cur = v
                env[k] = cur
                cur += 1
            else:
                k = item.split()[0].strip()
                if re.match(r"^[A-Za-z_]\w*$", k):
                    env[k] = cur
                    cur += 1

    # Re-resolve any macros that referenced enums
    for _ in range(4):
        changed = False
        for name, body in pending_macros:
            if name in env:
                continue
            v = eval_c_int(body, env)
            if v is not None:
                env[name] = v
                changed = True
        if not changed:
            break
    return env


def split_top_level_args(text: str, sep: str = ",") -> list[str]:
    """Split C text by `sep` at brace/paren/bracket depth 0, ignoring quoted strings."""
    out: list[str] = []
    buf: list[str] = []
    depth = 0
    in_str = False
    escape = False
    for ch in text:
        if in_str:
            buf.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            buf.append(ch)
            continue
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        elif ch == sep and depth == 0:
            item = "".join(buf).strip()
            if item:
                out.append(item)
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def find_matching_brace(text: str, start: int) -> int:
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError(f"Unmatched brace starting at {start}")


def parse_designated_array(pp_text: str, array_name: str) -> dict[str, dict[str, str]]:
    """Parse `const struct Foo array_name[...] = { [KEY] = { .field = val, ... }, ... };`"""
    m = re.search(rf"\b{re.escape(array_name)}\b(?:\s*\[[^\]]*\])?\s*=\s*\{{", pp_text)
    if not m:
        raise ValueError(f"Could not find array {array_name}")
    start_brace = pp_text.index("{", m.start())
    end_brace = find_matching_brace(pp_text, start_brace)
    body = pp_text[start_brace + 1 : end_brace]

    entries: dict[str, dict[str, str]] = {}
    i = 0
    n = len(body)
    while i < n:
        # Skip whitespace / commas
        while i < n and body[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        if body[i] == "[":
            close_b = body.index("]", i)
            key = body[i + 1 : close_b].strip()
            i = body.index("{", close_b)
            block_end = find_matching_brace(body, i)
            block = body[i + 1 : block_end]
            entries[key] = parse_struct_fields(block)
            i = block_end + 1
        else:
            # Unexpected token, advance to next '['
            nxt = body.find("[", i + 1)
            if nxt == -1:
                break
            i = nxt
    return entries


def parse_struct_fields(block: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for item in split_top_level_args(block, ","):
        # Handle occasional concatenated fields lacking commas? Look for leading `.field = `
        m = re.match(r"^\.([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", item, flags=re.S)
        if m:
            fields[m.group(1)] = m.group(2).strip()
        else:
            # Edge case: maybe previous macro had no trailing comma (like SHADOW/FOOTPRINT in species_info)
            # Split by top-level `.identifier =`!
            parts = split_missing_commas(item)
            for k, v in parts:
                fields[k] = v
    return fields


def split_missing_commas(chunk: str) -> list[tuple[str, str]]:
    """Handle macro expansions that omit trailing commas between `.field = val` assignments."""
    results: list[tuple[str, str]] = []
    # Find `.ident =` at brace/paren depth 0
    positions: list[tuple[int, int, str]] = []
    depth = 0
    in_str = False
    esc = False
    i = 0
    n = len(chunk)
    while i < n:
        ch = chunk[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            i += 1
            continue
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        elif depth == 0 and ch == ".":
            m = re.match(r"\.([A-Za-z_][A-Za-z0-9_]*)\s*=", chunk[i:])
            if m:
                positions.append((i, i + m.end(), m.group(1)))
                i += m.end()
                continue
        i += 1
    for idx, (s_pos, v_start, name) in enumerate(positions):
        v_end = positions[idx + 1][0] if idx + 1 < len(positions) else n
        val = chunk[v_start:v_end].strip().rstrip(",").strip()
        results.append((name, val))
    return results


def load_template_refs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Load optional Showdown metadata from nulldex-main for fallback icons/shortDesc."""
    def load_js(path: Path, var_name: str) -> dict[str, Any]:
        if not path.is_file():
            return {}
        txt = path.read_text(encoding="utf-8", errors="ignore")
        if var_name + " =" not in txt:
            return {}
        raw = txt.split(var_name + " =", 1)[1].strip().rstrip(";")
        raw = re.sub(r",(\s*[}\]])", r"\1", raw)
        return json.loads(raw)

    return (
        load_js(TEMPLATE_DATA_DIR / "species.js", "exports.BattlePokedex"),
        load_js(TEMPLATE_DATA_DIR / "moves.js", "exports.BattleMovedex"),
        load_js(TEMPLATE_DATA_DIR / "abilities.js", "exports.BattleAbilities"),
        load_js(TEMPLATE_DATA_DIR / "items.js", "exports.BattleItems"),
    )


def parse_named_static_arrays(pp_text: str) -> dict[str, str]:
    """Extract `static const ... name[] = { ... };` blocks."""
    out: dict[str, str] = {}
    for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\[\s*\]\s*=\s*\{", pp_text):
        name = m.group(1)
        start = pp_text.index("{", m.start())
        end = find_matching_brace(pp_text, start)
        out[name] = pp_text[start + 1 : end]
    return out


def parse_shared_dex_texts(repo: Path) -> dict[str, str]:
    p = repo / "src/data/pokemon/species_info/shared_dex_text.h"
    src = f"{PREAMBLE_CONSTANTS}\n#include \"data/pokemon/species_info/shared_dex_text.h\"\n"
    pp = run_cpp(repo, src)
    out: dict[str, str] = {}
    for m in re.finditer(r"\b(g\w+PokedexText)\s*\[\s*\]\s*=\s*(.*?);", pp, flags=re.S):
        out[m.group(1)] = extract_decap_string_literals(m.group(2))
    return out


def derive_species_identity(
    spec_const: str,
    raw_name: str,
    base_species_const: str | None,
    ref_species: dict[str, Any],
) -> tuple[str, str, str]:
    """Return (showdown_name, baseSpecies, forme) for a SPECIES_* constant."""
    # Canonical Showdown base species whose first form in Expansion carries a form suffix
    showdown_base_consts = {
        "SPECIES_URSHIFU_SINGLE_STRIKE": ("Urshifu", "Urshifu", ""),
        "SPECIES_XERNEAS_ACTIVE": ("Xerneas", "Xerneas", ""),
        "SPECIES_ORICORIO_BAILE": ("Oricorio", "Oricorio", ""),
        "SPECIES_TOXTRICITY_AMPED": ("Toxtricity", "Toxtricity", ""),
        "SPECIES_EISCUE_ICE": ("Eiscue", "Eiscue", ""),
        "SPECIES_ZACIAN_HERO": ("Zacian", "Zacian", ""),
        "SPECIES_ZAMAZENTA_HERO": ("Zamazenta", "Zamazenta", ""),
        "SPECIES_MAUSHOLD_THREE": ("Maushold", "Maushold", ""),
        "SPECIES_MAUSHOLD_FAMILY_OF_FOUR": ("Maushold", "Maushold", ""),
        "SPECIES_ZYGARDE_50_AURA_BREAK": ("Zygarde", "Zygarde", ""),
    }
    if spec_const in showdown_base_consts:
        return showdown_base_consts[spec_const]

    const_id = to_id(spec_const.removeprefix("SPECIES_"))
    if const_id in ref_species:
        ref = ref_species[const_id]
        name = ref["name"]
        return name, ref.get("baseSpecies", name), ref.get("forme", "")

    if base_species_const and base_species_const != spec_const:
        # Determine canonical base prefix (e.g. SPECIES_URSHIFU_ instead of SPECIES_URSHIFU_SINGLE_STRIKE_)
        base_id = to_id(base_species_const.removeprefix("SPECIES_"))
        if base_species_const in showdown_base_consts:
            base_name = showdown_base_consts[base_species_const][1]
        elif base_id in ref_species:
            base_name = ref_species[base_id].get("baseSpecies", ref_species[base_id]["name"])
        else:
            base_name = raw_name

        # Compute clean suffix by stripping SPECIES_<BASE> prefix
        base_upper = re.sub(r"[^A-Z0-9]+", "_", base_name.upper()).strip("_")
        if spec_const.startswith(base_species_const + "_"):
            suf = spec_const[len(base_species_const) + 1 :]
        elif spec_const.startswith("SPECIES_" + base_upper + "_"):
            suf = spec_const[len("SPECIES_" + base_upper + "_") :]
        else:
            suf = spec_const.removeprefix("SPECIES_")

        forme = FORM_SUFFIX_MAP.get(suf)
        if forme is None:
            forme = "-".join(part.capitalize() for part in suf.split("_") if part)
        full_name = f"{base_name}-{forme}" if forme else base_name
        return full_name, base_name, forme

    for suf, forme in sorted(FORM_SUFFIX_MAP.items(), key=lambda x: -len(x[0])):
        tag = "_" + suf
        if spec_const.endswith(tag) and spec_const != "SPECIES_" + suf:
            full_name = f"{raw_name}-{forme}" if forme else raw_name
            return full_name, raw_name, forme

    return raw_name, raw_name, ""


def build_typechart(repo: Path, env: dict[str, int]) -> dict[str, Any]:
    ref_tc_path = TEMPLATE_DATA_DIR / "typechart.js"
    ref_tc: dict[str, Any] = {}
    if ref_tc_path.is_file():
        raw = ref_tc_path.read_text(encoding="utf-8").split("exports.BattleTypeChart =", 1)[1].strip().rstrip(";")
        raw = re.sub(r",(\s*[}\]])", r"\1", raw)
        ref_tc = json.loads(raw)

    src = f"{PREAMBLE_CONSTANTS}\n#define uq4_12_t int\n#include \"data/types_info.h\"\n"
    pp = run_cpp(repo, src)

    # Parse gTypeEffectivenessTable
    m = re.search(r"gTypeEffectivenessTable\s*\[[^\]]+\]\s*\[[^\]]+\]\s*=\s*\{", pp)
    if not m:
        return ref_tc
    start = pp.index("{", m.start())
    end = find_matching_brace(pp, start)
    table_body = pp[start + 1 : end]

    type_cols = [
        "NONE", "Normal", "Fighting", "Flying", "Poison", "Ground", "Rock", "Bug",
        "Ghost", "Steel", "MYSTERY", "Fire", "Water", "Grass", "Electric",
        "Psychic", "Ice", "Dragon", "Dark", "Fairy", "Stellar",
    ]
    # atk -> def -> mult
    eff_matrix: dict[str, dict[str, int]] = {}
    for row_str in split_top_level_args(table_body, ","):
        rm = re.match(r"^\[TYPE_([A-Z0-9_]+)\]\s*=\s*\{(.*)\}$", row_str.strip(), flags=re.S)
        if not rm:
            continue
        atk_const = "TYPE_" + rm.group(1)
        atk_name = TYPE_NAME_MAP.get(atk_const)
        if not atk_name or atk_name == "???":
            continue
        cells = split_top_level_args(rm.group(2), ",")
        eff_matrix[atk_name] = {}
        for idx, cell_expr in enumerate(cells):
            if idx >= len(type_cols):
                break
            def_name = type_cols[idx]
            if def_name in ("NONE", "MYSTERY"):
                continue
            val = eval_c_int(cell_expr, env)
            if val is None:
                val = 4096
            # Convert UQ_4_12 multiplier to Showdown damageTaken code: 0=1x, 1=2x, 2=0.5x, 3=0x
            if val == 0:
                code = 3
            elif val > 4096:
                code = 1
            elif val < 4096:
                code = 2
            else:
                code = 0
            eff_matrix[atk_name][def_name] = code

    out_tc: dict[str, Any] = {}
    all_types = sorted([t for t in type_cols if t not in ("NONE", "MYSTERY")])
    for def_t in all_types:
        tid = to_id(def_t)
        base_entry = dict(ref_tc.get(tid, {}))
        dmg_taken = dict(base_entry.get("damageTaken", {}))
        for atk_t in all_types:
            if atk_t in eff_matrix and def_t in eff_matrix[atk_t]:
                dmg_taken[atk_t] = eff_matrix[atk_t][def_t]
        base_entry["damageTaken"] = dmg_taken
        out_tc[tid] = base_entry
    return out_tc


def build_abilities(repo: Path, env: dict[str, int], ref_abilities: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    src = f"{PREAMBLE_CONSTANTS}\nstruct AbilityInfo {{ const char *name; const char *description; int aiRating; int cantBeSwapped; int cantBeTraced; int cantBeSuppressed; int cantBeOverwritten; int breakable; int failsOnImposter; }};\n#include \"data/abilities.h\"\n"
    pp = run_cpp(repo, src)
    raw = parse_designated_array(pp, "gAbilitiesInfo")

    abilities: dict[str, Any] = {}
    const_to_name: dict[str, str] = {}
    for ab_const, fields in raw.items():
        if ab_const == "ABILITY_NONE":
            const_to_name[ab_const] = ""
            continue
        name = extract_decap_string_literals(fields.get("name", ""))
        if not name or name.startswith("-"):
            const_to_name[ab_const] = ""
            continue
        const_to_name[ab_const] = name
        aid = to_id(name)
        desc = extract_decap_string_literals(fields.get("description", ""))
        ref = ref_abilities.get(aid, {})
        num = env.get(ab_const, ref.get("num", 0))
        ai_rating = eval_c_int(fields.get("aiRating", "0"), env)
        rating = ref.get("rating", round(ai_rating / 2.0, 1) if ai_rating is not None else 0)
        flags: dict[str, int] = dict(ref.get("flags", {}))
        if eval_c_int(fields.get("breakable", "0"), env) == 1:
            flags["breakable"] = 1
        if eval_c_int(fields.get("cantBeSuppressed", "0"), env) == 1:
            flags["cantsuppress"] = 1
        if eval_c_int(fields.get("cantBeTraced", "0"), env) == 1:
            flags["notrace"] = 1
        short_desc = ref.get("shortDesc") or desc
        entry: dict[str, Any] = {
            "name": name,
            "num": num,
            "rating": rating,
            "flags": flags,
            "desc": ref.get("desc") if ref.get("desc") and desc == short_desc else desc,
            "shortDesc": desc if desc else short_desc,
        }
        # Prefer C description as shortDesc & full desc when customized
        if desc:
            entry["shortDesc"] = desc
            if not entry["desc"] or desc != ref.get("shortDesc"):
                entry["desc"] = desc
        abilities[aid] = entry
    return abilities, const_to_name


def build_moves(repo: Path, env: dict[str, int], ref_moves: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    src = f"{PREAMBLE_CONSTANTS}\n#include \"data/moves_info.h\"\n"
    pp = run_cpp(repo, src)
    raw = parse_designated_array(pp, "gMovesInfo")

    moves: dict[str, Any] = {}
    const_to_name: dict[str, str] = {}
    cat_map = {
        env.get("DAMAGE_CATEGORY_PHYSICAL", 0): "Physical",
        env.get("DAMAGE_CATEGORY_SPECIAL", 1): "Special",
        env.get("DAMAGE_CATEGORY_STATUS", 2): "Status",
    }
    no_protect_targets = {
        "TARGET_USER",
        "TARGET_USER_OR_ALLY",
        "TARGET_USER_AND_ALLIES",
        "TARGET_FIELD",
        "TARGET_OPPONENTS_FIELD",
        "TARGET_ALLY",
        "TARGET_FOES_AND_ALLY",
    }
    for mv_const, fields in raw.items():
        if mv_const == "MOVE_NONE":
            continue
        name = extract_decap_string_literals(fields.get("name", ""))
        if not name or name == "-":
            continue
        const_to_name[mv_const] = name
        mid = to_id(name)
        ref = ref_moves.get(mid, {})
        num = env.get(mv_const, ref.get("num", 0))
        desc = extract_decap_string_literals(fields.get("description", ""))

        power = eval_c_int(fields.get("power", "0"), env)
        if power is None:
            power = ref.get("basePower", 0)
        pp_val = eval_c_int(fields.get("pp", "0"), env)
        if pp_val is None:
            pp_val = ref.get("pp", 0)
        acc_val = eval_c_int(fields.get("accuracy", "0"), env)
        accuracy: int | bool
        if acc_val is None:
            accuracy = ref.get("accuracy", 100)
        elif acc_val == 0:
            accuracy = True
        else:
            accuracy = acc_val

        prio = eval_c_int(fields.get("priority", "0"), env)
        if prio is None:
            prio = 0

        type_raw = fields.get("type", "TYPE_NORMAL")
        type_num = eval_c_int(type_raw, env)
        move_type = "Normal"
        for k, v in TYPE_NAME_MAP.items():
            if env.get(k) == type_num:
                move_type = v
                break

        cat_num = eval_c_int(fields.get("category", "DAMAGE_CATEGORY_STATUS"), env)
        category = cat_map.get(cat_num, "Status")

        flags: dict[str, int] = {}
        target_str = fields.get("target", "")
        if not eval_c_int(fields.get("ignoresProtect", "0"), env) and target_str not in no_protect_targets:
            flags["protect"] = 1
        if not eval_c_int(fields.get("mirrorMoveBanned", "0"), env):
            flags["mirror"] = 1
        if eval_c_int(fields.get("makesContact", "0"), env):
            flags["contact"] = 1
        if eval_c_int(fields.get("soundMove", "0"), env):
            flags["sound"] = 1
        if eval_c_int(fields.get("punchingMove", "0"), env):
            flags["punch"] = 1
        if eval_c_int(fields.get("bitingMove", "0"), env):
            flags["bite"] = 1
        if eval_c_int(fields.get("slicingMove", "0"), env):
            flags["slicing"] = 1
        if eval_c_int(fields.get("ballisticMove", "0"), env):
            flags["bullet"] = 1
        if eval_c_int(fields.get("pulseMove", "0"), env):
            flags["pulse"] = 1
        if eval_c_int(fields.get("windMove", "0"), env):
            flags["wind"] = 1
        if eval_c_int(fields.get("powderMove", "0"), env):
            flags["powder"] = 1
        if eval_c_int(fields.get("healingMove", "0"), env):
            flags["heal"] = 1
        if eval_c_int(fields.get("snatchAffected", "0"), env):
            flags["snatch"] = 1
        if eval_c_int(fields.get("magicCoatAffected", "0"), env):
            flags["reflectable"] = 1
        if eval_c_int(fields.get("ignoresSubstitute", "0"), env):
            flags["bypasssub"] = 1
        if eval_c_int(fields.get("thawsUser", "0"), env):
            flags["defrost"] = 1
        if eval_c_int(fields.get("cantUseTwice", "0"), env):
            flags["cantusetwice"] = 1

        entry: dict[str, Any] = {
            "num": num,
            "flags": flags,
            "name": name,
            "basePower": power,
            "type": move_type,
            "accuracy": accuracy,
            "pp": pp_val,
            "priority": prio,
            "category": category,
            "desc": desc or ref.get("desc", ""),
            "shortDesc": desc or ref.get("shortDesc", ""),
        }
        crit_stage = eval_c_int(fields.get("criticalHitStage", "0"), env)
        if eval_c_int(fields.get("alwaysCriticalHit", "0"), env):
            entry["willCrit"] = True
        elif crit_stage and crit_stage > 0:
            entry["critRatio"] = crit_stage + 1
        if ref.get("contestType"):
            entry["contestType"] = ref["contestType"]

        # Avoid overwriting an already-populated move if a Max/Z duplicate shares normalized id
        if mid not in moves:
            moves[mid] = entry
    return moves, const_to_name


def build_items(repo: Path, env: dict[str, int], ref_items: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    src = f"{PREAMBLE_CONSTANTS}\n#include \"data/items.h\"\n"
    pp = run_cpp(repo, src)
    raw = parse_designated_array(pp, "gItemsInfo")

    items: dict[str, Any] = {}
    const_to_name: dict[str, str] = {}
    for it_const, fields in raw.items():
        if it_const == "ITEM_NONE":
            continue
        name = extract_decap_string_literals(fields.get("name", ""))
        if not name or "?" in name and set(name) == {"?"}:
            continue
        const_to_name[it_const] = name
        iid = to_id(name)
        ref = ref_items.get(iid, {})
        desc = extract_decap_string_literals(fields.get("description", ""))
        num = env.get(it_const, ref.get("num", 0))
        entry: dict[str, Any] = {
            "name": name,
            "spritenum": ref.get("spritenum", 0),
            "num": num,
            "gen": ref.get("gen", 9),
            "desc": desc or ref.get("desc", ""),
        }
        fling_bp = eval_c_int(fields.get("flingPower", "0"), env)
        if fling_bp and fling_bp > 0:
            entry["fling"] = {"basePower": fling_bp}
        elif "fling" in ref:
            entry["fling"] = ref["fling"]
        if "megaStone" in ref:
            entry["megaStone"] = ref["megaStone"]
        if "megaEvolves" in ref:
            entry["megaEvolves"] = ref["megaEvolves"]
        if "itemUser" in ref:
            entry["itemUser"] = ref["itemUser"]
        items[iid] = entry
    return items, const_to_name


def build_learnsets(
    repo: Path,
    move_names: dict[str, str],
) -> tuple[dict[str, dict[str, list[str]]], dict[str, str]]:
    """Parse level_up_learnsets/gen_9.h, teachable_learnsets.h, egg_moves.h, tutor_moves.h."""
    # Parse TMs / HMs from constants/tms_hms.h
    tm_hm_text = (repo / "include/constants/tms_hms.h").read_text(encoding="utf-8")
    tm_hm_moves: set[str] = set()
    for m in re.finditer(r"F\(([A-Z0-9_]+)\)", tm_hm_text):
        tm_hm_moves.add("MOVE_" + m.group(1))

    # Parse Tutor moves strictly from gTutorMoves[] in src/data/tutor_moves.h
    tutor_moves: set[str] = set()
    tutor_path = repo / "src/data/tutor_moves.h"
    if tutor_path.is_file():
        tutor_pp = run_cpp(repo, f"{PREAMBLE_CONSTANTS}\n#include \"data/tutor_moves.h\"\n")
        tutor_arrays = parse_named_static_arrays(tutor_pp)
        tutor_body = tutor_arrays.get("gTutorMoves", "")
        for m in re.finditer(r"\bMOVE_[A-Z0-9_]+\b", tutor_body):
            mv = m.group(0)
            if mv != "MOVE_UNAVAILABLE":
                tutor_moves.add(mv)

    # Preprocess gen_9.h, teachable_learnsets.h, egg_moves.h
    lvl_src = f"{PREAMBLE_CONSTANTS}\n#define LEVEL_UP_MOVE(lvl, moveLearned) {{lvl, moveLearned}}\n#define LEVEL_UP_END {{0xFFFF, 0}}\n#include \"data/pokemon/level_up_learnsets/gen_9.h\"\n"
    lvl_arrays = parse_named_static_arrays(run_cpp(repo, lvl_src))

    teach_src = f"{PREAMBLE_CONSTANTS}\n#include \"data/pokemon/teachable_learnsets.h\"\n"
    teach_arrays = parse_named_static_arrays(run_cpp(repo, teach_src))

    egg_src = f"{PREAMBLE_CONSTANTS}\n#include \"data/pokemon/egg_moves.h\"\n"
    egg_arrays = parse_named_static_arrays(run_cpp(repo, egg_src))

    # Build lookup by C symbol name -> parsed entries
    parsed_lvl: dict[str, list[tuple[int, str]]] = {}
    for sym, body in lvl_arrays.items():
        moves_list: list[tuple[int, str]] = []
        # gen_9.h expands LEVEL_UP_MOVE(lvl, move) to {.move = move, .level = lvl}
        for elem in split_top_level_args(body, ","):
            m_desig = re.search(r"\.move\s*=\s*(MOVE_[A-Z0-9_]+)\s*,\s*\.level\s*=\s*(\d+)", elem)
            m_desig_rev = re.search(r"\.level\s*=\s*(\d+)\s*,\s*\.move\s*=\s*(MOVE_[A-Z0-9_]+)", elem)
            m_pos = re.match(r"^\{\s*(\d+)\s*,\s*(MOVE_[A-Z0-9_]+)\s*\}$", elem.strip())
            if m_desig:
                mv, lvl = m_desig.group(1), int(m_desig.group(2))
            elif m_desig_rev:
                lvl, mv = int(m_desig_rev.group(1)), m_desig_rev.group(2)
            elif m_pos:
                lvl, mv = int(m_pos.group(1)), m_pos.group(2)
            else:
                continue
            if mv in move_names:
                moves_list.append((lvl, to_id(move_names[mv])))
        parsed_lvl[sym] = moves_list

    parsed_teach: dict[str, list[str]] = {}
    for sym, body in teach_arrays.items():
        parsed_teach[sym] = [m.group(0) for m in re.finditer(r"\bMOVE_[A-Z0-9_]+\b", body) if m.group(0) != "MOVE_UNAVAILABLE"]

    parsed_egg: dict[str, list[str]] = {}
    for sym, body in egg_arrays.items():
        parsed_egg[sym] = [m.group(0) for m in re.finditer(r"\bMOVE_[A-Z0-9_]+\b", body) if m.group(0) != "MOVE_UNAVAILABLE"]

    return {
        "level": parsed_lvl,
        "teach": parsed_teach,
        "egg": parsed_egg,
        "tm_hm_moves": tm_hm_moves,
        "tutor_moves": tutor_moves,
    }, {}


def format_evo_entry(
    evo_method_expr: str,
    param_expr: str,
    target_spec_const: str,
    cond_expr: str | None,
    env: dict[str, int],
    item_names: dict[str, str],
    move_names: dict[str, str],
    species_const_to_name: dict[str, str],
    mapsec_names: dict[str, str],
) -> dict[str, Any]:
    """Convert pokeemerald-expansion Evolution struct + CONDITIONS into Porydex evo dict."""
    method_val = eval_c_int(evo_method_expr, env)
    param_val = eval_c_int(param_expr, env)
    info: dict[str, Any] = {}

    cond_notes: list[str] = []
    if cond_expr:
        # Parse {IF_..., param} pairs inside CONDITIONS(...) -> ((const struct EvolutionParam[]) { {IF_..., val}, ... })
        for cm in re.finditer(r"\{\s*(IF_[A-Z0-9_]+)\s*,\s*([^}]+)\}", cond_expr):
            if_name = cm.group(1)
            if_param = cm.group(2).strip()
            if if_name == "IF_MIN_FRIENDSHIP":
                if not info.get("evoType"):
                    info["evoType"] = "levelFriendship"
            elif if_name == "IF_HOLD_ITEM":
                item_n = item_names.get(if_param, if_param.removeprefix("ITEM_").replace("_", " ").title())
                info["evoItem"] = item_n
                info["evoType"] = "tradeItem" if method_val == env.get("EVO_TRADE") else "levelHold"
            elif if_name == "IF_KNOWS_MOVE":
                mv_n = move_names.get(if_param, if_param.removeprefix("MOVE_").replace("_", " ").title())
                info["evoType"] = "levelMove"
                info["evoMove"] = mv_n
            elif if_name in ("IF_IN_MAPSEC", "IF_IN_MAP"):
                loc_n = mapsec_names.get(if_param, if_param.removeprefix("MAPSEC_").removeprefix("MAP_").replace("_", " ").title())
                info["evoType"] = "levelMap"
                info["evoMap"] = loc_n
            elif if_name == "IF_SPECIES_IN_PARTY":
                sp_n = species_const_to_name.get(if_param, if_param.removeprefix("SPECIES_").replace("_", " ").title())
                info["evoType"] = "levelParty"
                info["evoSpecies"] = sp_n
            elif if_name == "IF_TRADE_PARTNER_SPECIES":
                sp_n = species_const_to_name.get(if_param, if_param.removeprefix("SPECIES_").replace("_", " ").title())
                info["evoType"] = "tradeSpecies"
                info["evoSpecies"] = sp_n
            elif if_name == "IF_TIME":
                if "DAY" in if_param:
                    cond_notes.append("during the day")
                elif "NIGHT" in if_param:
                    cond_notes.append("at night")
                elif "DUSK" in if_param:
                    cond_notes.append("at dusk")
                else:
                    cond_notes.append(f"at {if_param.removeprefix('TIME_').lower()}")
            elif if_name == "IF_GENDER":
                cond_notes.append("female" if "FEMALE" in if_param else "male")
            elif if_name == "IF_ATK_GT_DEF":
                cond_notes.append("with Attack > Defense")
            elif if_name == "IF_ATK_LT_DEF":
                cond_notes.append("with Attack < Defense")
            elif if_name == "IF_ATK_EQ_DEF":
                cond_notes.append("with Attack = Defense")
            elif if_name == "IF_WEATHER":
                cond_notes.append("in rain")
            elif if_name == "IF_KNOWS_MOVE_TYPE":
                cond_notes.append(f"knowing a {TYPE_NAME_MAP.get(if_param, if_param)} move")
            elif if_name == "IF_TYPE_IN_PARTY":
                cond_notes.append(f"with a {TYPE_NAME_MAP.get(if_param, if_param)} Pokémon in party")
            elif if_name == "IF_CRITICAL_HITS_GE":
                cond_notes.append(f"after {if_param} crits in one battle")
            elif if_name == "IF_RECOIL_DAMAGE_GE":
                cond_notes.append(f"after taking {if_param} recoil damage")
            elif if_name == "IF_USED_MOVE_X_TIMES":
                cond_notes.append("after using signature move 20 times")
            elif if_name == "IF_MIN_BEAUTY":
                cond_notes.append("with high Beauty")
            elif if_name in ("IF_PID_UPPER_MODULO_10_GT", "IF_PID_UPPER_MODULO_10_LT", "IF_PID_UPPER_MODULO_10_EQ"):
                cond_notes.append("based on personality")

    if method_val == env.get("EVO_ITEM"):
        info["evoType"] = "useItem"
        info["evoItem"] = item_names.get(param_expr.strip(), param_expr.strip())
    elif method_val == env.get("EVO_TRADE"):
        if "evoType" not in info:
            info["evoType"] = "trade"
    elif method_val == env.get("EVO_SCRIPT_TRIGGER"):
        info["evoType"] = "other"
        if param_val == env.get("EVO_TRIGGER_DARK_SCROLL"):
            info["evoCondition"] = "Tower of Darkness / Scroll of Darkness"
        elif param_val == env.get("EVO_TRIGGER_WATER_SCROLL"):
            info["evoCondition"] = "Tower of Waters / Scroll of Waters"
        else:
            info["evoCondition"] = "overworld trigger"
    elif method_val == env.get("EVO_SPIN"):
        info["evoType"] = "other"
        info["evoCondition"] = "spin with a Sweet held"
    elif method_val == env.get("EVO_BATTLE_END"):
        info["evoType"] = "other"
        info["evoCondition"] = " ".join(cond_notes) or "special battle condition"
    else:
        # EVO_LEVEL / EVO_LEVEL_BATTLE_ONLY / EVO_SPLIT_FROM_EVO
        lvl = param_val or 0
        if lvl > 0:
            info["evoLevel"] = lvl
            if "evoType" not in info:
                info["evoType"] = "level"
        elif "evoType" not in info:
            info["evoType"] = "levelExtra"

    if cond_notes and info.get("evoType") != "other":
        info["evoCondition"] = " ".join(cond_notes)
    if not info.get("evoCondition") and info.get("evoType") == "levelExtra":
        info["evoType"] = "levelExtra"
    return info


def build_species_and_learnsets(
    repo: Path,
    env: dict[str, int],
    ability_names: dict[str, str],
    item_names: dict[str, str],
    move_names: dict[str, str],
    items_dex: dict[str, Any],
    ref_species: dict[str, Any],
    mapsec_names: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    shared_texts = parse_shared_dex_texts(repo)

    # Parse form_species_tables.h and form_change_tables.h
    ft_src = f"{PREAMBLE_CONSTANTS}\n#include \"data/pokemon/form_species_tables.h\"\n"
    ft_arrays = parse_named_static_arrays(run_cpp(repo, ft_src))
    spec_to_base_const: dict[str, str] = {}
    table_sym_to_species: dict[str, list[str]] = {}
    for sym, body in ft_arrays.items():
        specs = [m.group(0) for m in re.finditer(r"\bSPECIES_[A-Z0-9_]+\b", body)]
        specs = [s for s in specs if s != "SPECIES_NONE"]
        if specs:
            table_sym_to_species[sym] = specs
            base = specs[0]
            for s in specs:
                spec_to_base_const[s] = base

    fc_src = f"{PREAMBLE_CONSTANTS}\n#include \"data/pokemon/form_change_tables.h\"\n"
    fc_arrays = parse_named_static_arrays(run_cpp(repo, fc_src))
    mega_required_item: dict[str, str] = {}
    for sym, body in fc_arrays.items():
        for m in re.finditer(
            r"\{\s*FORM_CHANGE_BATTLE_MEGA_EVOLUTION_ITEM\s*,\s*(SPECIES_[A-Z0-9_]+)\s*,\s*(ITEM_[A-Z0-9_]+)\s*\}",
            body,
        ):
            sp_c, it_c = m.group(1), m.group(2)
            if it_c in item_names:
                mega_required_item[sp_c] = item_names[it_c]

    # Preprocess species_info.h
    sp_src = (
        f"{PREAMBLE_CONSTANTS}\n"
        f"#include \"data/pokemon/species_info.h\"\n"
    )
    sp_pp = run_cpp(repo, sp_src)
    raw_species = parse_designated_array(sp_pp, "gSpeciesInfo")

    learn_data, _ = build_learnsets(repo, move_names)

    # First pass: resolve Showdown names for all valid species
    const_to_sd_name: dict[str, str] = {}
    const_to_identity: dict[str, tuple[str, str, str]] = {}
    valid_consts: list[str] = []

    for sp_const, fields in raw_species.items():
        if sp_const in ("SPECIES_NONE", "SPECIES_EGG"):
            continue
        raw_name = extract_decap_string_literals(fields.get("speciesName", ""))
        if not raw_name or raw_name.startswith("?"):
            continue
        hp = eval_c_int(fields.get("baseHP", "0"), env) or 0
        if hp <= 0:
            continue
        base_const = spec_to_base_const.get(sp_const)
        sd_name, base_name, forme = derive_species_identity(sp_const, raw_name, base_const, ref_species)
        const_to_sd_name[sp_const] = sd_name
        const_to_identity[sp_const] = (sd_name, base_name, forme)
        valid_consts.append(sp_const)

    species_dex: dict[str, Any] = {}
    learnsets_dex: dict[str, Any] = {}
    evos_map: dict[str, list[str]] = defaultdict(list)
    prevo_links: dict[str, tuple[str, dict[str, Any]]] = {}
    formes_by_base: dict[str, list[str]] = defaultdict(list)

    # Build type/egg reverse lookups from env
    type_num_to_name = {env[k]: v for k, v in TYPE_NAME_MAP.items() if k in env}
    egg_num_to_name = {env[k]: v for k, v in EGG_GROUP_MAP.items() if k in env}

    for sp_const in valid_consts:
        fields = raw_species[sp_const]
        sd_name, base_name, forme = const_to_identity[sp_const]
        sid = to_id(sd_name)
        ref = ref_species.get(sid, {})

        nat_num = eval_c_int(fields.get("natDexNum", "0"), env) or ref.get("num", 0)
        hp = eval_c_int(fields.get("baseHP", "0"), env) or 0
        atk = eval_c_int(fields.get("baseAttack", "0"), env) or 0
        defn = eval_c_int(fields.get("baseDefense", "0"), env) or 0
        spa = eval_c_int(fields.get("baseSpAttack", "0"), env) or 0
        spd = eval_c_int(fields.get("baseSpDefense", "0"), env) or 0
        spe = eval_c_int(fields.get("baseSpeed", "0"), env) or 0

        # Types
        types_raw = fields.get("types", "{TYPE_NORMAL, TYPE_NORMAL}").strip()
        if types_raw.startswith("{") and types_raw.endswith("}"):
            t_parts = split_top_level_args(types_raw[1:-1], ",")
        else:
            t_parts = [types_raw]
        t_list: list[str] = []
        for tp in t_parts:
            tv = eval_c_int(tp, env)
            t_str = type_num_to_name.get(tv, TYPE_NAME_MAP.get(tp.strip(), "Normal"))
            if t_str not in t_list:
                t_list.append(t_str)
        if not t_list:
            t_list = ["Normal"]

        # Egg groups
        eggs_raw = fields.get("eggGroups", "{EGG_GROUP_NO_EGGS_DISCOVERED}").strip()
        if eggs_raw.startswith("{") and eggs_raw.endswith("}"):
            e_parts = split_top_level_args(eggs_raw[1:-1], ",")
        else:
            e_parts = [eggs_raw]
        egg_list: list[str] = []
        for ep in e_parts:
            ev = eval_c_int(ep, env)
            e_str = egg_num_to_name.get(ev, EGG_GROUP_MAP.get(ep.strip(), "Undiscovered"))
            if e_str not in egg_list:
                egg_list.append(e_str)
        if not egg_list:
            egg_list = ["Undiscovered"]

        # Abilities
        ab_raw = fields.get("abilities", "{ABILITY_NONE, ABILITY_NONE, ABILITY_NONE}").strip()
        ab_parts = split_top_level_args(ab_raw.strip("{}"), ",")
        ab_dict: dict[str, str] = {}
        for slot_idx, slot_key in enumerate(["0", "1", "H"]):
            if slot_idx < len(ab_parts):
                ab_c = ab_parts[slot_idx].strip()
                ab_n = ability_names.get(ab_c, "")
                if ab_n:
                    ab_dict[slot_key] = ab_n
        if not ab_dict:
            ab_dict = {"0": "No Ability"}

        # Gender
        gr = eval_c_int(fields.get("genderRatio", "127"), env)
        gender_val: str | None = None
        gender_ratio: dict[str, float] | None = None
        if gr == 255:
            gender_val = "N"
        elif gr == 0:
            gender_val = "M"
        elif gr == 254:
            gender_val = "F"
        elif gr is not None:
            f_ratio = round(gr / 255.0, 3)
            # Snap classic Pokémon gender thresholds nicely
            for pct in (0.125, 0.25, 0.5, 0.75, 0.875):
                if abs(f_ratio - pct) < 0.015:
                    f_ratio = pct
                    break
            gender_ratio = {"M": round(1.0 - f_ratio, 3), "F": f_ratio}

        # Wild held items
        wild_items: dict[str, str] = {}
        it_common = fields.get("itemCommon", "").strip()
        it_rare = fields.get("itemRare", "").strip()
        if it_common and it_common in item_names:
            wild_items["50"] = item_names[it_common]
        if it_rare and it_rare in item_names:
            wild_items["5"] = item_names[it_rare]

        catch_rate = eval_c_int(fields.get("catchRate", "255"), env) or 255
        exp_yield = eval_c_int(fields.get("expYield", "0"), env) or 0
        height_dm = eval_c_int(fields.get("height", "0"), env) or 0
        weight_hg = eval_c_int(fields.get("weight", "0"), env) or 0

        entry: dict[str, Any] = {
            "num": nat_num,
            "baseStats": {"hp": hp, "atk": atk, "def": defn, "spa": spa, "spd": spd, "spe": spe},
            "types": t_list,
            "items": wild_items,
            "eggGroups": egg_list,
            "catchRate": catch_rate,
            "expYield": exp_yield,
            "name": sd_name,
            "heightm": round(height_dm / 10.0, 2),
            "weightkg": round(weight_hg / 10.0, 2),
            "tier": "obtainable",
            "abilities": ab_dict,
        }
        if gender_val:
            entry["gender"] = gender_val
        elif gender_ratio:
            entry["genderRatio"] = gender_ratio

        if forme:
            entry["baseSpecies"] = base_name
            entry["forme"] = forme
            if sd_name not in formes_by_base[to_id(base_name)]:
                formes_by_base[to_id(base_name)].append(sd_name)
        if sp_const in mega_required_item:
            req_item = mega_required_item[sp_const]
            entry["requiredItem"] = req_item
            # Also ensure Mega Stone item points back cleanly!
            it_id = to_id(req_item)
            if it_id in items_dex:
                items_dex[it_id]["megaStone"] = sd_name
                items_dex[it_id]["megaEvolves"] = base_name
                items_dex[it_id]["itemUser"] = [base_name]

        # Evolutions
        evos_raw = fields.get("evolutions", "")
        if evos_raw:
            for em in re.finditer(
                r"\{\s*(EVO_[A-Z0-9_]+)\s*,\s*([^,]+?)\s*,\s*(SPECIES_[A-Z0-9_]+)(?:\s*,\s*(\(\(const struct EvolutionParam\[\]\).*?\)))?\s*\}",
                evos_raw,
                flags=re.S,
            ):
                method_e, param_e, target_c, cond_e = em.group(1), em.group(2), em.group(3), em.group(4)
                if method_e == "EVO_NONE" or target_c not in const_to_sd_name:
                    continue
                target_name = const_to_sd_name[target_c]
                if target_name not in evos_map[sid]:
                    evos_map[sid].append(target_name)
                evo_details = format_evo_entry(
                    method_e, param_e, target_c, cond_e, env, item_names, move_names, const_to_sd_name, mapsec_names
                )
                target_id = to_id(target_name)
                if target_id not in prevo_links:
                    prevo_links[target_id] = (sd_name, evo_details)

        # Learnset
        mon_learnset: dict[str, list[str]] = defaultdict(list)
        lvl_sym = fields.get("levelUpLearnset", "").strip()
        for lvl, mv_id in learn_data["level"].get(lvl_sym, []):
            tag = f"L{lvl}"
            if tag not in mon_learnset[mv_id]:
                mon_learnset[mv_id].append(tag)
        teach_sym = fields.get("teachableLearnset", "").strip()
        for mv_const in learn_data["teach"].get(teach_sym, []):
            mv_n = move_names.get(mv_const)
            if not mv_n:
                continue
            mv_id = to_id(mv_n)
            if mv_const in learn_data["tm_hm_moves"] and "M" not in mon_learnset[mv_id]:
                mon_learnset[mv_id].append("M")
            if mv_const in learn_data["tutor_moves"] and "T" not in mon_learnset[mv_id]:
                mon_learnset[mv_id].append("T")
        egg_sym = fields.get("eggMoveLearnset", "").strip()
        for mv_const in learn_data["egg"].get(egg_sym, []):
            mv_n = move_names.get(mv_const)
            if mv_n:
                mv_id = to_id(mv_n)
                if "E" not in mon_learnset[mv_id]:
                    mon_learnset[mv_id].append("E")

        # Keep first valid definition per normalized id (or prefer non-cosmetic)
        if sid not in species_dex:
            species_dex[sid] = entry
            learnsets_dex[sid] = {"learnset": {k: v for k, v in sorted(mon_learnset.items())}}

    # Link evos, prevo, and otherFormes
    for sid, entry in species_dex.items():
        if sid in evos_map:
            entry["evos"] = evos_map[sid]
        if sid in prevo_links:
            prevo_name, details = prevo_links[sid]
            entry["prevo"] = prevo_name
            entry.update(details)
        if sid in formes_by_base:
            other = [f for f in formes_by_base[sid] if to_id(f) != sid]
            if other:
                entry["otherFormes"] = other

    # Safety: ensure every prevo and otherForme points to an existing Learnset entry
    for sid, entry in species_dex.items():
        if sid not in learnsets_dex:
            learnsets_dex[sid] = {"learnset": {}}

    # Order BattlePokedex in canonical Showdown order:
    # 1) All base species (forme == "") sorted by National Dex num so Generation 1..9 headers align
    # 2) All alternate formes (starting with venusaurmega) sorted by National Dex num under "Other"
    indexed = list(species_dex.items())
    indexed.sort(key=lambda kv: (1 if kv[1].get("forme") else 0, kv[1].get("num", 99999)))
    ordered_species = dict(indexed)

    return ordered_species, learnsets_dex


def build_encounters_and_mapsecs(repo: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """Parse FireRed wild encounters from wild_encounters.json and region_map_sections.json."""
    rmap_path = repo / "src/data/region_map/region_map_sections.json"
    mapsec_names: dict[str, str] = {}
    if rmap_path.is_file():
        rdata = json.loads(rmap_path.read_text(encoding="utf-8"))
        for sec in rdata.get("map_sections", []):
            cid = sec.get("id", "")
            name = clean_decap(sec.get("name", ""))
            if cid and name:
                mapsec_names[cid] = name

    # Determine exact FireRed wild encounter structs by preprocessing gWildMonHeaders[] with -DFIRERED
    weh_text = (repo / "src/data/wild_encounters.h").read_text(encoding="utf-8")
    hdr_idx = weh_text.index("const struct WildPokemonHeader gWildMonHeaders[]")
    pp_hdr = run_cpp(repo, "#define NULL 0\n#define TIME_MORNING 0\n" + weh_text[hdr_idx:])
    firered_labels: set[str] = set()
    for m in re.finditer(r"&([gs]\w+?)_(?:Land|Water|RockSmash|Fishing)MonsInfo\b", pp_hdr):
        firered_labels.add(m.group(1))
    if not firered_labels:
        raise RuntimeError("Failed to find FireRed wild encounter labels in gWildMonHeaders[]")

    we_path = repo / "src/data/wild_encounters.json"
    we_data = json.loads(we_path.read_text(encoding="utf-8"))

    # Map MAP_* names to friendly region map section names when possible
    # Also format MAP_ROUTE1 -> Route 1, MAP_VIRIDIAN_FOREST -> Viridian Forest, etc.
    def pretty_map_name(map_const: str, base_label: str) -> str:
        raw = map_const.removeprefix("MAP_")
        # Special nice spacing for numbered routes & islands/floors
        raw = re.sub(r"^ROUTE(\d+)$", r"Route \1", raw)
        parts = raw.split("_")
        nice = []
        for p in parts:
            if re.match(r"^(?:B?\d+F|\d+R)$", p):
                nice.append(p)
            else:
                nice.append(p.capitalize())
        name = " ".join(nice)
        name = re.sub(r"\bRoute(\d+)\b", r"Route \1", name)
        name = re.sub(r"\bMt ", "Mt. ", name)
        if "_LeafGreen" in base_label:
            name += " (LG)"
        return name

    rates = {
        "land": [20, 20, 10, 10, 10, 10, 5, 5, 4, 4, 1, 1],
        "surf": [60, 30, 5, 4, 1],
        "rock": [60, 30, 5, 4, 1],
        "fish": {"old": [70, 30], "good": [60, 20, 20], "super": [40, 40, 15, 4, 1]},
    }
    enc_dex: dict[str, Any] = {"rates": rates}

    def conv_mons(block: dict[str, Any] | None) -> dict[str, Any]:
        if not block:
            return {}
        encs = []
        for m in block.get("mons", []):
            sp = m.get("species", "").removeprefix("SPECIES_")
            encs.append({
                "species": to_id(sp),
                "minLvl": m.get("min_level", 1),
                "maxLvl": m.get("max_level", 1),
            })
        return {"baseRate": block.get("encounter_rate", 0), "encs": encs}

    for grp in we_data.get("wild_encounter_groups", []):
        if grp.get("label") != "gWildMonHeaders":
            continue
        for entry in grp.get("encounters", []):
            base_label = entry.get("base_label", "")
            # Filter to FireRed entries ONLY (skip Emerald maps and LeafGreen dupes unless unique)
            if firered_labels and base_label not in firered_labels:
                continue
            if base_label.endswith("_LeafGreen"):
                continue
            map_const = entry.get("map", base_label)
            loc_name = pretty_map_name(map_const, base_label)
            lid = to_id(loc_name)
            enc_dex[lid] = {
                "name": loc_name,
                "land": conv_mons(entry.get("land_mons")),
                "surf": conv_mons(entry.get("water_mons")),
                "rock": conv_mons(entry.get("rock_smash_mons")),
                "fish": conv_mons(entry.get("fishing_mons")),
            }

    return enc_dex, mapsec_names


def build_search_index(
    species_dex: dict[str, Any],
    moves_dex: dict[str, Any],
    abilities_dex: dict[str, Any],
    items_dex: dict[str, Any],
    enc_dex: dict[str, Any],
    typechart_dex: dict[str, Any],
) -> tuple[list[Any], list[str], dict[str, int]]:
    """Build BattleSearchIndex, BattleSearchIndexOffset, and BattleSearchCountIndex."""
    # Collect primary entries: (sort_id, kind, display_name)
    primaries: list[tuple[str, str, str]] = []
    for k, v in species_dex.items():
        primaries.append((k, "pokemon", v["name"]))
    for k, v in moves_dex.items():
        primaries.append((k, "move", v["name"]))
    for k, v in abilities_dex.items():
        primaries.append((k, "ability", v["name"]))
    for k, v in items_dex.items():
        primaries.append((k, "item", v["name"]))
    for k, v in enc_dex.items():
        if k == "rates":
            continue
        primaries.append((k, "location", v["name"]))

    # Egg groups, types, categories
    egg_groups = sorted({eg for v in species_dex.values() for eg in v.get("eggGroups", [])})
    for eg in egg_groups:
        primaries.append((to_id(eg), "egggroup", eg))
    for tid in sorted(typechart_dex.keys()):
        primaries.append((tid, "type", tid.capitalize()))
    for cat in ("Physical", "Special", "Status"):
        primaries.append((cat.lower(), "category", cat))

    # Deduplicate exact (id, kind) pairs just in case
    seen_primary: set[tuple[str, str]] = set()
    uniq_primaries: list[tuple[str, str, str]] = []
    for pid, kind, name in primaries:
        if not pid or (pid, kind) in seen_primary:
            continue
        seen_primary.add((pid, kind))
        uniq_primaries.append((pid, kind, name))

    def compute_offset(name: str) -> str:
        offsets: list[str] = []
        skipped = 0
        for ch in name.lower():
            if ch.isalnum():
                offsets.append(chr(48 + min(skipped, 9)))
            else:
                skipped += 1
        s = "".join(offsets)
        return s if any(c != "0" for c in s) else ""

    # Prepare combined records tagged with unique object key so we can resolve final primary index AFTER sort
    records: list[dict[str, Any]] = []
    for pid, kind, name in uniq_primaries:
        rec = {
            "sort_key": pid,
            "kind": kind,
            "is_alias": False,
            "name": name,
            "offset": compute_offset(name),
            "primary_ref": (pid, kind),
        }
        records.append(rec)

        # Generate word aliases for multi-word / hyphenated names (e.g., "Super Candy" -> "candy", "Charizard-Mega-X" -> "mega", "x")
        words = re.split(r"[^a-zA-Z0-9]+", name)
        if len(words) > 1:
            # Compute character index inside `pid` where each word starts
            pos_in_id = 0
            for w in words:
                wid = to_id(w)
                if wid and wid != pid:
                    records.append({
                        "sort_key": wid,
                        "kind": kind,
                        "is_alias": True,
                        "target_ref": (pid, kind),
                        "match_start": pos_in_id,
                    })
                pos_in_id += len(wid)

    # Sort strictly lexicographically by (sort_key, is_alias, kind)
    records.sort(key=lambda r: (r["sort_key"], 1 if r["is_alias"] else 0, r["kind"]))

    # Map primary (pid, kind) -> final index
    primary_index_map: dict[tuple[str, str], int] = {}
    for idx, rec in enumerate(records):
        if not rec["is_alias"]:
            primary_index_map[rec["primary_ref"]] = idx

    search_index: list[Any] = []
    search_offsets: list[str] = []
    for rec in records:
        if rec["is_alias"]:
            orig_idx = primary_index_map[rec["target_ref"]]
            search_index.append([rec["sort_key"], rec["kind"], orig_idx, rec["match_start"]])
            search_offsets.append("")
        else:
            search_index.append([rec["sort_key"], rec["kind"]])
            search_offsets.append(rec["offset"])

    # Build BattleSearchCountIndex
    counts: dict[str, int] = {}
    for tid in sorted(typechart_dex.keys()):
        t_cap = tid.capitalize()
        counts[f"{tid} move"] = sum(1 for m in moves_dex.values() if m.get("type", "").lower() == tid)
        counts[f"{tid} pokemon"] = sum(
            1 for p in species_dex.values()
            if p.get("tier") == "obtainable" and any(t.lower() == tid for t in p.get("types", []))
        )

    return search_index, search_offsets, counts


def write_js(path: Path, header: str, body: str) -> None:
    path.write_text(f"// DO NOT EDIT - automatically built by generate_dex.py\n\n{header}{body}\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Hack Pokedex JS data files from pokeemerald-decap-2.")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="Path to pokeemerald-decap-2 repository")
    parser.add_argument("--skip-encounters", action="store_true", help="Keep existing data/encounters.js untouched")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    if not (repo / "src/data/pokemon/species_info.h").is_file():
        raise SystemExit(f"Repository not found or missing species_info.h: {repo}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Extracting FireRed data from {repo} ...")

    ref_species, ref_moves, ref_abilities, ref_items = load_template_refs()
    env = parse_enums_and_defines(repo)
    print(f"  Parsed {len(env)} C constants & enums.")

    typechart_dex = build_typechart(repo, env)
    abilities_dex, ability_names = build_abilities(repo, env, ref_abilities)
    moves_dex, move_names = build_moves(repo, env, ref_moves)
    items_dex, item_names = build_items(repo, env, ref_items)

    if args.skip_encounters and (DATA_DIR / "encounters.js").is_file():
        raw_enc = (DATA_DIR / "encounters.js").read_text(encoding="utf-8").split("exports.BattleLocationdex =", 1)[1].strip().rstrip(";")
        raw_enc = re.sub(r",(\s*[}\]])", r"\1", raw_enc)
        enc_dex = json.loads(raw_enc)
        _, mapsec_names = build_encounters_and_mapsecs(repo)
    else:
        enc_dex, mapsec_names = build_encounters_and_mapsecs(repo)

    species_dex, learnsets_dex = build_species_and_learnsets(
        repo, env, ability_names, item_names, move_names, items_dex, ref_species, mapsec_names
    )

    search_index, search_offsets, search_counts = build_search_index(
        species_dex, moves_dex, abilities_dex, items_dex, enc_dex, typechart_dex
    )

    # Write outputs
    write_js(DATA_DIR / "typechart.js", "exports.BattleTypeChart = ", json.dumps(typechart_dex, ensure_ascii=False, indent=2) + ";")
    write_js(DATA_DIR / "abilities.js", "exports.BattleAbilities = ", json.dumps(abilities_dex, ensure_ascii=False, indent=2) + ";")
    write_js(DATA_DIR / "moves.js", "exports.BattleMovedex = ", json.dumps(moves_dex, ensure_ascii=False, indent=2) + ";")
    write_js(DATA_DIR / "items.js", "exports.BattleItems = ", json.dumps(items_dex, ensure_ascii=False, indent=2) + ";")
    write_js(DATA_DIR / "species.js", "exports.BattlePokedex = ", json.dumps(species_dex, ensure_ascii=False, indent=2) + ";")
    write_js(DATA_DIR / "learnsets.js", "exports.BattleLearnsets = ", json.dumps(learnsets_dex, ensure_ascii=False, indent=2) + ";")
    if not args.skip_encounters:
        write_js(DATA_DIR / "encounters.js", "exports.BattleLocationdex = ", json.dumps(enc_dex, ensure_ascii=False, indent=2) + ";")

    search_body = (
        f"exports.BattleSearchIndex = {json.dumps(search_index, ensure_ascii=False)};\n\n"
        f"exports.BattleSearchIndexOffset = {json.dumps(search_offsets, ensure_ascii=False)};\n\n"
        f"exports.BattleSearchCountIndex = {json.dumps(search_counts, ensure_ascii=False)};\n\n"
        f"exports.BattleArticleTitles = {{}};\n"
    )
    (DATA_DIR / "search-index.js").write_text(f"// DO NOT EDIT - automatically built by generate_dex.py\n\n{search_body}", encoding="utf-8")

    print(
        f"Generated successfully:\n"
        f"  Species:   {len(species_dex)}\n"
        f"  Learnsets: {len(learnsets_dex)}\n"
        f"  Moves:     {len(moves_dex)}\n"
        f"  Abilities: {len(abilities_dex)}\n"
        f"  Items:     {len(items_dex)}\n"
        f"  Locations: {max(0, len(enc_dex) - 1)}\n"
        f"  SearchIdx: {len(search_index)}"
    )


if __name__ == "__main__":
    main()
