#!/usr/bin/env python3
"""Self-contained smoke test for metagen.py.

Fabricates a build directory with a compile_commands.json entry (standing in
for what CMake exports), runs the generator against the example propulsion
header, and asserts that the emitted translation unit contains the expected
RTTR and Flecs registration code.

Run:  python3 tools/metagen/smoke_test.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
METAGEN = os.path.join(HERE, "metagen.py")
HEADER = os.path.join(
    ROOT, "plugins", "propulsion", "include", "propulsion",
    "TurbofanComponents.hpp")

EXPECTED_SNIPPETS = [
    # RTTR: structs, nested structs, enums, metadata, plugin registration.
    "RTTR_PLUGIN_REGISTRATION",
    "registration::class_<sim::propulsion::TurbofanEngine>",
    "registration::class_<sim::propulsion::TurbofanEngine::SpoolState>",
    "registration::class_<sim::propulsion::FuelSystem::TankState>",
    "registration::enumeration<sim::propulsion::IgniterMode>",
    "registration::enumeration<sim::propulsion::FuelSystem::TankState::Status>",
    'rttr::value("Continuous", sim::propulsion::IgniterMode::Continuous)',
    ".property(\"egtProbes\", &sim::propulsion::TurbofanEngine::egtProbes)",
    # SimMeta domain keys are mapped to the property editor's rpe.* keys.
    'rttr::metadata("rpe.min", 0.0)',
    'rttr::metadata("rpe.units", "kN")',
    'rttr::metadata("rpe.label", "Net Thrust")',
    'rttr::metadata("rpe.readOnly", true)',
    # Editor-selector flags / Editor tags collapse to a single rpe.editor.
    'rttr::metadata("rpe.editor", "file")',
    'rttr::metadata("rpe.editor", "savefile")',
    'rttr::metadata("rpe.editor", "dir")',
    'rttr::metadata("rpe.editor", "color")',
    'rttr::metadata("rpe.editor", "slider")',
    'rttr::metadata("rpe.editor", "text")',
    # Bitmask enum property.
    'rttr::metadata("rpe.flags", true)',
    # Enumerator display metadata is flattened for the editor to read back.
    'rttr::metadata("Continuous.DisplayName", "Continuous Relight")',
    # Domain-only keys the editor ignores are emitted verbatim.
    'rttr::metadata("Policy", "Replicated")',
    'rttr::metadata("Transient", true)',
    # Editor support for RTTR-invisible member shapes.
    "rpe::registerPair<double, double>();",
    "RPE_REGISTER_OPTIONAL(double);",
    "RPE_REGISTER_FLAGS(sim::propulsion::FailureFlags);",
    "#include <rpe/core/OptionalSupport.h>",
    # Out-of-line registration of an un-annotated type.
    "registration::class_<sim::propulsion::Nacelle>",
    "out-of-line (SIMMETA_REGISTER)",
    ".property(\"material\", &sim::propulsion::Nacelle::material)",
    # RegisterAll reflects every public member without per-member annotations.
    ".property(\"valveOpen\", &sim::propulsion::BleedAir::valveOpen)",
    # Flecs: registrar, safety check, members, arrays, enum constants.
    "bool RegisterFlecsTypes_TurbofanComponents(flecs::world& world)",
    "is_valid()",
    "comp.member(\"n1\", &sim::propulsion::TurbofanEngine::SpoolState::n1)",
    "offsetof(sim::propulsion::TurbofanEngine, egtProbes)",
    "offsetof(sim::propulsion::FuelSystem, tanks)",
    'comp.constant("Continuous", sim::propulsion::IgniterMode::Continuous);',
    # Layout safety: mirroring a polymorphic component is a compile error.
    "static_assert(!std::is_polymorphic_v<sim::propulsion::TurbofanEngine>",
    # Shapes with no Flecs mapping are documented in the output.
    "'pumpDutyCycles'",
    "'trimOffset'",
    "'operatingRange'",
    "'tankCapacities'",
]

ORDERING_PAIRS = [
    # Nested types must be registered before the type embedding them.
    ("component<sim::propulsion::TurbofanEngine::SpoolState>",
     "component<sim::propulsion::TurbofanEngine>("),
    ("component<sim::propulsion::FuelSystem::TankState>",
     "component<sim::propulsion::FuelSystem>("),
    ("component<sim::propulsion::FuelSystem::TankState::Status>",
     "component<sim::propulsion::FuelSystem::TankState>("),
]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="simmeta-smoke-") as build_dir:
        anchor = os.path.join(build_dir, "anchor.cpp")
        with open(anchor, "w", encoding="utf-8") as fh:
            fh.write("int main() { return 0; }\n")

        runtime_include = os.path.join(ROOT, "runtime", "include")
        plugin_include = os.path.join(
            ROOT, "plugins", "propulsion", "include")
        compile_commands = [{
            "directory": build_dir,
            "file": anchor,
            "arguments": [
                "clang++", "-std=c++17",
                f"-I{runtime_include}",
                f"-I{plugin_include}",
                "-c", anchor, "-o", "anchor.o",
            ],
        }]
        with open(os.path.join(build_dir, "compile_commands.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(compile_commands, fh)

        output = os.path.join(build_dir, "TurbofanComponents.simmeta.cpp")
        model = os.path.join(build_dir, "model.json")
        result = subprocess.run(
            [sys.executable, METAGEN, HEADER,
             "--compile-commands", build_dir,
             "--anchor", anchor,
             "--output", output,
             "--header-include", "propulsion/TurbofanComponents.hpp",
             "--emit-model", model],
            capture_output=True, text=True)

        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            print("FAIL: metagen.py exited with", result.returncode)
            return 1

        with open(output, encoding="utf-8") as fh:
            text = fh.read()

        failures = [s for s in EXPECTED_SNIPPETS if s not in text]
        for snippet in failures:
            print(f"FAIL: missing snippet: {snippet}")

        for first, second in ORDERING_PAIRS:
            if first in text and second in text:
                if text.index(first) > text.index(second):
                    failures.append((first, second))
                    print(f"FAIL: {first!r} must precede {second!r}")

        if failures:
            print(f"\n--- generated output ---\n{text}")
            return 1

        print(f"PASS: generated {len(text.splitlines())} lines; "
              "all snippets and ordering constraints satisfied")
        return 0


if __name__ == "__main__":
    sys.exit(main())
