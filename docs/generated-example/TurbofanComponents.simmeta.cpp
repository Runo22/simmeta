// ============================================================
//  GENERATED FILE — DO NOT EDIT.
//  Source : propulsion/TurbofanComponents.hpp
//  Emitted by tools/metagen/metagen.py (SimMeta pipeline).
// ============================================================

#include "propulsion/TurbofanComponents.hpp"

#include <rttr/registration>
#include <flecs.h>

#include <cstddef>
#include <type_traits>
#include <rpe/core/OptionalSupport.h>
#include <rpe/core/FlagsSupport.h>
#include <rpe/core/PairSupport.h>

RTTR_PLUGIN_REGISTRATION
{
    using rttr::registration;

    registration::class_<sim::propulsion::Nacelle>("sim::propulsion::Nacelle")  // out-of-line (SIMMETA_REGISTER)
    (
        rttr::metadata("rpe.label", "Nacelle"),
        rttr::metadata("rpe.category", "Propulsion")
    )
        .constructor<>()(rttr::policy::ctor::as_object)
        .property("dragCoefficient", &sim::propulsion::Nacelle::dragCoefficient)
        (
            rttr::metadata("rpe.label", "Drag Coefficient"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 2.0),
            rttr::metadata("rpe.decimals", 3)
        )
        .property("length", &sim::propulsion::Nacelle::length)
        .property("material", &sim::propulsion::Nacelle::material)
        (
            rttr::metadata("rpe.label", "Material"),
            rttr::metadata("rpe.editor", "text")
        );

    registration::enumeration<sim::propulsion::IgniterMode>("sim::propulsion::IgniterMode")
    (
        rttr::value("Off", sim::propulsion::IgniterMode::Off),
        rttr::value("Automatic", sim::propulsion::IgniterMode::Automatic),
        rttr::value("Continuous", sim::propulsion::IgniterMode::Continuous),
        rttr::metadata("rpe.label", "Igniter Mode"),
        rttr::metadata("rpe.tooltip", "Exciter box operating mode"),
        rttr::metadata("Off.DisplayName", "Off"),
        rttr::metadata("Automatic.DisplayName", "Automatic (FADEC)"),
        rttr::metadata("Continuous.DisplayName", "Continuous Relight"),
        rttr::metadata("Continuous.Description", "Both exciters energized")
    );

    registration::enumeration<sim::propulsion::FailureFlags>("sim::propulsion::FailureFlags")
    (
        rttr::value("None", sim::propulsion::FailureFlags::None),
        rttr::value("FanStall", sim::propulsion::FailureFlags::FanStall),
        rttr::value("OverTemp", sim::propulsion::FailureFlags::OverTemp),
        rttr::value("OilPressure", sim::propulsion::FailureFlags::OilPressure),
        rttr::metadata("rpe.label", "Failure Flags"),
        rttr::metadata("FanStall.DisplayName", "Fan Stall"),
        rttr::metadata("OverTemp.DisplayName", "Over-temperature"),
        rttr::metadata("OilPressure.DisplayName", "Low Oil Pressure")
    );

    registration::class_<sim::propulsion::TurbofanEngine::SpoolState>("sim::propulsion::TurbofanEngine::SpoolState")
    (
        rttr::metadata("rpe.label", "Spool Speeds")
    )
        .constructor<>()(rttr::policy::ctor::as_object)
        .property("n1", &sim::propulsion::TurbofanEngine::SpoolState::n1)
        (
            rttr::metadata("rpe.label", "N1"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 120.0),
            rttr::metadata("rpe.step", 0.1),
            rttr::metadata("rpe.units", "%")
        )
        .property("n2", &sim::propulsion::TurbofanEngine::SpoolState::n2)
        (
            rttr::metadata("rpe.label", "N2"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 120.0),
            rttr::metadata("rpe.step", 0.1),
            rttr::metadata("rpe.units", "%")
        );

    registration::class_<sim::propulsion::TurbofanEngine>("sim::propulsion::TurbofanEngine")
    (
        rttr::metadata("rpe.category", "Propulsion"),
        rttr::metadata("rpe.label", "Turbofan Engine"),
        rttr::metadata("Policy", "Replicated")
    )
        .constructor<>()(rttr::policy::ctor::as_object)
        .property("thrust", &sim::propulsion::TurbofanEngine::thrust)
        (
            rttr::metadata("rpe.label", "Net Thrust"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 400.0),
            rttr::metadata("rpe.step", 0.5),
            rttr::metadata("rpe.units", "kN"),
            rttr::metadata("rpe.readOnly", true)
        )
        .property("throttle", &sim::propulsion::TurbofanEngine::throttle)
        (
            rttr::metadata("rpe.label", "Throttle Lever"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 1.0),
            rttr::metadata("rpe.step", 0.01),
            rttr::metadata("rpe.decimals", 3),
            rttr::metadata("rpe.editor", "slider")
        )
        .property("egtProbes", &sim::propulsion::TurbofanEngine::egtProbes)
        (
            rttr::metadata("rpe.label", "EGT Probes"),
            rttr::metadata("rpe.min", -50.0),
            rttr::metadata("rpe.max", 1200.0),
            rttr::metadata("rpe.units", "degC"),
            rttr::metadata("rpe.readOnly", true)
        )
        .property("spools", &sim::propulsion::TurbofanEngine::spools)
        (
            rttr::metadata("rpe.label", "Spools")
        )
        .property("igniter", &sim::propulsion::TurbofanEngine::igniter)
        (
            rttr::metadata("rpe.label", "Igniter")
        )
        .property("failures", &sim::propulsion::TurbofanEngine::failures)
        (
            rttr::metadata("rpe.label", "Active Failures"),
            rttr::metadata("rpe.flags", true)
        )
        .property("trimOffset", &sim::propulsion::TurbofanEngine::trimOffset)
        (
            rttr::metadata("rpe.label", "Trim Offset"),
            rttr::metadata("rpe.units", "%")
        )
        .property("cowlTint", &sim::propulsion::TurbofanEngine::cowlTint)
        (
            rttr::metadata("rpe.label", "Cowl Tint"),
            rttr::metadata("rpe.editor", "color")
        )
        .property("maintenanceNotes", &sim::propulsion::TurbofanEngine::maintenanceNotes)
        (
            rttr::metadata("rpe.label", "Maintenance Notes"),
            rttr::metadata("rpe.editor", "text")
        )
        .property("performanceDeckPath", &sim::propulsion::TurbofanEngine::performanceDeckPath)
        (
            rttr::metadata("rpe.label", "Performance Deck"),
            rttr::metadata("rpe.tooltip", "Engine performance deck (.csv)"),
            rttr::metadata("rpe.editor", "file")
        )
        .property("logExportPath", &sim::propulsion::TurbofanEngine::logExportPath)
        (
            rttr::metadata("rpe.label", "Log Export"),
            rttr::metadata("rpe.tooltip", "Where to write the engine log"),
            rttr::metadata("rpe.editor", "savefile")
        )
        .property("fuelFlow", &sim::propulsion::TurbofanEngine::fuelFlow)
        (
            rttr::metadata("Transient", true),
            rttr::metadata("rpe.readOnly", true),
            rttr::metadata("rpe.units", "kg/h")
        );

    registration::enumeration<sim::propulsion::FuelSystem::TankState::Status>("sim::propulsion::FuelSystem::TankState::Status")
    (
        rttr::value("Sealed", sim::propulsion::FuelSystem::TankState::Status::Sealed),
        rttr::value("Feeding", sim::propulsion::FuelSystem::TankState::Status::Feeding),
        rttr::value("Crossfeed", sim::propulsion::FuelSystem::TankState::Status::Crossfeed),
        rttr::metadata("rpe.label", "Tank Status"),
        rttr::metadata("Sealed.DisplayName", "Sealed"),
        rttr::metadata("Feeding.DisplayName", "Feeding"),
        rttr::metadata("Crossfeed.DisplayName", "Crossfeed")
    );

    registration::class_<sim::propulsion::FuelSystem::TankState>("sim::propulsion::FuelSystem::TankState")
    (
        rttr::metadata("rpe.label", "Fuel Tank")
    )
        .constructor<>()(rttr::policy::ctor::as_object)
        .property("quantity", &sim::propulsion::FuelSystem::TankState::quantity)
        (
            rttr::metadata("rpe.label", "Quantity"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 12000.0),
            rttr::metadata("rpe.step", 1.0),
            rttr::metadata("rpe.units", "kg")
        )
        .property("status", &sim::propulsion::FuelSystem::TankState::status)
        (
            rttr::metadata("rpe.label", "Status")
        );

    registration::class_<sim::propulsion::FuelSystem>("sim::propulsion::FuelSystem")
    (
        rttr::metadata("rpe.category", "Fuel"),
        rttr::metadata("rpe.label", "Fuel System"),
        rttr::metadata("Policy", "Replicated")
    )
        .constructor<>()(rttr::policy::ctor::as_object)
        .property("tanks", &sim::propulsion::FuelSystem::tanks)
        (
            rttr::metadata("rpe.label", "Tanks")
        )
        .property("tankCapacities", &sim::propulsion::FuelSystem::tankCapacities)
        (
            rttr::metadata("rpe.label", "Tank Capacities"),
            rttr::metadata("rpe.units", "kg")
        )
        .property("operatingRange", &sim::propulsion::FuelSystem::operatingRange)
        (
            rttr::metadata("rpe.label", "Operating Range"),
            rttr::metadata("rpe.units", "kg")
        )
        .property("fuelModelDirectory", &sim::propulsion::FuelSystem::fuelModelDirectory)
        (
            rttr::metadata("rpe.label", "Fuel Model Directory"),
            rttr::metadata("rpe.tooltip", "Directory holding fuel density tables"),
            rttr::metadata("rpe.editor", "dir")
        )
        .property("pumpDutyCycles", &sim::propulsion::FuelSystem::pumpDutyCycles)
        (
            rttr::metadata("rpe.label", "Pump Duty Cycles"),
            rttr::metadata("rpe.min", 0.0),
            rttr::metadata("rpe.max", 1.0),
            rttr::metadata("rpe.readOnly", true)
        );

    registration::class_<sim::propulsion::BleedAir>("sim::propulsion::BleedAir")
    (
        rttr::metadata("rpe.category", "Propulsion"),
        rttr::metadata("rpe.label", "Bleed Air")
    )
        .constructor<>()(rttr::policy::ctor::as_object)
        .property("pressure", &sim::propulsion::BleedAir::pressure)
        .property("temperature", &sim::propulsion::BleedAir::temperature)
        .property("valveOpen", &sim::propulsion::BleedAir::valveOpen);

    // --- Editor support for RTTR-invisible member shapes ---
    rpe::registerPair<double, double>();
    RPE_REGISTER_OPTIONAL(double);
    RPE_REGISTER_FLAGS(sim::propulsion::FailureFlags);

}

namespace simmeta { namespace generated {

bool RegisterFlecsTypes_TurbofanComponents(flecs::world& world)
{
    bool allValid = true;

    static_assert(!std::is_polymorphic_v<sim::propulsion::Nacelle>,
        "SimMeta: cannot mirror polymorphic type sim::propulsion::Nacelle into Flecs (vtable breaks the byte layout)");
    {  // struct sim::propulsion::Nacelle
        auto comp = world.component<sim::propulsion::Nacelle>("sim::propulsion::Nacelle");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.member("dragCoefficient", &sim::propulsion::Nacelle::dragCoefficient).range(0.0, 2.0);
            comp.member("length", &sim::propulsion::Nacelle::length);
            // 'material' (std::basic_string<char>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
        }
    }

    {  // enum sim::propulsion::IgniterMode
        auto comp = world.component<sim::propulsion::IgniterMode>("sim::propulsion::IgniterMode");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.constant("Off", sim::propulsion::IgniterMode::Off);
            comp.constant("Automatic", sim::propulsion::IgniterMode::Automatic);
            comp.constant("Continuous", sim::propulsion::IgniterMode::Continuous);
        }
    }

    {  // enum sim::propulsion::FailureFlags
        auto comp = world.component<sim::propulsion::FailureFlags>("sim::propulsion::FailureFlags");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.constant("None", sim::propulsion::FailureFlags::None);
            comp.constant("FanStall", sim::propulsion::FailureFlags::FanStall);
            comp.constant("OverTemp", sim::propulsion::FailureFlags::OverTemp);
            comp.constant("OilPressure", sim::propulsion::FailureFlags::OilPressure);
        }
    }

    static_assert(!std::is_polymorphic_v<sim::propulsion::TurbofanEngine::SpoolState>,
        "SimMeta: cannot mirror polymorphic type sim::propulsion::TurbofanEngine::SpoolState into Flecs (vtable breaks the byte layout)");
    {  // struct sim::propulsion::TurbofanEngine::SpoolState
        auto comp = world.component<sim::propulsion::TurbofanEngine::SpoolState>("sim::propulsion::TurbofanEngine::SpoolState");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.member("n1", &sim::propulsion::TurbofanEngine::SpoolState::n1).range(0.0, 120.0);
            comp.member("n2", &sim::propulsion::TurbofanEngine::SpoolState::n2).range(0.0, 120.0);
        }
    }

    static_assert(!std::is_polymorphic_v<sim::propulsion::TurbofanEngine>,
        "SimMeta: cannot mirror polymorphic type sim::propulsion::TurbofanEngine into Flecs (vtable breaks the byte layout)");
    {  // struct sim::propulsion::TurbofanEngine
        auto comp = world.component<sim::propulsion::TurbofanEngine>("sim::propulsion::TurbofanEngine");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.member("thrust", &sim::propulsion::TurbofanEngine::thrust).range(0.0, 400.0);
            comp.member("throttle", &sim::propulsion::TurbofanEngine::throttle).range(0.0, 1.0);
            comp.member<float>("egtProbes", 4, offsetof(sim::propulsion::TurbofanEngine, egtProbes)).range(-50.0, 1200.0);
            comp.member("spools", &sim::propulsion::TurbofanEngine::spools);
            comp.member("igniter", &sim::propulsion::TurbofanEngine::igniter);
            comp.member("failures", &sim::propulsion::TurbofanEngine::failures);
            // 'trimOffset' (std::optional<double>) is a std::optional; no Flecs struct-member mapping — accessible through RTTR.
            // 'cowlTint' (std::basic_string<char>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
            // 'maintenanceNotes' (std::basic_string<char>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
            // 'performanceDeckPath' (std::basic_string<char>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
            // 'logExportPath' (std::basic_string<char>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
            comp.member("fuelFlow", &sim::propulsion::TurbofanEngine::fuelFlow);
        }
    }

    {  // enum sim::propulsion::FuelSystem::TankState::Status
        auto comp = world.component<sim::propulsion::FuelSystem::TankState::Status>("sim::propulsion::FuelSystem::TankState::Status");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.constant("Sealed", sim::propulsion::FuelSystem::TankState::Status::Sealed);
            comp.constant("Feeding", sim::propulsion::FuelSystem::TankState::Status::Feeding);
            comp.constant("Crossfeed", sim::propulsion::FuelSystem::TankState::Status::Crossfeed);
        }
    }

    static_assert(!std::is_polymorphic_v<sim::propulsion::FuelSystem::TankState>,
        "SimMeta: cannot mirror polymorphic type sim::propulsion::FuelSystem::TankState into Flecs (vtable breaks the byte layout)");
    {  // struct sim::propulsion::FuelSystem::TankState
        auto comp = world.component<sim::propulsion::FuelSystem::TankState>("sim::propulsion::FuelSystem::TankState");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.member("quantity", &sim::propulsion::FuelSystem::TankState::quantity).range(0.0, 12000.0);
            comp.member("status", &sim::propulsion::FuelSystem::TankState::status);
        }
    }

    static_assert(!std::is_polymorphic_v<sim::propulsion::FuelSystem>,
        "SimMeta: cannot mirror polymorphic type sim::propulsion::FuelSystem into Flecs (vtable breaks the byte layout)");
    {  // struct sim::propulsion::FuelSystem
        auto comp = world.component<sim::propulsion::FuelSystem>("sim::propulsion::FuelSystem");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.member<sim::propulsion::FuelSystem::TankState>("tanks", 3, offsetof(sim::propulsion::FuelSystem, tanks));
            // 'tankCapacities' (std::map<std::basic_string<char>, double>) is an associative container; no Flecs struct-member mapping — accessible through RTTR.
            // 'operatingRange' (std::pair<double, double>) is a std::pair; no Flecs struct-member mapping — accessible through RTTR.
            // 'fuelModelDirectory' (std::basic_string<char>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
            // 'pumpDutyCycles' (std::vector<float>) is a dynamically sized container; no Flecs struct-member mapping — accessible through RTTR.
        }
    }

    static_assert(!std::is_polymorphic_v<sim::propulsion::BleedAir>,
        "SimMeta: cannot mirror polymorphic type sim::propulsion::BleedAir into Flecs (vtable breaks the byte layout)");
    {  // struct sim::propulsion::BleedAir
        auto comp = world.component<sim::propulsion::BleedAir>("sim::propulsion::BleedAir");
        if (!comp.is_valid()) {
            allValid = false;
        } else {
            comp.member("pressure", &sim::propulsion::BleedAir::pressure);
            comp.member("temperature", &sim::propulsion::BleedAir::temperature);
            comp.member("valveOpen", &sim::propulsion::BleedAir::valveOpen);
        }
    }

    return allValid;
}

}}  // namespace simmeta::generated
