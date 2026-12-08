# archetype file -> (NAICS code, our sector) crosswalk. archetype_*.py files ONLY.
# NAICS codes per NAICS 2022 Canada / US 6-digit, matched to the archetype's
# described product/process.
CROSSWALK = {
    # ---- Chemicals (NAICS 325xxx) ----
    'archetype_ammonia_manufacturing.py':              ('325311', 'Chemicals'),  # Nitrogenous Fertilizer Mfg
    'archetype_phosphatic_fertilizers_manufacturing.py':('325312', 'Chemicals'), # Phosphatic Fertilizer Mfg
    'archetype_naphtha_petrochemicals.py':              ('325110', 'Chemicals'),  # Petrochemical Mfg
    'archetype_polyethylene_manufacturing.py':          ('325211', 'Chemicals'),  # Plastics Material and Resin Mfg
    'archetype_synthetic_rubber_manufacturing.py':      ('325212', 'Chemicals'),  # Synthetic Rubber Mfg
    'archetype_crude_cyclic_manufacturing.py':          ('325194', 'Chemicals'),  # Cyclic Crude/Intermediate Mfg
    'archetype_carbon_black_manufacturing.py':          ('325180', 'Chemicals'),  # Other Basic Inorganic Chemical Mfg
    'archetype_ethanol_plant_final.py':       ('325193', 'Chemicals'),  # Ethyl Alcohol Mfg -- map_sector('325193') resolves to 'Chemicals' in this pipeline (01_setup_constants_and_price_lookups.py)
    # ---- Pulp and Paper (NAICS 322110 / 322121 / 322130) ----
    # DELIBERATELY NOT MAPPED. ISAL's kraft_*/sulfite_* pulp, paper and
    # paperboard mill files, market_pulp_recycling.py, paper_forming.py and
    # paperboard_forming.py are not used: for the Pulp & Paper subsector this
    # pipeline keeps its NRCan/NREL-based boiler/process/CHP and temperature
    # split. (Only the archetype_*.py files below are used. NAICS 322291
    # Sanitary Paper Products comes from archetype_sanitary_product_manufacturing.py,
    # an archetype_ file, and is retained.)
    # ---- Other Manufacturing (NAICS 311/312 food & beverage) ----
    'archetype_animal_slaughtering.py':       ('311611', 'Other Manufacturing'),
    'archetype_poultry_manufacturing.py':     ('311615', 'Other Manufacturing'),
    'archetype_meat_byproducts.py':           ('311613', 'Other Manufacturing'),
    'archetype_cheese_manufacturing.py':      ('311513', 'Other Manufacturing'),
    'archetype_fluid_milk_manufacturing.py':  ('311511', 'Other Manufacturing'),
    'archetype_breweries.py':                 ('312120', 'Other Manufacturing'),
    'archetype_distilleries_v2.py':           ('312140', 'Other Manufacturing'),
    'archetype_cane_sugar_manufacturing.py':  ('311314', 'Other Manufacturing'),
    'archetype_beet_sugar.py':                ('311313', 'Other Manufacturing'),
    'archetype_soybean_manufacturing.py':     ('311224', 'Other Manufacturing'),
    'archetype_fats_and_oil_blending.py':     ('311225', 'Other Manufacturing'),
    'archetype_cereal_manufacturing.py':      ('311230', 'Other Manufacturing'),
    'archetype_cornmeal_snacks_manufacturing.py': ('311919', 'Other Manufacturing'),
    'archetype_potatoe_snacks_manufacturing.py':  ('311919', 'Other Manufacturing'),
    'archetype_dried_potatoes_manufacturing.py':  ('311423', 'Other Manufacturing'),
    'archetype_frozen_vegetables_manufacturing.py':('311411', 'Other Manufacturing'),
    'archetype_tomatoe_processing.py':        ('311421', 'Other Manufacturing'),
    'archetype_speciality_canning.py':        ('311422', 'Other Manufacturing'),
    'archetype_salt_manufacturing.py':        ('311942', 'Other Manufacturing'),  # Spice/salt/extract mfg (assumes processed, not mined)
    'archetype_sanitary_product_manufacturing.py': ('322291', 'Pulp and Paper'),  # Sanitary Paper Product Mfg
    'archetype_wet_corn_plant_v4.0.py':       ('311221', 'Other Manufacturing'),  # Wet Corn Milling
}
