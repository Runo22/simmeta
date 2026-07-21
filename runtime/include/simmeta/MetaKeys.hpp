#pragma once

/// @file MetaKeys.hpp
/// Canonical metadata key names shared by annotated headers, the code
/// generator, and every consumer of the reflected data (property editors,
/// serializers, network replication, ...).
///
/// SimMeta headers author metadata in this *domain* vocabulary. The generator
/// (tools/metagen/metagen.py) then maps it to whatever a consumer expects — for
/// the RTTR/Qt property editor (`rpe`) it emits the editor's `rpe.*` keys. The
/// mapping lives in one table in the generator, so the headers stay editor
/// agnostic: a new editor or a new key is a one-line change there, not a churn
/// across every header.
///
/// Generator mapping to the property editor (`rpe::hint::*`):
///
///     DisplayName  -> rpe.label        Min       -> rpe.min
///     Description  -> rpe.tooltip      Max       -> rpe.max
///     Tooltip      -> rpe.tooltip      Step      -> rpe.step
///     Units        -> rpe.units        Decimals  -> rpe.decimals
///     Category     -> rpe.category     ReadOnly  -> rpe.readOnly
///     Flags        -> rpe.flags
///
///     Editor = <Tag>  and the bare editor flags below  ->  rpe.editor = "<value>"
///         FilePath      -> "file"       Color      -> "color"
///         SaveFile      -> "savefile"   Multiline  -> "text"
///         DirectoryPath -> "dir"        Slider     -> "slider"
///
/// Domain-only keys the editor ignores (emitted verbatim for other consumers):
/// `Policy`, `Transient`, and any key not in the table above.

namespace simmeta::keys {

// --- Presentation ----------------------------------------------------------
inline constexpr const char* DisplayName = "DisplayName";
inline constexpr const char* Description = "Description";
inline constexpr const char* Tooltip     = "Tooltip";
inline constexpr const char* Category    = "Category";

// --- Numeric range / editing -----------------------------------------------
inline constexpr const char* Min      = "Min";
inline constexpr const char* Max      = "Max";
inline constexpr const char* Step     = "Step";
inline constexpr const char* Decimals = "Decimals";
inline constexpr const char* Units    = "Units";

// --- Editor selection -------------------------------------------------------
/// Explicit editor selection, value one of the editor tags below, e.g.
/// `Editor = Color`. Equivalent to the corresponding bare flag.
inline constexpr const char* Editor = "Editor";

/// Flag: the string property holds a path to a file (editors show a file
/// picker / open dialog).
inline constexpr const char* FilePath = "FilePath";
/// Flag: the string property holds a path to a file to be written (save
/// dialog).
inline constexpr const char* SaveFile = "SaveFile";
/// Flag: the string property holds a path to a directory.
inline constexpr const char* DirectoryPath = "DirectoryPath";
/// Flag: edit the value as a color (swatch + picker).
inline constexpr const char* Color = "Color";
/// Flag: edit a string as multi-line text.
inline constexpr const char* Multiline = "Multiline";
/// Flag: edit a numeric value with a slider (requires Min and Max).
inline constexpr const char* Slider = "Slider";

/// Flag: treat an enumeration property as a bitmask — shown decomposed
/// ("Fire | Poison") and edited through a multi-check editor. Editing combined
/// values needs the enum registered with the editor's flags bridge; the
/// generator emits that registration automatically for flag enums.
inline constexpr const char* Flags = "Flags";

// --- Lifecycle / access -----------------------------------------------------
/// Flag: excluded from persistence (snapshots, scenario files).
inline constexpr const char* Transient = "Transient";
/// Flag: surfaced to UIs as non-editable (simulation output, not input).
inline constexpr const char* ReadOnly = "ReadOnly";

// --- Component-level directives ---------------------------------------------
/// Component-level flag: reflect ALL public data members of the struct, not
/// only the ones carrying a SIM_PROPERTY annotation. Members that also carry a
/// SIM_PROPERTY keep their explicit metadata. Consumed by the generator only —
/// never emitted as metadata.
inline constexpr const char* RegisterAll = "RegisterAll";

/// Component-level tag describing distribution behaviour, e.g. "Replicated",
/// "LocalOnly", "Recorded". Domain-only (the property editor ignores it).
inline constexpr const char* Policy = "Policy";

}  // namespace simmeta::keys
