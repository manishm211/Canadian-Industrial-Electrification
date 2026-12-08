"""Helpers that read temperatures from live ISAL archetype objects (used by run_archetypes.py).

The units CSV that ISAL's code writes shows 25 degC for most steam flows (see get_flow_temp), so
temperatures are read from the Unit/Flow objects instead. MANUAL_TEMP_OVERRIDES documents the few
units for which the archetype specifies no temperature anywhere.
"""


def unit_process_temp(unit):
    """Heuristic: max of any coefficient key containing 'temp' (case-insens),
    excluding inlet-only keys like 't_in'; also checks the Unit object's own
    .temperature attribute directly, which many archetype files set
    instead of (or in addition to) a coefficient key."""
    temps = []
    if getattr(unit, 'temperature', None) is not None:
        try:
            temps.append(float(unit.temperature))
        except (TypeError, ValueError):
            pass
    for k, v in (unit.coefficients or {}).items():
        kl = k.lower()
        if 'temp' in kl and 't_in' not in kl and isinstance(v, (int, float)):
            temps.append(v)
        # Additional naming conventions used by several archetype authors
        # that don't contain the substring 'temp': 't_out', 'unit_t',
        # 't_unit', 't_top', 't_bottom'. 't_in' is still excluded -- it's
        # an inlet reference temperature (e.g. a compressor's ambient
        # inlet), not the unit's actual operating/process temperature.
        if kl in ('t_out', 'unit_t', 't_unit', 't_top', 't_bottom') and isinstance(v, (int, float)):
            temps.append(v)
    return max(temps) if temps else None

def find_flow(flowlist, name):
    for f in flowlist:
        if f.attributes['name'] == name:
            return f
    return None

def tier(temp_c):
    if temp_c is None:
        return None
    if temp_c < 200:
        return 'Low'
    if temp_c <= 700:
        return 'Medium'
    return 'High'

def get_flow_temp(attrs):
    """Read a flow's temperature, preferring the capitalized 'Temperature'
    key when present over the Flow class's own lowercase 'temperature'
    attribute. Archetype files most commonly set a Steam flow's temperature
    under 'Temperature' rather than 'temperature'; because set_flow() sets
    attributes[key] = value for every key in the returned dict, the
    capitalized key is added alongside the untouched lowercase attribute
    (left at the Flow() constructor's 25 degC default) rather than
    replacing it, so the intended value is only reachable by checking
    'Temperature' first."""
    if 'Temperature' in attrs and attrs['Temperature'] is not None:
        return attrs['Temperature']
    return attrs.get('temperature')

# ─────────────────────────────────────────────────────────────────────────
# MANUAL OVERRIDES: units where NEITHER the archetype's own coefficients nor
# its flow temperatures specify a value at all (a genuine gap in the
# archetype's own model, confirmed by reading the unit's full source code),
# OR where the value exists but our heuristic can't reach it (e.g. only set
# on an output-flow attribute rather than a coefficient). Each is a
# documented, sourced engineering-judgment call, not read directly from the
# archetype -- flagged as such wherever used downstream.
MANUAL_TEMP_OVERRIDES = {
    # (archetype_file, unit_name): (temp_C, rationale)
    ('archetype_wet_corn_plant_v4.0.py', 'Germ Dryer'): (
        90, "Set as a local variable ('exhaust_temp = 90') inside the "
            "unit's calculation function rather than a coefficient-dict "
            "entry, so it is not reachable by the coefficient-key scan."),
    ('archetype_wet_corn_plant_v4.0.py', 'Vaporizer'): (
        78.2, "Present in the archetype's own code, just not reachable by "
              "the coefficient-dict heuristic: the unit's OUTPUT flow "
              "hardcodes 'temperature': 78.2 (ethanol's boiling point) "
              "directly rather than via a coefficient key."),
    ('archetype_cheese_manufacturing.py', 'Whey Spray Drying'): (
        90, "No temp specified in archetype code. Spray dryer inlet air "
            "runs ~180-220C, but the PRODUCT stays near the evaporative "
            "wet-bulb temp (~40-90C) because evaporative cooling limits "
            "material temperature -- standard justification (e.g. NREL "
            "industrial process heat characterizations) for classifying "
            "spray drying as Low-tier despite hot inlet air."),
    ('archetype_beet_sugar.py', 'Pulp drying'): (
        450, "No temp specified in archetype code. Beet pulp drying uses "
             "direct-fired ROTARY DRUM dryers (unlike spray drying) with "
             "inlet gas temps commonly 400-800C in industry references "
             "(DOE/AMO), needed for the fast moisture removal a fibrous "
             "solid requires -- placed at the low end of that range "
             "pending literature confirmation for a Canadian beet mill."),
    ('archetype_salt_manufacturing.py', 'Vacuum Pan Evaporators'): (
        120, "No temp specified in archetype code. Multi-effect VACUUM "
             "pan evaporators for brine/salt concentration operate below "
             "atmospheric boiling point by design (that's the point of "
             "vacuum operation); first-effect steam supply is typically "
             "~120-150C in industry references, later effects lower."),
    ('archetype_distilleries_v2.py', 'Bottler'): (
        110, "No temp specified in archetype code (Steam Demand given in "
             "kJ/L only). Bottling-line sanitization/heat-treat steam is "
             "a standard Low-tier utility application, typically <150C."),
    ('archetype_ethanol_plant_final.py', 'Vaporizer'): (
        78.2, "Present in the archetype's own code, just not reachable by "
              "the coefficient-dict heuristic: the unit's OUTPUT flow "
              "hardcodes 'temperature': 78.2 (ethanol's boiling point) "
              "directly rather than via a coefficient key."),
}
