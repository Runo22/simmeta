#!/usr/bin/env python3
"""SimMeta code generator.

Parses an annotated C++ header with libclang and emits a translation unit
containing:

  * an RTTR_PLUGIN_REGISTRATION block registering every annotated struct
    (including nested inner structs), enum, array, and property together
    with its metadata — suitable for dynamically loaded plugin libraries;
  * a Flecs registrar function
        bool simmeta::generated::RegisterFlecsTypes_<UnitName>(flecs::world&)
    that mirrors the exact compile-time types into a flecs::world, using
    component<T>().is_valid() as the fundamental safety check.

Design notes
------------
* Metadata extraction never touches raw tokens. The macros in
  simmeta/Annotations.hpp expand — only under -DSIMMETA_CODEGEN — to Clang
  `annotate` attributes whose payload is the stringized macro argument list.
  The compiler performs macro expansion and attaches the payload to the
  exact declaration; this script merely reads ANNOTATE_ATTR nodes from the
  AST. This is the most robust extraction strategy available with libclang.

* Headers author metadata in SimMeta's *domain* vocabulary (DisplayName,
  Units, Min, FilePath, ...). This generator maps that to whatever a consumer
  expects. For the RTTR/Qt property editor (`rpe`) it emits the editor's
  `rpe.*` metadata keys. The mapping is table-driven (KEY_MAP / EDITOR_*),
  so adding an editor type or key is a one-line change here — the headers
  stay editor-agnostic.

* Member shapes RTTR does not reflect on its own are handled with the
  editor's one-line bridges (see rpe/core/{Optional,Flags,Pair}Support.h):
  std::optional<T> -> RPE_REGISTER_OPTIONAL(T), a bitmask (Flags) enum ->
  RPE_REGISTER_FLAGS(E), std::pair<A,B> -> rpe::registerPair<A,B>().
  std::map / std::unordered_map need nothing — RTTR reflects them as
  associative containers. Emitting the bridges is gated by --rpe-support
  (on by default); with it off SimMeta stays standalone.

* Types you cannot annotate in place (third-party / generated headers) are
  registered out-of-line with SIMMETA_REGISTER(Type, Component(...),
  Member(...)). The generator resolves the type from the parsed AST, so
  member types and layout stay correct without touching the header.

* Compile flags (include paths, defines, language standard) are taken from
  compile_commands.json via an "anchor" source file belonging to the same
  build target, so nothing is ever hard-coded or duplicated.

* Function bodies are skipped (PARSE_SKIP_FUNCTION_BODIES) for speed on
  large headers.

* Traversal is fully recursive: inner structs and enums at any nesting
  depth are discovered and emitted in dependency (post-) order, so a nested
  type is always registered before the type that embeds it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

import clang.cindex as cx

ANNOTATION_PREFIX = "simmeta:"
CODEGEN_DEFINE = "SIMMETA_CODEGEN=1"

# Types Flecs pre-registers as primitives (canonical spellings).
FLECS_PRIMITIVES = {
    "bool", "char", "signed char", "unsigned char",
    "short", "unsigned short", "int", "unsigned int",
    "long", "unsigned long", "long long", "unsigned long long",
    "float", "double",
}

STD_ARRAY_RE = re.compile(r"^std::array<(.+),\s*(\d+)\s*>$")
STD_OPTIONAL_RE = re.compile(r"^std::optional<(.+)>$")
STD_PAIR_RE = re.compile(r"^std::pair<(.+)>$")
MAP_PREFIXES = (
    "std::map<", "std::unordered_map<", "std::multimap<",
    "std::unordered_multimap<",
)
DYNAMIC_CONTAINER_PREFIXES = (
    "std::vector<", "std::basic_string<", "std::deque<", "std::list<",
    "std::set<", "std::unordered_set<",
)

# ---------------------------------------------------------------------------
# SimMeta domain vocabulary -> property editor (`rpe`) metadata keys.
#
# The single extension point: to support a new editor key add a row to KEY_MAP;
# a new editor *type* is a row in EDITOR_FLAG_MAP (bare flag form) and/or
# EDITOR_VALUE_MAP (explicit `Editor = Tag` form). Nothing else changes.
# ---------------------------------------------------------------------------
KEY_MAP = {
    "DisplayName": "rpe.label",
    "Description": "rpe.tooltip",
    "Tooltip":     "rpe.tooltip",
    "Min":         "rpe.min",
    "Max":         "rpe.max",
    "Step":        "rpe.step",
    "Decimals":    "rpe.decimals",
    "Units":       "rpe.units",
    "Category":    "rpe.category",
    "ReadOnly":    "rpe.readOnly",
    "Flags":       "rpe.flags",
}

# Bare editor flags (value True) -> rpe.editor value.
EDITOR_FLAG_MAP = {
    "FilePath":      "file",
    "SaveFile":      "savefile",
    "DirectoryPath": "dir",
    "Color":         "color",
    "Multiline":     "text",
    "Slider":        "slider",
}

# `Editor = <Tag>` -> rpe.editor value (case-insensitive on the tag).
EDITOR_VALUE_MAP = {
    "file": "file", "filepath": "file",
    "savefile": "savefile",
    "dir": "dir", "directory": "dir", "directorypath": "dir",
    "color": "color",
    "text": "text", "multiline": "text",
    "slider": "slider",
    "default": "default",
}

# Component-level directives consumed by the generator, never emitted.
COMPONENT_DIRECTIVES = {"RegisterAll"}


def log(msg: str) -> None:
    print(f"[simmeta] {msg}", file=sys.stderr)


def fail(msg: str) -> "NoReturn":  # noqa: F821
    log(f"error: {msg}")
    sys.exit(2)


# ---------------------------------------------------------------------------
# Metadata payload parsing
#
# Payload grammar (already stringized by the preprocessor):
#     Key = Value, Key = "quoted string", BareFlag
# ---------------------------------------------------------------------------

def split_top_level(text: str) -> list[str]:
    """Split on commas that are outside quotes and outside (), [], {}."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_string = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_string:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            part = "".join(buf).strip()
            if part:
                parts.append(part)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def split_template_args(text: str) -> list[str]:
    """Split a template argument list on top-level commas (tracks <>, (), []).

    `text` is the inside of the outermost <...>, e.g. for
    `std::pair<int, std::map<int,int>>` pass `int, std::map<int,int>`.
    """
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch in "<([{":
            depth += 1
            buf.append(ch)
        elif ch in ">)]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def unquote(text: str) -> str:
    body = text[1:-1]
    out: list[str] = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt, nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def parse_scalar(text: str):
    text = text.strip()
    if len(text) >= 2 and text.startswith('"') and text.endswith('"'):
        return unquote(text)
    if text == "true":
        return True
    if text == "false":
        return False
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    if re.fullmatch(r"[+-]?0[xX][0-9a-fA-F]+", text):
        return int(text, 16)
    numeric = text.rstrip("fF") if re.search(r"[.\deE]f?$", text) else text
    try:
        return float(numeric)
    except ValueError:
        # Unquoted identifier-ish value (e.g. Policy = Replicated): keep as
        # string so authors may omit quotes for simple tags.
        return text


def parse_payload(payload: str) -> dict:
    """Parse `Key = Value, Flag, ...` into an ordered dict.

    Bare flags map to True.
    """
    meta: dict = {}
    for entry in split_top_level(payload):
        # Find the first '=' outside a quoted string.
        eq = -1
        in_string = False
        i = 0
        while i < len(entry):
            ch = entry[i]
            if in_string:
                if ch == "\\":
                    i += 1
                elif ch == '"':
                    in_string = False
            elif ch == '"':
                in_string = True
            elif ch == "=":
                eq = i
                break
            i += 1
        if eq < 0:
            meta[entry.strip()] = True
        else:
            key = entry[:eq].strip()
            value = entry[eq + 1:].strip()
            if not key:
                fail(f"malformed metadata entry: {entry!r}")
            meta[key] = parse_scalar(value)
    return meta


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

@dataclass
class PropertyModel:
    name: str
    owner: str                      # fully qualified owner type
    declared_type: str              # as written in source
    canonical_type: str             # canonical spelling
    shape: str                      # scalar|array|optional|pair|map|dynamic
    element_type: str = ""          # canonical element type for arrays
    element_count: int = 1
    optional_inner: str = ""        # inner type for std::optional<T>
    pair_types: tuple = ()          # (A, B) for std::pair<A,B>
    metadata: dict = field(default_factory=dict)


@dataclass
class StructModel:
    qualified_name: str
    metadata: dict = field(default_factory=dict)
    properties: list = field(default_factory=list)
    external: bool = False          # registered out-of-line (header untouched)


@dataclass
class EnumeratorModel:
    name: str
    value: int
    metadata: dict = field(default_factory=dict)


@dataclass
class EnumModel:
    qualified_name: str
    underlying_type: str
    is_scoped: bool
    metadata: dict = field(default_factory=dict)
    enumerators: list = field(default_factory=list)


@dataclass
class UnitModel:
    header_path: str
    header_include: str
    unit_name: str
    # (kind, model) in dependency order: nested types precede their owners.
    types: list = field(default_factory=list)
    # Editor-support registrations gathered while collecting properties.
    optionals: set = field(default_factory=set)    # inner types
    pairs: list = field(default_factory=list)       # (A, B) tuples, ordered/unique
    flag_enums: list = field(default_factory=list)  # enum type spellings, unique

    def struct_names(self) -> set:
        return {m.qualified_name for k, m in self.types if k == "struct"}

    def enum_names(self) -> set:
        return {m.qualified_name for k, m in self.types if k == "enum"}

    def note_optional(self, inner: str) -> None:
        self.optionals.add(inner)

    def note_pair(self, a: str, b: str) -> None:
        if (a, b) not in self.pairs:
            self.pairs.append((a, b))

    def note_flag_enum(self, enum_type: str) -> None:
        if enum_type not in self.flag_enums:
            self.flag_enums.append(enum_type)


# ---------------------------------------------------------------------------
# Compile flags from compile_commands.json
# ---------------------------------------------------------------------------

# Flags that must not leak into the reparse (output/dep-file handling and the
# input file itself).
_SKIP_WITH_ARG = {"-o", "-MF", "-MT", "-MQ", "--output"}
_SKIP_ALONE = {"-c", "-MD", "-MMD", "-MP", "-M", "-MM", "--"}


def sanitize_compile_args(arguments: list[str], source_file: str) -> list[str]:
    source_abs = os.path.abspath(source_file)
    args: list[str] = []
    skip_next = False
    for idx in range(1, len(arguments)):
        if skip_next:
            skip_next = False
            continue
        arg = arguments[idx]
        if arg in _SKIP_WITH_ARG:
            skip_next = True
            continue
        if arg in _SKIP_ALONE:
            continue
        if arg.startswith("-o") and len(arg) > 2 and not arg.startswith("-op"):
            continue
        if os.path.abspath(arg) == source_abs:
            continue
        args.append(arg)
    return args


def detect_resource_dir(compiler: str) -> str | None:
    """Find clang's builtin-header directory (stddef.h & friends).

    libclang does not locate its own resource dir when driven through the
    C API, so headers pulled in via the standard library fail with
    "'stddef.h' file not found" unless we pass -resource-dir explicitly.
    Prefer asking the compiler recorded in the compilation database (when it
    is a clang), then fall back to any clang on PATH.
    """
    candidates = []
    base = os.path.basename(compiler)
    if "clang" in base:
        candidates.append(compiler)
    for name in ("clang++", "clang"):
        if shutil.which(name):
            candidates.append(name)
    for candidate in candidates:
        try:
            result = subprocess.run(
                [candidate, "-print-resource-dir"],
                capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            continue
        resource_dir = result.stdout.strip()
        if result.returncode == 0 and os.path.isdir(resource_dir):
            return resource_dir
    return None


def load_compile_args(build_dir: str, anchor: str | None) -> list[str]:
    db_path = os.path.join(build_dir, "compile_commands.json")
    if not os.path.exists(db_path):
        fail(f"compile_commands.json not found in {build_dir} "
             "(set CMAKE_EXPORT_COMPILE_COMMANDS=ON and configure first)")
    db = cx.CompilationDatabase.fromDirectory(build_dir)

    commands = None
    if anchor:
        commands = db.getCompileCommands(os.path.abspath(anchor))
        if not commands:
            log(f"warning: anchor {anchor!r} not found in compilation "
                "database; falling back to the first entry")
    if not commands:
        commands = db.getAllCompileCommands()
    if not commands or len(commands) == 0:
        fail("compilation database is empty")

    cmd = commands[0]
    arguments = list(cmd.arguments)
    args = sanitize_compile_args(arguments, cmd.filename)
    # Relative -I paths in the entry are relative to the entry's directory.
    args.append(f"-working-directory={cmd.directory}")
    args.append(f"-D{CODEGEN_DEFINE}")
    if not any(a.startswith("-resource-dir") for a in args):
        resource_dir = detect_resource_dir(arguments[0] if arguments else "")
        if resource_dir:
            args.append(f"-resource-dir={resource_dir}")
    return args


# ---------------------------------------------------------------------------
# AST traversal
# ---------------------------------------------------------------------------

def annotation_of(cursor) -> tuple[str, str] | None:
    """Return (kind, payload) for the first SimMeta annotation, if any."""
    for child in cursor.get_children():
        if child.kind != cx.CursorKind.ANNOTATE_ATTR:
            continue
        text = child.spelling or ""
        if not text.startswith(ANNOTATION_PREFIX):
            continue
        rest = text[len(ANNOTATION_PREFIX):]
        kind, _, payload = rest.partition(":")
        return kind, payload
    return None


def qualified_name(cursor) -> str:
    parts: list[str] = []
    cur = cursor
    while cur is not None and cur.kind != cx.CursorKind.TRANSLATION_UNIT:
        if cur.spelling:
            parts.append(cur.spelling)
        cur = cur.semantic_parent
    return "::".join(reversed(parts))


def classify_field(cursor) -> dict:
    """Return a shape descriptor {shape, element_type, element_count,
    optional_inner, pair_types} for a field."""
    canonical = cursor.type.get_canonical()
    if canonical.kind == cx.TypeKind.CONSTANTARRAY:
        return {"shape": "array",
                "element_type": canonical.element_type.get_canonical().spelling,
                "element_count": canonical.element_count}
    spelling = canonical.spelling

    m = STD_ARRAY_RE.match(spelling)
    if m:
        return {"shape": "array", "element_type": m.group(1).strip(),
                "element_count": int(m.group(2))}

    mo = STD_OPTIONAL_RE.match(spelling)
    if mo:
        return {"shape": "optional", "optional_inner": mo.group(1).strip()}

    mp = STD_PAIR_RE.match(spelling)
    if mp:
        args = split_template_args(mp.group(1))
        if len(args) == 2:
            return {"shape": "pair", "pair_types": (args[0], args[1])}

    if spelling.startswith(MAP_PREFIXES):
        return {"shape": "map"}
    if spelling.startswith(DYNAMIC_CONTAINER_PREFIXES):
        return {"shape": "dynamic"}
    return {"shape": "scalar", "element_type": spelling}


def extract_pair_arg(spelling: str) -> tuple[str, str] | None:
    """Find the first std::pair<A,B> inside `spelling` (e.g. a container's
    element type) and return (A, B)."""
    idx = spelling.find("std::pair<")
    if idx < 0:
        return None
    inner_start = idx + len("std::pair<")
    depth = 1
    i = inner_start
    while i < len(spelling) and depth > 0:
        if spelling[i] == "<":
            depth += 1
        elif spelling[i] == ">":
            depth -= 1
        i += 1
    inner = spelling[inner_start:i - 1]
    args = split_template_args(inner)
    return (args[0], args[1]) if len(args) == 2 else None


def note_special_shapes(prop: PropertyModel, unit: UnitModel,
                        enum_names: set) -> None:
    """Record optional/pair/flags registrations implied by a property."""
    if prop.shape == "optional" and prop.optional_inner:
        unit.note_optional(prop.optional_inner)
    if prop.shape == "pair" and prop.pair_types:
        unit.note_pair(*prop.pair_types)
    elif prop.shape in ("array", "dynamic"):
        pr = extract_pair_arg(prop.canonical_type)
        if pr:
            unit.note_pair(*pr)
    # A `Flags` property whose type is an enum needs the flags bridge so the
    # editor can build a combined value back from the checkboxes.
    if prop.metadata.get("Flags") is True and prop.canonical_type in enum_names:
        unit.note_flag_enum(prop.canonical_type)


def build_property(field_cursor, owner_qname: str, metadata: dict) -> PropertyModel:
    shape = classify_field(field_cursor)
    return PropertyModel(
        name=field_cursor.spelling,
        owner=owner_qname,
        declared_type=field_cursor.type.spelling,
        canonical_type=field_cursor.type.get_canonical().spelling,
        shape=shape["shape"],
        element_type=shape.get("element_type", ""),
        element_count=shape.get("element_count", 1),
        optional_inner=shape.get("optional_inner", ""),
        pair_types=shape.get("pair_types", ()),
        metadata=metadata,
    )


def collect_enum(cursor, unit: UnitModel, payload: str) -> None:
    model = EnumModel(
        qualified_name=qualified_name(cursor),
        underlying_type=cursor.enum_type.spelling,
        is_scoped=cursor.is_scoped_enum(),
        metadata=parse_payload(payload),
    )
    for child in cursor.get_children():
        if child.kind != cx.CursorKind.ENUM_CONSTANT_DECL:
            continue
        ann = annotation_of(child)
        meta = parse_payload(ann[1]) if ann and ann[0] == "enumerator" else {}
        model.enumerators.append(
            EnumeratorModel(child.spelling, child.enum_value, meta))
    unit.types.append(("enum", model))


def collect_struct(cursor, unit: UnitModel, payload: str) -> None:
    qname = qualified_name(cursor)
    meta = parse_payload(payload)
    register_all = meta.get("RegisterAll") is True

    # Post-order: nested annotated types are collected (and later emitted)
    # before the struct that contains them.
    for child in cursor.get_children():
        visit_type_decl(child, unit)

    model = StructModel(qualified_name=qname, metadata=meta)
    enum_names = unit.enum_names()
    for child in cursor.get_children():
        if child.kind != cx.CursorKind.FIELD_DECL:
            continue
        ann = annotation_of(child)
        is_prop = bool(ann and ann[0] == "property")
        if not is_prop and not register_all:
            continue
        is_public = child.access_specifier in (cx.AccessSpecifier.PUBLIC,
                                               cx.AccessSpecifier.INVALID)
        if not is_public:
            if is_prop:
                log(f"warning: skipping non-public property "
                    f"{qname}::{child.spelling}")
            continue
        prop_meta = parse_payload(ann[1]) if is_prop else {}
        prop = build_property(child, qname, prop_meta)
        note_special_shapes(prop, unit, enum_names)
        model.properties.append(prop)
    unit.types.append(("struct", model))


def visit_type_decl(cursor, unit: UnitModel) -> None:
    """Dispatch a single declaration cursor (struct/class/enum)."""
    if cursor.kind in (cx.CursorKind.STRUCT_DECL, cx.CursorKind.CLASS_DECL):
        if not cursor.is_definition():
            return
        ann = annotation_of(cursor)
        if ann and ann[0] == "component":
            collect_struct(cursor, unit, ann[1])
        else:
            # Unannotated record may still contain annotated inner types.
            for child in cursor.get_children():
                visit_type_decl(child, unit)
    elif cursor.kind == cx.CursorKind.ENUM_DECL:
        if not cursor.is_definition():
            return
        ann = annotation_of(cursor)
        if ann and ann[0] == "enum":
            collect_enum(cursor, unit, ann[1])


# ---------------------------------------------------------------------------
# Out-of-line (non-intrusive) registration: SIMMETA_REGISTER(...)
# ---------------------------------------------------------------------------

def build_type_index(tu) -> dict:
    """Map every struct/class definition's qualified name to its cursor,
    across the whole translation unit (not just the target header) so
    out-of-line registration can resolve types defined elsewhere."""
    index: dict = {}

    def walk(cursor) -> None:
        for child in cursor.get_children():
            if child.kind in (cx.CursorKind.STRUCT_DECL,
                              cx.CursorKind.CLASS_DECL) and child.is_definition():
                index.setdefault(qualified_name(child), child)
            if child.kind in (cx.CursorKind.NAMESPACE,
                              cx.CursorKind.STRUCT_DECL,
                              cx.CursorKind.CLASS_DECL,
                              cx.CursorKind.TRANSLATION_UNIT):
                walk(child)

    walk(tu.cursor)
    return index


def parse_register_payload(payload: str) -> tuple[str, dict, dict]:
    """Parse `Type, Component(...), Member(name, ...), ...` into
    (type_name, component_metadata, {member_name: metadata})."""
    parts = split_top_level(payload)
    if not parts:
        fail("SIMMETA_REGISTER: empty payload")
    type_name = parts[0].strip()
    component_meta: dict = {}
    member_meta: dict = {}
    call_re = re.compile(r"^(\w+)\s*\((.*)\)$", re.DOTALL)
    for entry in parts[1:]:
        m = call_re.match(entry)
        if not m:
            fail(f"SIMMETA_REGISTER({type_name}): expected Component(...) or "
                 f"Member(...), got {entry!r}")
        kind, inner = m.group(1), m.group(2)
        if kind == "Component":
            component_meta.update(parse_payload(inner))
        elif kind == "Member":
            sub = split_top_level(inner)
            if not sub:
                fail(f"SIMMETA_REGISTER({type_name}): Member() needs a name")
            name = sub[0].strip()
            member_meta[name] = parse_payload(", ".join(sub[1:]))
        else:
            fail(f"SIMMETA_REGISTER({type_name}): unknown entry {kind!r}")
    return type_name, component_meta, member_meta


def collect_register(cursor, payload: str, unit: UnitModel,
                     type_index: dict) -> None:
    type_name, component_meta, member_meta = parse_register_payload(payload)
    target = type_index.get(type_name)
    if target is None:
        fail(f"SIMMETA_REGISTER: type {type_name!r} not found in the "
             "translation unit (is its header included where the macro is?)")
    qname = qualified_name(target)
    model = StructModel(qualified_name=qname, metadata=component_meta,
                        external=True)
    enum_names = unit.enum_names()
    unknown = set(member_meta)
    for child in target.get_children():
        if child.kind != cx.CursorKind.FIELD_DECL:
            continue
        if child.access_specifier not in (cx.AccessSpecifier.PUBLIC,
                                          cx.AccessSpecifier.INVALID):
            continue
        meta = member_meta.get(child.spelling, {})
        unknown.discard(child.spelling)
        prop = build_property(child, qname, meta)
        note_special_shapes(prop, unit, enum_names)
        model.properties.append(prop)
    if unknown:
        fail(f"SIMMETA_REGISTER({type_name}): Member(...) names not found: "
             f"{', '.join(sorted(unknown))}")
    # External types are standalone; register them first so any later type that
    # embeds them is registered afterwards.
    unit.types.insert(0, ("struct", model))


def collect_unit(tu, header_path: str, header_include: str,
                 unit_name: str, type_index: dict) -> UnitModel:
    unit = UnitModel(header_path=header_path,
                     header_include=header_include,
                     unit_name=unit_name)
    target = os.path.realpath(header_path)

    def in_target(cursor) -> bool:
        f = cursor.location.file
        return f is not None and os.path.realpath(f.name) == target

    def walk(cursor) -> None:
        for child in cursor.get_children():
            if not in_target(child):
                continue
            ann = annotation_of(child)
            if ann and ann[0] == "register":
                collect_register(child, ann[1], unit, type_index)
            elif child.kind == cx.CursorKind.NAMESPACE:
                walk(child)
            else:
                visit_type_decl(child, unit)

    walk(tu.cursor)
    return unit


# ---------------------------------------------------------------------------
# Emission helpers
# ---------------------------------------------------------------------------

def cpp_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def cpp_literal(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = repr(value)
        return text if any(c in text for c in ".eE") else text + ".0"
    return cpp_string(str(value))


def rttr_metadata_pairs(meta: dict) -> list[tuple[str, object]]:
    """Map SimMeta domain metadata to the emitted (rpe.*) key/value pairs.

    Editor-selector flags and `Editor = Tag` collapse to a single
    `rpe.editor` value; component directives (RegisterAll) are dropped; every
    other key is mapped through KEY_MAP or passed through verbatim.
    """
    pairs: list[tuple[str, object]] = []
    editor_value = None
    for k, v in meta.items():
        if k in COMPONENT_DIRECTIVES:
            continue
        if k == "Editor":
            editor_value = EDITOR_VALUE_MAP.get(str(v).lower(), str(v).lower())
            continue
        if k in EDITOR_FLAG_MAP and v is True:
            editor_value = EDITOR_FLAG_MAP[k]
            continue
        pairs.append((KEY_MAP.get(k, k), v))
    if editor_value is not None:
        pairs.append(("rpe.editor", editor_value))
    return pairs


def metadata_calls(meta: dict) -> list[str]:
    return [f"rttr::metadata({cpp_string(k)}, {cpp_literal(v)})"
            for k, v in rttr_metadata_pairs(meta)]


def flecs_type_name(qualified: str) -> str:
    """Entity path used in the Flecs world; '::' is the path separator."""
    return qualified


# ---------------------------------------------------------------------------
# RTTR emission
# ---------------------------------------------------------------------------

def emit_rttr(unit: UnitModel, rpe_support: bool, out: list[str]) -> None:
    out.append("RTTR_PLUGIN_REGISTRATION")
    out.append("{")
    out.append("    using rttr::registration;")
    out.append("")
    for kind, model in unit.types:
        if kind == "enum":
            emit_rttr_enum(model, out)
        else:
            emit_rttr_struct(model, out)
    emit_rttr_support(unit, rpe_support, out)
    out.append("}")


def emit_rttr_enum(model: EnumModel, out: list[str]) -> None:
    q = model.qualified_name
    out.append(f"    registration::enumeration<{q}>({cpp_string(q)})")
    out.append("    (")
    entries: list[str] = []
    for e in model.enumerators:
        entries.append(f"        rttr::value({cpp_string(e.name)}, {q}::{e.name})")
    # RTTR has no per-enumerator metadata slot; the enum's own metadata is
    # mapped to the editor keys, while enumerator metadata is flattened as
    # "<Enumerator>.<Key>" (verbatim key, the form the editor reads back).
    for k, v in rttr_metadata_pairs(model.metadata):
        entries.append(f"        rttr::metadata({cpp_string(k)}, {cpp_literal(v)})")
    for e in model.enumerators:
        for k, v in e.metadata.items():
            entries.append(
                f"        rttr::metadata({cpp_string(e.name + '.' + k)}, "
                f"{cpp_literal(v)})")
    out.append(",\n".join(entries))
    out.append("    );")
    out.append("")


def emit_rttr_struct(model: StructModel, out: list[str]) -> None:
    q = model.qualified_name
    tag = "  // out-of-line (SIMMETA_REGISTER)" if model.external else ""
    out.append(f"    registration::class_<{q}>({cpp_string(q)}){tag}")
    class_meta = metadata_calls(model.metadata)
    if class_meta:
        out.append("    (")
        out.append(",\n".join(f"        {m}" for m in class_meta))
        out.append("    )")
    out.append("        .constructor<>()(rttr::policy::ctor::as_object)")
    for i, prop in enumerate(model.properties):
        terminator = ";" if i == len(model.properties) - 1 else ""
        prop_meta = metadata_calls(prop.metadata)
        if prop_meta:
            out.append(f"        .property({cpp_string(prop.name)}, "
                       f"&{q}::{prop.name})")
            out.append("        (")
            out.append(",\n".join(f"            {m}" for m in prop_meta))
            out.append(f"        ){terminator}")
        else:
            out.append(f"        .property({cpp_string(prop.name)}, "
                       f"&{q}::{prop.name}){terminator}")
    if not model.properties:
        out[-1] += ";"
    out.append("")


def emit_rttr_support(unit: UnitModel, rpe_support: bool,
                      out: list[str]) -> None:
    """Register the member shapes RTTR does not reflect on its own."""
    if not (unit.optionals or unit.pairs or unit.flag_enums):
        return
    out.append("    // --- Editor support for RTTR-invisible member shapes ---")
    for a, b in unit.pairs:
        if rpe_support:
            out.append(f"    rpe::registerPair<{a}, {b}>();")
        else:
            # PairSupport.h documents that plain first/second registration is
            # all the grid needs, so replicate it without depending on rpe.
            name = f"std::pair<{a},{b}>"
            out.append(f"    registration::class_<std::pair<{a}, {b}>>"
                       f"({cpp_string(name)})")
            out.append(f"        .property(\"first\", "
                       f"&std::pair<{a}, {b}>::first)")
            out.append(f"        .property(\"second\", "
                       f"&std::pair<{a}, {b}>::second);")
    if rpe_support:
        for inner in sorted(unit.optionals):
            out.append(f"    RPE_REGISTER_OPTIONAL({inner});")
        for enum_type in unit.flag_enums:
            out.append(f"    RPE_REGISTER_FLAGS({enum_type});")
    else:
        for inner in sorted(unit.optionals):
            out.append(f"    // std::optional<{inner}>: read-only without "
                       "rpe (build with --rpe-support to enable editing).")
        for enum_type in unit.flag_enums:
            out.append(f"    // flags enum {enum_type}: needs rpe FlagsBridge "
                       "(build with --rpe-support) to edit combined values.")
    out.append("")


# ---------------------------------------------------------------------------
# Flecs emission
# ---------------------------------------------------------------------------

def flecs_member_supported(prop: PropertyModel, unit: UnitModel) -> bool:
    known = unit.struct_names() | unit.enum_names() | FLECS_PRIMITIVES
    if prop.shape in ("dynamic", "optional", "pair", "map"):
        return False
    if prop.shape == "array":
        return prop.element_type in known
    return prop.canonical_type in known


def emit_flecs(unit: UnitModel, out: list[str]) -> None:
    out.append("namespace simmeta { namespace generated {")
    out.append("")
    out.append(f"bool RegisterFlecsTypes_{unit.unit_name}(flecs::world& world)")
    out.append("{")
    out.append("    bool allValid = true;")
    out.append("")
    for kind, model in unit.types:
        if kind == "enum":
            emit_flecs_enum(model, out)
        else:
            emit_flecs_struct(model, unit, out)
    out.append("    return allValid;")
    out.append("}")
    out.append("")
    out.append("}}  // namespace simmeta::generated")


def emit_flecs_enum(model: EnumModel, out: list[str]) -> None:
    q = model.qualified_name
    out.append(f"    {{  // enum {q}")
    out.append(f"        auto comp = world.component<{q}>("
               f"{cpp_string(flecs_type_name(q))});")
    out.append("        if (!comp.is_valid()) {")
    out.append("            allValid = false;")
    out.append("        } else {")
    for e in model.enumerators:
        out.append(f"            comp.constant({cpp_string(e.name)}, "
                   f"{q}::{e.name});")
    out.append("        }")
    out.append("    }")
    out.append("")


def emit_flecs_struct(model: StructModel, unit: UnitModel,
                      out: list[str]) -> None:
    q = model.qualified_name
    # Flecs mirrors the exact byte layout (member offsets, offsetof for
    # arrays). A polymorphic type carries a vtable pointer that invalidates
    # that mapping, so make it a compile error here rather than corruption at
    # runtime. (Non-standard-layout-but-non-polymorphic types — e.g. anything
    # holding a std::string/std::vector/std::map — mirror fine, so this is the
    # precondition to assert, not std::is_standard_layout.)
    out.append(f"    static_assert(!std::is_polymorphic_v<{q}>,")
    out.append(f"        \"SimMeta: cannot mirror polymorphic type {q} into "
               "Flecs (vtable breaks the byte layout)\");")
    out.append(f"    {{  // struct {q}")
    out.append(f"        auto comp = world.component<{q}>("
               f"{cpp_string(flecs_type_name(q))});")
    out.append("        if (!comp.is_valid()) {")
    out.append("            allValid = false;")
    out.append("        } else {")
    for prop in model.properties:
        if not flecs_member_supported(prop, unit):
            reason = {
                "dynamic": "a dynamically sized container",
                "optional": "a std::optional",
                "pair": "a std::pair",
                "map": "an associative container",
            }.get(prop.shape, "an unsupported member type")
            out.append(f"            // '{prop.name}' "
                       f"({prop.canonical_type}) is {reason}; no Flecs "
                       "struct-member mapping — accessible through RTTR.")
            continue
        min_v = prop.metadata.get("Min")
        max_v = prop.metadata.get("Max")
        has_range = (isinstance(min_v, (int, float))
                     and isinstance(max_v, (int, float))
                     and not isinstance(min_v, bool)
                     and not isinstance(max_v, bool))
        range_call = (f".range({cpp_literal(float(min_v))}, "
                      f"{cpp_literal(float(max_v))})" if has_range else "")
        if prop.shape == "array":
            out.append(
                f"            comp.member<{prop.element_type}>("
                f"{cpp_string(prop.name)}, {prop.element_count}, "
                f"offsetof({q}, {prop.name})){range_call};")
        else:
            out.append(
                f"            comp.member({cpp_string(prop.name)}, "
                f"&{q}::{prop.name}){range_call};")
    out.append("        }")
    out.append("    }")
    out.append("")


# ---------------------------------------------------------------------------
# File emission
# ---------------------------------------------------------------------------

def emit_unit(unit: UnitModel, rpe_support: bool) -> str:
    out: list[str] = []
    out.append("// ============================================================")
    out.append("//  GENERATED FILE — DO NOT EDIT.")
    out.append(f"//  Source : {unit.header_include}")
    out.append("//  Emitted by tools/metagen/metagen.py (SimMeta pipeline).")
    out.append("// ============================================================")
    out.append("")
    out.append(f"#include \"{unit.header_include}\"")
    out.append("")
    out.append("#include <rttr/registration>")
    out.append("#include <flecs.h>")
    out.append("")
    out.append("#include <cstddef>")
    out.append("#include <type_traits>")
    if rpe_support:
        if unit.optionals:
            out.append("#include <rpe/core/OptionalSupport.h>")
        if unit.flag_enums:
            out.append("#include <rpe/core/FlagsSupport.h>")
        if unit.pairs:
            out.append("#include <rpe/core/PairSupport.h>")
    out.append("")
    emit_rttr(unit, rpe_support, out)
    out.append("")
    emit_flecs(unit, out)
    out.append("")
    return "\n".join(out)


def model_as_json(unit: UnitModel) -> str:
    def as_dict(obj):
        if isinstance(obj, (StructModel, EnumModel, PropertyModel,
                            EnumeratorModel)):
            return {k: as_dict(v) for k, v in obj.__dict__.items()}
        if isinstance(obj, (list, tuple)):
            return [as_dict(v) for v in obj]
        return obj

    return json.dumps({
        "header": unit.header_path,
        "unit": unit.unit_name,
        "optionals": sorted(unit.optionals),
        "pairs": [list(p) for p in unit.pairs],
        "flag_enums": list(unit.flag_enums),
        "types": [{"kind": k, **as_dict(m)} for k, m in unit.types],
    }, indent=2)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def sanitize_unit_name(path: str) -> str:
    stem = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"\W", "_", stem)
    if re.match(r"^\d", name):
        name = "_" + name
    return name


def main() -> int:
    parser = argparse.ArgumentParser(
        description="SimMeta reflection code generator (libclang).")
    parser.add_argument("header", help="annotated header to process")
    parser.add_argument("--compile-commands", required=True, metavar="DIR",
                        help="directory containing compile_commands.json "
                             "(usually the CMake build directory)")
    parser.add_argument("--anchor", metavar="SOURCE",
                        help="source file of the same target; its entry in "
                             "the compilation database supplies the flags")
    parser.add_argument("--output", required=True, metavar="FILE",
                        help="generated .cpp path")
    parser.add_argument("--header-include", metavar="TEXT",
                        help="path to use in the generated #include "
                             "(defaults to the header's absolute path)")
    parser.add_argument("--unit-name", metavar="ID",
                        help="identifier for the generated registrar "
                             "(defaults to the sanitized header stem)")
    parser.add_argument("--emit-model", metavar="FILE",
                        help="also dump the parsed model as JSON (debugging)")
    parser.add_argument("--clang-library", metavar="PATH",
                        help="explicit libclang shared library path")
    parser.add_argument("--extra-arg", action="append", default=[],
                        help="additional compiler argument (repeatable)")
    parser.add_argument("--rpe-support", dest="rpe_support",
                        action="store_true", default=True,
                        help="emit the property-editor (rpe) bridges for "
                             "optional/flags/pair members (default)")
    parser.add_argument("--no-rpe-support", dest="rpe_support",
                        action="store_false",
                        help="stay standalone: do not include or call any rpe "
                             "bridge (optional/flags become read-only)")
    parser.add_argument("--permissive", action="store_true",
                        help="continue despite parse errors")
    args = parser.parse_args()

    if args.clang_library:
        cx.Config.set_library_file(args.clang_library)

    header = os.path.abspath(args.header)
    if not os.path.exists(header):
        fail(f"header not found: {header}")

    compile_args = load_compile_args(args.compile_commands, args.anchor)
    compile_args += args.extra_arg

    index = cx.Index.create()
    try:
        tu = index.parse(
            header,
            args=compile_args,
            options=cx.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES)
    except cx.TranslationUnitLoadError as exc:
        fail(f"libclang failed to parse {header}: {exc}")

    errors = [d for d in tu.diagnostics
              if d.severity >= cx.Diagnostic.Error]
    if errors:
        for d in errors:
            log(f"parse error: {d}")
        if not args.permissive:
            fail(f"{len(errors)} error(s) while parsing {header}")

    unit_name = args.unit_name or sanitize_unit_name(header)
    header_include = args.header_include or header
    type_index = build_type_index(tu)
    unit = collect_unit(tu, header, header_include, unit_name, type_index)

    if not unit.types:
        log(f"warning: no annotated types found in {header}")

    text = emit_unit(unit, args.rpe_support)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(text)

    if args.emit_model:
        with open(args.emit_model, "w", encoding="utf-8") as fh:
            fh.write(model_as_json(unit))

    struct_count = len(unit.struct_names())
    enum_count = len(unit.enum_names())
    log(f"{os.path.basename(header)} -> {args.output} "
        f"({struct_count} struct(s), {enum_count} enum(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
