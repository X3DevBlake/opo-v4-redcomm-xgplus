#!/usr/bin/env python3
"""Wave 2 High-Detail 2,500,000-sector Taxonomy (X01-X32, 78,125 each = 2,500,000 EXACT).

Merges with Wave 1 (`S01-S25` + `W01-W32` = 2,500,000) to deliver EXACTLY
5,000,000 unique sectors across 89 distinct 3D families!

Every Wave 2 sector carries HIGH-DETAIL engineering metadata:
  - standard_code (ISO/ASTM/ASME/IEEE/EN/SAE/NASA)
  - surface_finish (Ra µm, coatings, anodize, patina)
  - temp_range_c, rating_spec (IP/load/pressure/power class)
  - mass_est_kg, lod_tris, dna_sha1
"""
from __future__ import annotations

import hashlib

WAVE2_FAMILIES: dict[str, dict] = {
    "X01": {
        "archetype": "hydro_dam", "category": "Energy, Power & Megastructures", "label": "Hydroelectric & Gravity Dams",
        "unit": "m", "base_dims": (420.0, 95.0, 145.0), "density": 2400.0, "std": "USACE EM 1110-2-2200",
        "finish": "Form-Finished Concrete Ra 12.5 µm", "temp": "-30 to +55 °C", "rating": "PMF 10,000-yr Flood",
        "subtypes": ["Double-Curved Arch Dam", "Concrete Gravity Wall", "Buttress Hollow Dam", "Stepped Spillway Weir", "Pumped-Storage Headwall", "Embankment Rockfill Core", "Tidal Barrage Sluice", "Penstock Intake Tower", "Roller-Compacted Dam", "Fish-Ladder Bypass"],
        "materials": ["Mass Portland Concrete", "Silica-Fume HSC", "Post-Tension Tendon", "Stainless Sluice Gate", "Granite Riprap Armor", "Pozzolan Low-Heat Mix", "Epoxy Spillway Liner", "Duplex Rebar Cage", "Basalt Aggregate Core", "Geopolymer Sealant"],
        "conditions": ["Full Reservoir Head", "Active Spillway Foam", "Alpine Freeze-Thaw", "Seismic M8.5 Rated", "Low-Water Drought", "Turbid Flood Surge", "Night Floodlit Crest", "Misty Tailrace Plume", "High-Silt Basin", "Maintenance Dewater"],
        "scales": [f"Head-{k}m" for k in [18, 25, 35, 48, 62, 78, 95, 115, 135, 155, 180, 210, 240, 275, 310]],
        "configs": ["Single-Arch", "Multi-Arch", "Radial-Gate", "Flip-Bucket", "Ogee-Crest", "Dual-Intake"],
    },
    "X02": {
        "archetype": "tokamak", "category": "Energy, Power & Megastructures", "label": "Fusion Tokamak & Nuclear Reactors",
        "unit": "m", "base_dims": (28.0, 28.0, 24.0), "density": 7900.0, "std": "ASME BPVC Sec III / ITER",
        "finish": "Electropolished 316LN Ra 0.4 µm", "temp": "4 K to 150 MK (core)", "rating": "B_t 12 T · Q >= 10",
        "subtypes": ["D-Coil Fusion Tokamak", "Compact Spherical Torus", "Stellarator Helical Core", "Central Solenoid Stack", "Tungsten Divertor Ring", "Cryostat Vacuum Vessel", "SMR Modular Pressure", "Liquid-Metal Blanket", "NB-Injector Port Bay", "Tritium Breeding Cell"],
        "materials": ["REBCO HTS Tape", "Nb3Sn Superconductor", "316LN Cryogenic Steel", "Monoblock Tungsten", "Beryllium First-Wall", "C11000 Copper Busbar", "Borated Neutron Shield", "Inconel 718 Frame", "Helium-Cooled Ceramic", "Titanium Cryo-Strut"],
        "conditions": ["Active Plasma Burn", "4.2 K Cooldown", "Ramp-Up Ignition", "Maintenance Cutaway", "Disruption Mitigated", "Cryo-Vacuum Bake", "High-Beta H-Mode", "Diagnostic Port Open", "Quench-Protection", "Full-Power Steady"],
        "scales": [f"Pth-{k}MW" for k in [50, 100, 150, 250, 400, 500, 750, 1000, 1250, 1500, 2000, 2500, 3000, 3600, 4500]],
        "configs": ["12-Coil", "16-Coil", "18-Coil", "Double-Null", "Single-Null", "Compact-HTS"],
    },
    "X03": {
        "archetype": "solar_farm", "category": "Energy, Power & Megastructures", "label": "Solar Farms & Heliostat Arrays",
        "unit": "m", "base_dims": (180.0, 160.0, 68.0), "density": 2200.0, "std": "IEC 61215 / UL 2703",
        "finish": "AR-Coated Low-Iron Glass Ra 0.05 µm", "temp": "-40 to +85 °C", "rating": "1500 VDC · Hail 45mm",
        "subtypes": ["CSP Heliostat Power Tower", "Bifacial Tracker Field", "Perovskite Tandem Skid", "Floating Hydro-PV Array", "Agrivoltaic High-Clear", "Parabolic Trough Loop", "Carport Solar Canopy", "Microgrid Battery Yard", "Building-Integrated BIPV", "Desert Dust-Self-Clean"],
        "materials": ["Monocrystalline Si", "Silver-Back Heliostat", "Galvanized Torque Tube", "Tempered Anti-Reflect", "Anodized Al Frame", "Molten-Salt Receiver", "Copper String Bus", "HDPE Float Pontoon", "Carbon Tracker Arm", "EPDM Weather Seal"],
        "conditions": ["Peak Zenith Flux", "Morning Track Angle", "Afternoon Low-Sun", "Desert High-Albedo", "Coastal Salt-Mist", "Snow-Shed Tilt 55", "Cloud-Edge Transient", "Sand-Storm Stow", "Night Receiver Cool", "Fog Diffuse Mode"],
        "scales": [f"Array-{k}MW" for k in [0.5, 1, 2, 5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 500, 750]],
        "configs": ["Single-Axis", "Dual-Axis", "Radial-Tower", "Fixed-Tilt", "Bifacial-NS", "Floating-Grid"],
    },
    "X04": {
        "archetype": "wind_turbine", "category": "Energy, Power & Megastructures", "label": "Wind Turbines & Offshore Platforms",
        "unit": "m", "base_dims": (164.0, 48.0, 212.0), "density": 7850.0, "std": "IEC 61400-3 Offshore",
        "finish": "Marine Epoxy Polyurethane Ra 3.2 µm", "temp": "-35 to +50 °C", "rating": "Typhoon Class I · 15 MW",
        "subtypes": ["Offshore Jacket Turbine", "Floating Spar Buoy", "Semi-Submersible Tri-Hull", "Onshore Monopole Mast", "Direct-Drive Nacelle", "Shrouded Urban Rotor", "Twin-Rotor Concept", "Subsea Export Hub", "Helipad Service Deck", "Vertical Darrieus Mast"],
        "materials": ["S355ML Offshore Steel", "Carbon-Epoxy Spar Cap", "Glass-Fiber Airfoil", "Forged 42CrMo4 Shaft", "Copper Direct-Drive", "Safety-Yellow Jacket", "Marine Zinc Anodes", "PU Leading-Edge Tape", "Titanium Root Bolts", "High-Grout Pile Base"],
        "conditions": ["Rated Wind 11 m/s", "Storm Feather Cutout", "North Sea Swell 8m", "Calm Mist Idle", "Night Aviation Strobe", "Icing Blade Heat", "Salt-Spray Zone", "Maintenance Crane", "Golden Sunset Rim", "Deepwater 120m"],
        "scales": [f"Rotor-{k}m" for k in [48, 64, 82, 100, 118, 132, 148, 164, 180, 198, 216, 236, 252, 268, 290]],
        "configs": ["3-Blade-Up", "3-Blade-Down", "Jacket-4Leg", "Monopile", "Semi-Sub", "Tension-Leg"],
    },
    "X05": {
        "archetype": "maglev_train", "category": "Ports, Rail, Aviation & Orbit", "label": "High-Speed Maglev Trains & Stations",
        "unit": "m", "base_dims": (78.0, 10.5, 11.2), "density": 2700.0, "std": "EN 15227 / TSI HS-RST",
        "finish": "Aero Metallic Clearcoat Ra 0.4 µm", "temp": "-40 to +55 °C", "rating": "550 km/h · EDS Lev",
        "subtypes": ["Duck-Bill Bullet Maglev", "Hyper-Tube Vacuum Pod", "Urban Commuter EMU", "Double-Deck Express", "Airport Air-Link Train", "Elevated Glass Station", "Superconducting Guide", "Cargo Linear-Motor", "Articulated Light Rail", "Tilting Alpine Express"],
        "materials": ["Extruded 6005A Al", "Prepreg CFRP Nosecone", "Superconducting Bogie", "Acoustic Laminated Glass", "Prestressed Guideway", "Copper Linear Stator", "Ti-6Al-4V Coupler", "Aerogel Cabin Core", "Pearl-Navy Livery", "LED Platform Ribbon"],
        "conditions": ["500 km/h Cruise", "Station Dock Open", "Tunnel Portal Exit", "Night Cyan-Lit Beam", "Rain Spray Mist", "Snow-Cleared Track", "Regen Braking", "Crosswind Viaduct", "Autonomous Grade-4", "Sunrise Horizon"],
        "scales": [f"Consist-{k}c" for k in [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20]],
        "configs": ["EDS-Maglev", "EMS-Maglev", "Dual-Track", "Tube-Pod", "Canopy-Arch", "Island-Plat"],
    },
    "X06": {
        "archetype": "container_ship", "category": "Ports, Rail, Aviation & Orbit", "label": "Container Ships & Marine Cargo",
        "unit": "m", "base_dims": (366.0, 51.0, 62.0), "density": 7850.0, "std": "DNV / IMO SOLAS / MARPOL",
        "finish": "Antifouling Marine Coat Ra 6.3 µm", "temp": "-20 to +50 °C", "rating": "16,000 TEU · Ice-1C",
        "subtypes": ["Ultra-Large Box Ship", "Feeder Coastal Carrier", "Autonomous e-Barge", "Ro-Ro Vehicle Ferry", "LNG Membrane Tanker", "Heavy-Lift Crane Ship", "Bulk Ore Carrier", "Polar Icebreaker Cargo", "Wind-Rotor Assisted", "Cable-Laying Vessel"],
        "materials": ["AH36 Marine Hull Steel", "EH47 Hatch Coaming", "Epoxy Red Antifoul", "Corten ISO Containers", "Aluminum Bridge Mast", "Duplex Prop Shaft", "CuNi Ballast Pipe", "Low-Sulfur LNG Tank", "Titanium Sea Chest", "Composite Funnel"],
        "conditions": ["Fully Loaded Draft", "Open-Ocean Swell", "Canal Transit Slow", "Port Crane Unload", "Fog Horn Beacon", "Storm Green-Water", "Ballast Light Trim", "Arctic Ice Lane", "Night Deck Floods", "Shore-Power Plug"],
        "scales": [f"Cap-{k}kTEU" for k in [0.5, 1, 1.8, 2.5, 4, 5.5, 7, 8.5, 10, 12, 14, 16, 19, 22, 24]],
        "configs": ["Twin-Island", "Aft-Bridge", "Dual-Fuel", "Rotor-Sail", "Deck-Crane", "Autonomous"],
    },
    "X07": {
        "archetype": "airport_hangar", "category": "Ports, Rail, Aviation & Orbit", "label": "Airports, Vertiports & Hangars",
        "unit": "m", "base_dims": (145.0, 92.0, 28.0), "density": 7850.0, "std": "ICAO Annex 14 / NFPA 409",
        "finish": "PVDF Architectural Cladding Ra 1.6 µm", "temp": "-35 to +55 °C", "rating": "Code 4E · A380/eVTOL",
        "subtypes": ["Arched Steel Hangar", "Multi-Pad Vertiport Hub", "Glass Airside Concourse", "Jetway Air-Bridge Bay", "Cargo Freighter Apron", "MRO Paint-Bay Shell", "Solar Terminal Roof", "ATC Approach Annex", "Executive FBO Lounge", "Heli-Deck Superstructure"],
        "materials": ["Long-Span Truss A992", "Standing-Seam Al Zip", "Low-E Curtain Wall", "Biaxial Apron PCC", "Galvanized Hangar Door", "Foam-Deluge Piping", "Acoustic Baffle Liner", "LED Runway Centerline", "Carbon Blast Wall", "Anodized Mullion Grid"],
        "conditions": ["Active Turnaround", "Doors Full-Open", "Night Apron Floods", "Crosswind De-Ice", "Wet Rain Reflect", "Clear Morning Ops", "Autonomous Ground Ops", "High-Density 80/hr", "Emergency ARFF Standby", "Snow Removal"],
        "scales": [f"Span-{k}m" for k in [28, 36, 44, 54, 65, 78, 92, 108, 124, 142, 162, 184, 210, 240, 280]],
        "configs": ["Vault-Arch", "Cantilever", "Butterfly", "Clear-Span", "Dual-Bay", "Verti-Stack"],
    },
    "X08": {
        "archetype": "space_station", "category": "Ports, Rail, Aviation & Orbit", "label": "Orbital Stations & Space Habitats",
        "unit": "m", "base_dims": (128.0, 88.0, 88.0), "density": 2810.0, "std": "NASA-STD-5001 / ECSS",
        "finish": "Whipple Al + Gold MLI Ra 0.8 µm", "temp": "-150 to +125 °C", "rating": "101 kPa · 0.38–1.0 g",
        "subtypes": ["Rotating Torus Habitat", "Twin-Ring Centrifuge", "Modular Truss Station", "Lunar Gateway Node", "Orbital Shipyard Dock", "Zero-G Bio-Lab Ring", "Fuel Depot Cryo-Hub", "Solar-Sail Array Core", "Comms Relay Hub", "Commercial Space Hotel"],
        "materials": ["Al-Li 2195 Pressure", "Gold Kapton MLI", "Ti-6Al-4V Docking Ring", "CFRP Truss Longeron", "GaAs Triple-Junction", "Ammonia Radiator Fin", "Kevlar-Nextel Shield", "Fused-Silica Cupola", "BeCu Slip Ring", "SiC Mirror Array"],
        "conditions": ["LEO 420km Sunlight", "Orbital Night Eclipse", "Full Spin 1.0 g", "Docking Approach", "Solar-Storm Shelter", "EVA Airlock Active", "Reboost Thruster Burn", "Construction Truss", "Lagrange L1 Halo", "Lunar Orbit NRHO"],
        "scales": [f"Dia-{k}m" for k in [18, 28, 40, 54, 70, 88, 110, 136, 168, 204, 248, 300, 360, 440, 540]],
        "configs": ["Single-Torus", "Twin-Torus", "Cross-Truss", "Spoke-Wheel", "Cylinder-O", "Modular-X"],
    },
    "X09": {
        "archetype": "robot_arm", "category": "Machinery, Robotics & Silicon", "label": "6-Axis Articulated Industrial Robots",
        "unit": "mm", "base_dims": (1480.0, 760.0, 2150.0), "density": 7850.0, "std": "ISO 10218-1 / ISO 9283",
        "finish": "Powder-Coat Epoxy Ra 1.6 µm", "temp": "0 to +45 °C", "rating": "IP67 · ±0.02 mm Rep",
        "subtypes": ["6-Axis Heavy Payload", "Precision Cobot Arm", "Spot-Welding J-Arm", "Cleanroom Wafer Arm", "Dual-Arm Assembly", "Palletizing 4-Axis", "Painting Ex-Proof", "CNC Tender Gripper", "Laser-Cutting Head", "Surgical Micro-Arm"],
        "materials": ["Cast Ductile Iron Base", "Die-Cast AlSi12 Arm", "Harmonic-Drive Steel", "Hardened 20MnCr5 Gear", "Carbon Forearm Tube", "Copper Servo Stator", "Safety-Orange Enamel", "FKM Rotary Seals", "Flexible Cable Drag", "Ti-6Al-4V Gripper Jaw"],
        "conditions": ["Home Zero Pose", "Max-Reach Extended", "Pick-and-Place Mid", "Cleanroom Class-1", "Welding Arc Splash", "Foundry Heat Shield", "Washdown Food-Grade", "Collaborative Slow", "High-Speed Cycle", "Dual-Sync Pair"],
        "scales": [f"Pay-{k}kg" for k in [3, 5, 7, 10, 16, 25, 35, 50, 70, 100, 150, 210, 300, 450, 650]],
        "configs": ["Floor-Mount", "Wall-Mount", "Ceiling-Inv", "Linear-Rail", "AGV-Top", "Gantry-Drop"],
    },
    "X10": {
        "archetype": "turbofan", "category": "Machinery, Robotics & Silicon", "label": "Turbofan Jet & Rocket Engines",
        "unit": "mm", "base_dims": (3850.0, 2650.0, 2650.0), "density": 4430.0, "std": "FAA 14 CFR 33 / AS9100",
        "finish": "Thermal Barrier Coat Ra 0.4 µm", "temp": "-55 to +1650 °C", "rating": "Bypass 11:1 · 350 kN",
        "subtypes": ["High-Bypass Turbofan", "Geared Ultra-Fan", "Closed-Cycle Rocket", "Mach-3 Scramjet Duct", "Open-Rotor Propfan", "Cutaway Core Section", "Turboshaft Heli-Core", "Hydrogen Cryo-Engine", "Electric Ducted Core", "Vectoring Afterburner"],
        "materials": ["Ti-6Al-4V Wide-Chord", "Single-Crystal CMSX-4", "Inconel 718 Casing", "CMC Ceramic Matrix", "Carbon Fan Containment", "Copper Regen Channels", "3D-Printed AlSi10Mg", "Nickel Superalloy Disk", "YSZ Thermal Coating", "Tungsten Throat Ring"],
        "conditions": ["Takeoff Max Thrust", "Cutaway Inspection", "Cruise Mach 0.85", "Cold-Soak Start", "Reheat Afterburner", "Bird-Strike Test", "Bench Dyno Cell", "Sea-Level Static", "Vacuum Bell Burn", "Reverse-Thrust Open"],
        "scales": [f"Thr-{k}kN" for k in [12, 24, 42, 68, 95, 130, 170, 215, 270, 330, 400, 480, 580, 720, 900]],
        "configs": ["Chevron-Noz", "Cutaway-90", "Bell-Vacuum", "Coaxial-2S", "Geared-Fan", "Vector-3D"],
    },
    "X11": {
        "archetype": "planetary_gear", "category": "Machinery, Robotics & Silicon", "label": "Planetary Gearboxes & Drives",
        "unit": "mm", "base_dims": (540.0, 540.0, 420.0), "density": 7850.0, "std": "AGMA 6123 / ISO 6336",
        "finish": "Case-Ground Teeth Ra 0.25 µm", "temp": "-30 to +110 °C", "rating": "Ratio 5:1–64:1 · 97%",
        "subtypes": ["3-Planet Epicyclic Set", "Dual-Stage Reduction", "Strain-Wave Harmonic", "Cycloidal Pin Drive", "Bevel Right-Angle Box", "Spur Differential Hub", "Helical Wind Reducer", "Worm Self-Locking", "Split-Ring Servo Head", "Exposed Cutaway Train"],
        "materials": ["Case-Hard 18CrNiMo7", "Brass Bronze Carrier", "Nitrided 42CrMo4 Ring", "52100 Bearing Balls", "Anodized Al Housing", "PEEK Quiet Planet", "Ti-6Al-4V Input Shaft", "Nitrile Oil Seal", "Sintered Steel Hub", "Copper Cooling Coil"],
        "conditions": ["Exposed Dry Cutaway", "High-Torque Peak", "Oil-Splash Lubricated", "Low-Backlash <1arcmin", "Sub-Zero Grease", "Continuous S1 Duty", "Shock-Load Rated", "Cleanroom Vacuum", "High-RPM 8000", "Inline Coaxial"],
        "scales": [f"Trq-{k}Nm" for k in [25, 50, 90, 150, 240, 380, 600, 950, 1500, 2400, 3800, 6000, 9500, 15000, 24000]],
        "configs": ["1-Stage", "2-Stage", "3-Stage", "Flange-IEC", "Hollow-Bore", "Right-Angle"],
    },
    "X12": {
        "archetype": "silicon_wafer", "category": "Machinery, Robotics & Silicon", "label": "Microprocessors, GPUs & Wafers",
        "unit": "mm", "base_dims": (340.0, 240.0, 48.0), "density": 2329.0, "std": "SEMI M1 / JEDEC JESD22",
        "finish": "CMP Mirror Silicon Ra 0.0002 µm", "temp": "-40 to +105 °C", "rating": "2 nm GAA · HBM4",
        "subtypes": ["300mm Patterned Wafer", "Delidded Chiplet CPU", "AI Tensor GPU Package", "HBM4 12-Hi Stack", "Photonic Interposer", "GaN Power Die Array", "SiC Trench MOSFET", "Quantum Transmon Chip", "Coldplate Vapor Lid", "Ball-Grid Array Flip"],
        "materials": ["Prime Czochralski Si", "Copper Dual-Damascene", "EUV Litho Photoresist", "Gold Micro-Bump Array", "Silicon Nitride Pass", "AlN Ceramic Substrate", "Liquid-Metal TIM", "Sapphire Carrier", "SiGe Epitaxy Layer", "Low-k Organosilicate"],
        "conditions": ["Cleanroom ISO-3", "Probe-Card Test", "Delidded Macro Shot", "Cryo 10 mK Stage", "Reflow Solder Mount", "IR Thermal Load", "Bare Die Cutaway", "Cross-Section FIB", "High-Density 3D", "Laser-Diced Grid"],
        "scales": [f"Node-{k}nm" for k in [1.4, 2, 3, 4, 5, 7, 10, 14, 22, 28, 45, 65, 90, 130, 180]],
        "configs": ["Wafer-300", "Chiplet-2.5D", "3D-SoIC", "LGA-Socket", "BGA-Array", "Liquid-Plate"],
    },
    "X13": {
        "archetype": "dome_temple", "category": "High-Detail Architecture & Urban", "label": "Classical Domes, Temples & Halls",
        "unit": "m", "base_dims": (48.0, 48.0, 44.0), "density": 2650.0, "std": "IBC 2024 / Eurocode 6",
        "finish": "Honed Travertine / Patina Ra 3.2 µm", "temp": "-25 to +48 °C", "rating": "Civic Assembly · 500-yr",
        "subtypes": ["Ribbed Copper Rotunda", "Fluted Colonnade Hall", "Stepped Marble Pantheon", "Vaulted Capitol Dome", "Neoclassical Museum", "Octagonal Lantern Hall", "Open Courtyard Peristyle", "Observatory Brass Dome", "Amphitheater Pavilion", "Botanical Glass Rotunda"],
        "materials": ["Carrara White Marble", "Honed Roman Travertine", "Patina Copper Sheet", "Limestone Ashlar Block", "Fluted Granite Column", "Gilded Cupola Finial", "Cast Bronze Portal", "Lime Mortar Stucco", "Oculus Clear Glass", "Reinforced Drum Ring"],
        "conditions": ["Clear Morning Sun", "Golden Hour Relief", "Overcast Soft Light", "Night Uplighting", "Rain-Darkened Stone", "Snow-Dusted Cornice", "Coastal Patina Age", "Historic Restoration", "Festival Illuminated", "Section Cutaway"],
        "scales": [f"Dome-{k}m" for k in [8, 12, 16, 20, 24, 28, 32, 38, 44, 50, 58, 66, 76, 88, 102]],
        "configs": ["Rotunda", "Peripteral", "Cruciform", "Octagon", "Oculus-Open", "Double-Shell"],
    },
    "X14": {
        "archetype": "interchange", "category": "High-Detail Architecture & Urban", "label": "Interchanges & Highway Tunnels",
        "unit": "m", "base_dims": (180.0, 165.0, 32.0), "density": 2400.0, "std": "AASHTO Green Book / LRFD",
        "finish": "Broomed Concrete + SMA Ra 18 µm", "temp": "-35 to +55 °C", "rating": "HL-93 Live Load",
        "subtypes": ["4-Level Turbine Stack", "Twin-Bore Tunnel Portal", "Spiral Flyover Ramp", "Cloverleaf Connector", "Diverging Diamond Deck", "Cut-and-Cover Box", "Retained Trench Hwy", "Elevated Ramp Viaduct", "Ventilated Jet-Fan Tube", "Underpass Rail Box"],
        "materials": ["Post-Tension Box Concrete", "Shotcrete Tunnel Ring", "SMA Asphalt Overlay", "Precast Barrier Wall", "Weathering Guardrail", "Galvanized Jet-Fan", "Ceramic Tunnel Tile", "Acoustic Absorber Panel", "Epoxy Sign Gantry", "Reflective Cat-Eye"],
        "conditions": ["Daytime Free-Flow", "Night Sodium-LED", "Wet Rain Specular", "Fog Portal Beacons", "Peak Urban Density", "Seismic Expansion", "Alpine Avalanche Roof", "Vent-Jet Smoke Clear", "Overhead Sign Lit", "Construction Phased"],
        "scales": [f"Lanes-{k}" for k in [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 24]],
        "configs": ["Stack-4L", "Twin-Bore", "Spiral-Ramp", "Trumpet", "Clover", "Split-Grade"],
    },
    "X15": {
        "archetype": "geodesic_farm", "category": "High-Detail Architecture & Urban", "label": "Geodesic Domes & Vertical Farms",
        "unit": "m", "base_dims": (34.0, 34.0, 19.0), "density": 1450.0, "std": "NGMA / ASHRAE 62.1",
        "finish": "Anodized Hub + ETFE Ra 0.2 µm", "temp": "+5 to +38 °C (ctrl)", "rating": "Snow 2.5 kPa · Hydro",
        "subtypes": ["Icosahedral Glass Dome", "Tiered LED Hydro-Tower", "Desert Solar Bioshelter", "Arctic Heated Geodome", "Aquaponic Fish-Crop Bay", "Aeroponic Mist Cylinder", "Rooftop Urban Conservatory", "Multi-Span Venlo House", "Bamboo-Membrane Dome", "Research Biome Sphere"],
        "materials": ["Anodized Aluminum Strut", "Triple-Layer ETFE Cushion", "Low-Iron Horticultural", "Forged Steel Hub Node", "Full-Spectrum Pink LED", "Food-Grade PVC Gutter", "Galvanized Rack Frame", "Coconut Coir Media", "Basalt Curb Plinth", "Shade Cloth Thermal"],
        "conditions": ["Full LED Grow-Glow", "Bright Daylight Diff", "Automated Mist Fog", "Winter Snow Outside", "Tropical Humidity 80%", "Night Purple Beacon", "Harvest Cycle Ready", "Passive Roof Vents", "CO2 Enriched 1200ppm", "Seedling Nursery"],
        "scales": [f"Yield-{k}t" for k in [1, 2, 5, 10, 20, 35, 50, 75, 110, 160, 220, 300, 420, 560, 750]],
        "configs": ["2V-Dome", "3V-Dome", "4V-Dome", "Vertical-6T", "Vertical-10T", "Twin-Dome"],
    },
    "X16": {
        "archetype": "kitchen_cutaway", "category": "High-Detail Architecture & Urban", "label": "Detailed Kitchens & Mechanical Rooms",
        "unit": "m", "base_dims": (5.8, 4.4, 3.1), "density": 960.0, "std": "NKBA / ASHRAE / IPC",
        "finish": "Honed Marble + Rift Oak Ra 0.8 µm", "temp": "+15 to +40 °C", "rating": "Residential / Commercial",
        "subtypes": ["Waterfall Island Kitchen", "Fluted Oak Galley Chef", "Primary Marble Spa Bath", "Hydronic Boiler Room", "Smart Electrical Vault", "Commercial Prep Line", "Wine Cellar Rack Room", "Laundry Utility Suite", "Walk-In Pantry Wall", "Minimalist Wet Bath"],
        "materials": ["Calacatta Marble Slab", "Rift-Cut White Oak", "Brushed Unlacq Brass", "Matte Black Stainless", "Kiln Porcelain Tile", "Acoustic Plaster Ceiling", "Fluted Reeded Glass", "Terrazzo Seamless Base", "Sintered Quartz Top", "Copper Manifold Pipe"],
        "conditions": ["Morning Sunlit", "Warm Pendant Evening", "Architectural Cutaway", "Clean Staged Render", "Task LED Under-Cab", "Steam Vent Active", "Compact Urban Plan", "Luxury Estate Scale", "ADA Accessible", "Smart Sensor Lit"],
        "scales": [f"Area-{k}m2" for k in [8, 12, 16, 20, 24, 28, 34, 40, 48, 56, 66, 78, 92, 110, 130]],
        "configs": ["Island-Center", "L-Shape", "U-Shape", "Galley-Dual", "Cutaway-NE", "Open-Penin"],
    },
    "X17": {
        "archetype": "power_tools", "category": "Tools, Instruments & Lab Gear", "label": "Precision Hand & Power Tools",
        "unit": "mm", "base_dims": (380.0, 260.0, 210.0), "density": 4800.0, "std": "UL 62841 / ASME B107",
        "finish": "Knurled Hard-Chrome Ra 0.4 µm", "temp": "-10 to +55 °C", "rating": "20V Brushless · 135 Nm",
        "subtypes": ["Brushless Hammer Drill", "Digital Torque Wrench", "Vernier Caliper Kit", "Impact Driver Hex", "Orbital Sander Body", "Laser Distance Meter", "Precision Ratchet Tray", "Soldering Station Iron", "Rotary Micro-Grinder", "CNC Toolholder Set"],
        "materials": ["Glass-Filled PA66", "TPE Overmold Grip", "Hardened S2 Tool Steel", "Knurled Cr-V Chuck", "Brushless Copper Motor", "21700 Li-Ion Pack", "Anodized Al Gearcase", "Carbon-Fiber Scale", "Tungsten Carbide Tip", "EVA Shadow Foam"],
        "conditions": ["Bench Studio Kit", "Exploded Gear Case", "Jobsite Dust-Rated", "Battery Docked", "Macro Chuck Detail", "Calibration Certified", "Workshop Pegboard", "Industrial Heavy", "Compact 12V Line", "Safety Locked"],
        "scales": [f"Trq-{k}Nm" for k in [4, 8, 15, 25, 40, 60, 85, 110, 140, 180, 240, 320, 450, 600, 900]],
        "configs": ["Solo-Tool", "Kit-Tray", "Dual-Batt", "Metric-Set", "Cutaway", "Bench-Case"],
    },
    "X18": {
        "archetype": "grand_piano", "category": "Tools, Instruments & Lab Gear", "label": "Musical Instruments & Acoustics",
        "unit": "mm", "base_dims": (1520.0, 2140.0, 1480.0), "density": 610.0, "std": "ISO 16 A4=440Hz",
        "finish": "High-Gloss Polyester Ra 0.08 µm", "temp": "+15 to +28 °C · 45% RH", "rating": "Concert 88-Key",
        "subtypes": ["Concert Grand Piano", "Parlor Baby Grand", "Orchestral Spruce Cello", "Hollow Jazz Guitar", "Modular Analog Synth", "Studio Ribbon Mic", "Brass Concert Trumpet", "Maple Drum Shell Kit", "Acoustic Harp Frame", "Upright Conservatory"],
        "materials": ["Sitka Spruce Soundboard", "Hard Rock Maple Rim", "Cast-Iron Gold Harp", "Ebony Sharp Keys", "Ivory-Grade Acrylic", "Spun Copper Bass Wire", "Flamed Walnut Case", "Brushed Brass Pedals", "Wool Hammer Felt", "High-Gloss Ebony Coat"],
        "conditions": ["Lid Propped Open", "Lid Closed Sleek", "Concert Stage Lit", "Studio Softbox", "Acoustic Cutaway", "Warm Salon Lamp", "Sunlit Conservatory", "Macro String-Pin", "Minimal Satin Wood", "Performance Ready"],
        "scales": [f"Len-{k}cm" for k in [42, 65, 92, 118, 140, 155, 170, 185, 200, 214, 228, 244, 260, 274, 290]],
        "configs": ["Full-Lid", "Half-Stick", "Closed", "Open-Harp", "Cutaway", "Stage-Pair"],
    },
    "X19": {
        "archetype": "espresso_machine", "category": "Tools, Instruments & Lab Gear", "label": "Kitchen Appliances & Espresso",
        "unit": "mm", "base_dims": (385.0, 445.0, 420.0), "density": 7900.0, "std": "UL 1082 / NSF-4",
        "finish": "Mirror 304 Stainless Ra 0.16 µm", "temp": "+20 to +135 °C (boiler)", "rating": "9 bar PID · Dual Boiler",
        "subtypes": ["E61 Dual-Boiler Espresso", "Commercial 3-Group", "Precision Conical Grinder", "Pour-Over Electric Kettle", "Sous-Vide Precision Bar", "Countertop Induction", "Stand Planetary Mixer", "Vacuum Chamber Sealer", "Smart Convect Oven", "Cold-Brew Glass Tower"],
        "materials": ["304 Mirror Stainless", "Chrome-Plated Brass", "Black Walnut Handle", "Borosilicate Hopper", "Insulated Copper Boiler", "Silicone Group Gasket", "Ceramic Demitasse Cup", "Anodized Drip Grille", "Sapphire Gauge Glass", "Matte Navy Side Panel"],
        "conditions": ["Brewing 9-bar Shot", "Steam Wand Active", "Cafe Counter Hero", "Morning Sunlit Bar", "Warm Brass Accent", "Dark Moody Studio", "Open Service Panel", "Plumbed-In Commercial", "Compact Home Bench", "Polished Display"],
        "scales": [f"Boiler-{k}L" for k in [0.3, 0.5, 0.8, 1.2, 1.6, 2.0, 2.5, 3.2, 4.0, 5.5, 7.0, 9.0, 11.0, 14.0, 18.0]],
        "configs": ["1-Group", "2-Group", "3-Group", "PID-Rotary", "Lever-Spring", "Plumbed"],
    },
    "X20": {
        "archetype": "microscope", "category": "Tools, Instruments & Lab Gear", "label": "Medical / Lab Instruments",
        "unit": "mm", "base_dims": (290.0, 380.0, 490.0), "density": 4200.0, "std": "ISO 8036 / IEC 61010",
        "finish": "Ceramic-Enamel + Anodized Ra 0.4 µm", "temp": "+10 to +40 °C", "rating": "NA 1.40 Oil · 1500x",
        "subtypes": ["Binocular Compound Scope", "Inverted Fluoresce", "Stereomicroscope Zoom", "Atomic Force Probe", "Analytical Microbalance", "High-Speed Centrifuge", "HPLC Stack Column", "Spectrophotometer UV", "PCR Thermal Cycler", "Laser Interferometer"],
        "materials": ["Die-Cast Al Frame", "Apochromat Glass Lens", "Brushed Brass Barrel", "Black Anodized Stage", "Stainless Micrometer", "LED Kohler Illuminator", "Rubber Eyecup Guard", "Optical Prism Block", "Powder-White Housing", "Borosilicate Slide"],
        "conditions": ["Lab Bench Clean", "Objective Turret Focus", "Darkfield Rim-Lit", "Fluorescence Cyan", "Brightfield Standard", "Cutaway Optics Path", "Digital Camera Port", "Dual-Viewing Bridge", "ISO Cleanroom", "Calibration Target"],
        "scales": [f"Mag-{k}x" for k in [10, 20, 40, 60, 100, 160, 200, 320, 400, 600, 800, 1000, 1200, 1500, 2000]],
        "configs": ["Binocular", "Trinocular", "Inverted", "Dual-Head", "Motor-Stage", "Compact"],
    },
    "X21": {
        "archetype": "coral_reef", "category": "Marine, Fungi, Flora & Fauna", "label": "Coral Reefs, Kelp & Seafloor",
        "unit": "m", "base_dims": (12.0, 10.0, 6.5), "density": 1820.0, "std": "NOAA Reef Taxon Ref",
        "finish": "Calcareous Micro-Rough Ra 85 µm", "temp": "+22 to +29 °C", "rating": "Depth 2–45 m · Photonic",
        "subtypes": ["Staghorn Acropora Ledge", "Giant Brain Coral Dome", "Sea-Fan Gorgonian Wall", "Giant Kelp Forest Patch", "Hydrothermal Vent Chimney", "Bubble-Tip Anemone Bed", "Table Coral Atoll Tier", "Blue-Hole Rim Shelf", "Seagrass Sand Meadow", "Deep-Sea Cold Coral"],
        "materials": ["Aragonite CaCO3", "Bioluminescent Tissue", "Calcareous Coral Sand", "Translucent Kelp Blade", "Basalt Volcanic Shelf", "Zooxanthellae Symbiont", "Crimson Polyp Crown", "Cyan Ocean Water", "Caustic Sunbeams", "White Shell Grit"],
        "conditions": ["Clear Reef Noon", "Filtered Caustic Rays", "Deep Twilight 35m", "Current-Swept Kelp", "Tidal Surge Foam", "Bioluminescent Night", "High-Bio Diversity", "Macro Polyp Detail", "Sandy Channel Edge", "Reef Drop-Off"],
        "scales": [f"Depth-{k}m" for k in [1.5, 3, 5, 8, 12, 16, 20, 25, 32, 40, 50, 65, 85, 110, 150]],
        "configs": ["Atoll-Rim", "Patch-Reef", "Wall-Drop", "Kelp-Grove", "Cutaway-Block", "Vent-Cluster"],
    },
    "X22": {
        "archetype": "mushroom_cluster", "category": "Marine, Fungi, Flora & Fauna", "label": "Mushrooms, Fungi & Spores",
        "unit": "mm", "base_dims": (220.0, 190.0, 185.0), "density": 860.0, "std": "MycoBank Morph Ref",
        "finish": "Velvet Pileus Skin Ra 18 µm", "temp": "+4 to +24 °C · 85% RH", "rating": "Organic / Bio-Ref",
        "subtypes": ["Spotted Fly Amanita", "Golden Chanterelle Trio", "Morel Honeycomb Cap", "Bioluminescent Mycena", "Oyster Shelf Cluster", "Porcini Bolete Stout", "Chaga Bracket Shelf", "Lion's Mane Cascade", "Coral Tooth Fungus", "Morel-Moss Fairy Ring"],
        "materials": ["Chitin-Glucan Tissue", "Crimson Cap Cuticle", "White Velum Spots", "Pale Gill Lamellae", "Cream Fibrous Stipe", "Mossy Bark Substrate", "Damp Forest Humus", "Subsurface Cap Glow", "Spore Print Dust", "Dew-Bead Gloss"],
        "conditions": ["Forest Floor Damp", "Macro Gill Underside", "Morning Mist Dew", "Golden Backlit", "Bioluminescent Dark", "Young Button Stage", "Full Mature Spread", "Old-Growth Log Base", "Rain-Glistening", "Cross-Section Half"],
        "scales": [f"Cap-{k}mm" for k in [12, 18, 25, 35, 48, 62, 78, 95, 115, 140, 168, 200, 240, 285, 340]],
        "configs": ["Single-Hero", "Trio-Clump", "Shelf-Tier", "Fairy-Ring", "Log-Mounted", "Cutaway"],
    },
    "X23": {
        "archetype": "botanical_flower", "category": "Marine, Fungi, Flora & Fauna", "label": "Flowers, Orchids & Anatomy",
        "unit": "mm", "base_dims": (190.0, 190.0, 260.0), "density": 780.0, "std": "IPNI Botanical Ref",
        "finish": "Waxy Epidermis SSS Ra 4.0 µm", "temp": "+8 to +34 °C", "rating": "Botanical Morph LOD0",
        "subtypes": ["Sacred Water Lotus", "Alpine White Lily", "Phalaenopsis Orchid", "Double Velvet Rose", "Bird-of-Paradise Crest", "Giant Sunburst Dahlia", "Japanese Cherry Bloom", "Blue Himalayan Poppy", "Night-Bloom Cereus", "Geometric Protea"],
        "materials": ["Subsurface Petal Tissue", "Golden Anther Pollen", "Emerald Veined Leaf", "Wax-Cuticle Stem", "Carotenoid Pigment", "Anthocyanin Tint", "Nectar Gloss Bead", "Fibrous Calyx Cup", "Micro-Trichome Down", "Stamen Filament"],
        "conditions": ["Peak Open Bloom", "Half-Open Bud", "Morning Dew Drops", "Macro Stamen Focus", "Warm Sunset Backlit", "Floating Water Pad", "Overcast Soft Color", "Cross-Section Cut", "Wind-Bent Stem", "Botanical Plate"],
        "scales": [f"Dia-{k}mm" for k in [24, 36, 48, 64, 82, 100, 120, 145, 175, 210, 250, 300, 360, 440, 520]],
        "configs": ["Full-Bloom", "Bud-Stage", "Stem-Leaf", "Top-Plan", "Side-Elev", "Dissected"],
    },
    "X24": {
        "archetype": "marine_fauna", "category": "Marine, Fungi, Flora & Fauna", "label": "Marine Fauna & Deep-Sea",
        "unit": "m", "base_dims": (5.4, 6.2, 1.4), "density": 1025.0, "std": "WoRMS Marine Taxon",
        "finish": "Hydrodynamic Dermal Ra 1.2 µm", "temp": "-1.5 to +28 °C", "rating": "Depth 0–4,000 m",
        "subtypes": ["Giant Reef Manta Ray", "Humpback Whale Breach", "Great White Shark", "Abyssal Lantern Squid", "Emperor Sea-Horse", "Leafy Sea-Dragon", "Sunfish Mola Disc", "Chambered Nautilus", "Pacific Bluefin Tuna", "Beluga Arctic Glide"],
        "materials": ["Dermal Denticle Skin", "Pale Ventral Counter", "Deep Indigo Dorsal", "Translucent Fin Edge", "Cartilage Foil Core", "Bioluminescent Spot", "Barnacle Micro-Crust", "Calcified Shell Coil", "Gloss Cornea Eye", "Mucous Drag Coat"],
        "conditions": ["Gliding Open Blue", "Caustic Sun-Dappled", "Banked Wing Turn", "Deep Abyssal Dark", "Surface Breach Arc", "Reef Cruising Low", "Bioluminescent Pulse", "Schooling Formation", "Neutral Swim Pose", "Macro Gill Detail"],
        "scales": [f"Span-{k}cm" for k in [30, 55, 90, 140, 210, 300, 420, 560, 740, 960, 1240, 1580, 1960, 2400, 3000]],
        "configs": ["Glide-Flat", "Turn-Bank", "Dive-Pitch", "Low-Poly", "Subdiv-Hero", "Rig-Mesh"],
    },
    "X25": {
        "archetype": "dna_nanotube", "category": "Micro-Structure, Textiles & Matter", "label": "DNA, Molecules & Nanotubes",
        "unit": "nm", "base_dims": (22.0, 14.0, 38.0), "density": 1700.0, "std": "IUPAC / PDB Structural",
        "finish": "Ball-and-Stick Metallic Ra 0.05 µm", "temp": "4 to 373 K", "rating": "Atomic-Scale Ref",
        "subtypes": ["B-DNA Double Helix", "Carbon Nanotube SWCNT", "Graphene Hex Sheet", "C60 Fullerene Cage", "Protein Alpha-Helix", "Diamond Cubic Lattice", "Zeolite Pore Crystal", "MOF-5 Metal-Organic", "Lipid Bilayer Patch", "Perovskite Unit Cell"],
        "materials": ["Phosphate Backbone Red", "Deoxyribose Pentose", "Adenine-Thymine Pair", "Guanine-Cytosine Pair", "sp2 Carbon Atom Ball", "Covalent Bond Cylinder", "Electron Cloud Glass", "Silica-Tetrahedra", "Zinc-Oxide Cluster", "Iridescent Orbital"],
        "conditions": ["Vacuum Idealized", "Aqueous Solvated", "Helix Twist 36 deg", "Macro Base-Pair", "Electron Density Rim", "Tension Strained", "Thermal Vibration", "Cross-Linked Mesh", "Functionalized Edge", "Dual-Model Compare"],
        "scales": [f"Rep-{k}u" for k in [6, 8, 10, 12, 16, 20, 24, 30, 36, 44, 52, 64, 78, 96, 120]],
        "configs": ["Ball-Stick", "Ribbon-Back", "Space-Fill", "Wire-Bond", "Dual-Pair", "Lattice-3x"],
    },
    "X26": {
        "archetype": "woven_textile", "category": "Micro-Structure, Textiles & Matter", "label": "Textiles, Weaves & Leather",
        "unit": "mm", "base_dims": (180.0, 180.0, 42.0), "density": 620.0, "std": "ISO 7211 / ASTM D3776",
        "finish": "Twist-Yarn Micro Fiber Ra 45 µm", "temp": "-30 to +90 °C", "rating": "Martindale 100k rubs",
        "subtypes": ["Plain Warp-Weft Weave", "2x2 Twill Carbon Cloth", "Heavy Ripstop Nylon", "Selvedge Indigo Denim", "Herringbone Wool", "Knit Jersey Loop Grid", "Full-Grain Leather", "Boucle Loop Upholstery", "Aramid Kevlar Ballistic", "Silk Charmeuse Satin"],
        "materials": ["Long-Staple Cotton", "Raw Indigo Yarn", "3K Carbon Filament", "Merino Combed Wool", "Vegetable-Tan Hide", "Waxed Linen Thread", "Ballistic Para-Aramid", "Recycled PET Yarn", "Mulberry Silk Fiber", "Brass Saddle Stitch"],
        "conditions": ["Macro Over-Under", "Dry Flat Swatch", "Stitched Edge Seam", "Tension Draped", "Wet Darkened Fiber", "Brushed Nap Texture", "Aged Patina Hide", "Backlit Translucent", "Embossed Grain", "Layered Composite"],
        "scales": [f"GSM-{k}" for k in [65, 95, 125, 160, 200, 240, 290, 340, 400, 470, 550, 650, 780, 920, 1100]],
        "configs": ["Plain-1x1", "Twill-2x2", "Satin-5H", "Basket-2x2", "Leather-St", "Dual-Swatch"],
    },
    "X27": {
        "archetype": "glass_ceramic", "category": "Micro-Structure, Textiles & Matter", "label": "Glassware, Ceramics & Vessels",
        "unit": "mm", "base_dims": (480.0, 320.0, 340.0), "density": 2480.0, "std": "ISO 3585 Borosilicate",
        "finish": "Fire-Polished Glaze Ra 0.02 µm", "temp": "-20 to +500 °C", "rating": "Chem-Lab / Food-Safe",
        "subtypes": ["Erlenmeyer Lab Flask", "Faceted Crystal Decanter", "Fluted Clay Amphora", "Glazed Porcelain Teapot", "Round-Bottom Condenser", "Volumetric Pipette Set", "Double-Wall Carafe", "Stoneware Matcha Bowl", "Crucible Alumina Dish", "Apothecary Amber Jar"],
        "materials": ["3.3 Borosilicate Glass", "Lead-Free Crystal", "Kaolin Bone China", "Terracotta Red Clay", "Celadon Ash Glaze", "Alumina High-Fire", "Cobalt Underglaze", "Cork Natural Stopper", "Ground-Glass Joint", "Cyan Aqueous Fluid"],
        "conditions": ["Filled Meniscus", "Empty Dry Crystal", "Kiln-Matte Exterior", "High-Gloss Clear", "Caustic Shadow Glow", "Ground-Joint Fitted", "Chiseled Facet Cut", "Warm Rim Reflection", "Group Still-Life", "Section Wall-Thick"],
        "scales": [f"Vol-{k}mL" for k in [50, 100, 150, 250, 350, 500, 750, 1000, 1500, 2000, 3000, 4000, 5000, 7500, 10000]],
        "configs": ["Solo-Vessel", "Lab-Trio", "Artisan-Set", "Stoppered", "Spouted", "Cutaway"],
    },
    "X28": {
        "archetype": "soil_strata", "category": "Micro-Structure, Textiles & Matter", "label": "Soil Strata, Rocks & Fossils",
        "unit": "m", "base_dims": (8.0, 8.0, 6.8), "density": 2520.0, "std": "ASTM D2487 / USGS",
        "finish": "Fractured Bedded Strata Ra 120 µm", "temp": "-10 to +45 °C", "rating": "Geotech Core Ref",
        "subtypes": ["Six-Layer Sedimentary Cube", "Ammonite Fossil Matrix", "Anthracite Coal Seam", "Basalt Columnar Block", "Red-Bed Canyon Core", "Karst Limestone Vein", "Gold-Quartz Ore Lode", "Glacial Moraine Till", "Shale Gas Horizon", "Permafrost Ice-Wedge"],
        "materials": ["Dark Humus Topsoil", "Terracotta Illite Clay", "Buff Dolomite Lime", "Black Bituminous Coal", "Cross-Bed Sandstone", "Speckled Granite Base", "Calcite Fossil Shell", "Quartz Mineral Vein", "Ironstone Concretion", "Graded River Gravel"],
        "conditions": ["Dry Core Exposure", "Wet Aquifer Layer", "Tectonic Dip 15 deg", "Fault-Offset Slip", "Fossil Relief Face", "Fresh Diamond-Saw", "Weathered Cliff Face", "Drilled Borehole", "Stratified Column", "Mineral Fluorescent"],
        "scales": [f"Dep-{k}m" for k in [1, 2, 4, 8, 15, 25, 40, 60, 90, 130, 180, 250, 350, 500, 750]],
        "configs": ["Cube-Cut", "Core-Cyl", "Dip-Bedded", "Faulted", "With-Fossil", "Step-Slice"],
    },
    "X29": {
        "archetype": "tornado_fx", "category": "Extreme Weather & Cosmos", "label": "Tornadoes & Vortex Storms",
        "unit": "m", "base_dims": (480.0, 480.0, 860.0), "density": 1.15, "std": "Enhanced Fujita EF0–EF5",
        "finish": "Turbulent Multi-Ring Shell", "temp": "-15 to +38 °C", "rating": "EF0–EF5 · 320 km/h",
        "subtypes": ["EF5 Multi-Vortex Wedge", "Rope Funnel Touchdown", "Waterspout Marine Cone", "Desert Dust Devil", "Mesocyclone Wall Cloud", "Firewhirl Ember Vortex", "Twin Satellite Funnel", "Debris-Swirl Column", "Supercell Hook Core", "Landspout Prairie"],
        "materials": ["Condensation Vapor Grey", "Storm Slate Wall Deck", "Lofted Red-Soil Dust", "Flying Debris Shards", "Sea-Spray Mist Base", "Ember Ash Streak", "Blue-Green Hail Tint", "Low-Sun Rim Glow", "Translucent Outer", "Dense Core Funnel"],
        "conditions": ["Full Ground Contact", "Developing Mid-Air", "Roping-Out Decay", "Lightning-Flashed", "Dusk Backlit Gold", "Prairie Open Horizon", "Over-Ocean Spray", "Heavy Rain-Wrapped", "Cutaway Wind Vector", "High-Shear Tilt"],
        "scales": [f"EF-W{k}m" for k in [20, 40, 70, 110, 160, 220, 300, 400, 520, 660, 820, 1000, 1250, 1600, 2000]],
        "configs": ["Cone-Classic", "Wedge-Wide", "Rope-S", "Multi-Vortex", "Waterspout", "With-Debris"],
    },
    "X30": {
        "archetype": "volcano_fx", "category": "Extreme Weather & Cosmos", "label": "Volcanoes, Lava & Plumes",
        "unit": "m", "base_dims": (2400.0, 2400.0, 1380.0), "density": 2900.0, "std": "USGS VEI 0–7",
        "finish": "Rough Scoria Basalt + Magma", "temp": "+20 to +1180 °C (lava)", "rating": "VEI-1 to VEI-6",
        "subtypes": ["Stratovolcano Caldera", "Shield Lava Dome", "Cinder Cone Crater", "Pahoehoe Channel Flow", "Pyroclastic Ash Column", "Fissure Curtain Vent", "Submarine Pillow Vent", "Lava Fountain Arc", "Sulfur Fumarole Field", "Glowing Magma Lake"],
        "materials": ["Black Basalt Crust", "Molten 1150C Orange", "Yellow-White Vent Core", "Dark Tephra Ash Cloud", "Glassy Obsidian Flow", "Red Oxidized Scoria", "Sulfur Yellow Rim", "Incandescent Bomb", "Snow-Capped Flank", "Cooling Grey Crust"],
        "conditions": ["Active Effusive Flow", "Explosive Plume Rise", "Night Glowing Rivers", "Dawn Ash Silhouette", "Dormant Steaming", "Snow-Melt Lahar", "Twin-Flank Fissure", "Caldera Rim Overlook", "Volcanic Lightning", "Cutaway Magma Pipe"],
        "scales": [f"Elev-{k}m" for k in [350, 600, 900, 1250, 1600, 2000, 2450, 2900, 3400, 3950, 4500, 5100, 5800, 6400, 6900]],
        "configs": ["Strato-Cone", "Shield-Flat", "Caldera-Ring", "Cutaway-Pipe", "Fissure", "Island-Peak"],
    },
    "X31": {
        "archetype": "ringed_planet", "category": "Extreme Weather & Cosmos", "label": "Planets, Moons & Ring Systems",
        "unit": "km", "base_dims": (142000.0, 142000.0, 60268.0), "density": 687.0, "std": "IAU Planetary Ref",
        "finish": "Atmospheric Banded Shader", "temp": "-180 to +460 °C", "rating": "Orbital / Macro-Scale",
        "subtypes": ["Ringed Gas Giant", "Ocean Exo-World", "Cratered Ice Moon", "Terran Biosphere Orb", "Volcanic Tidal Moon", "Desert Dune Planet", "Rogue Frozen Giant", "Binary Locked Pair", "Asteroid Belt Cluster", "Comet Coma-Tail Core"],
        "materials": ["Ammonia-Gold Cloud Band", "Ochre Storm Belt", "Translucent Ice Rings", "Cassini Dust Gap", "Cratered Regolith", "Deep Sapphire Ocean", "Polar Ice Cap White", "Methane Cyan Haze", "Iron-Nickel Core", "Glowing Lava Rift"],
        "conditions": ["Oblique Crescent Sun", "Full Phase Bright", "Ring Shadow Cast", "Eclipse Backlit Rim", "Polar Hexagon View", "Dual-Moon Transit", "Dust Storm Global", "Night City-Lights", "Inclined 26.7 deg", "Close Equatorial"],
        "scales": [f"Rad-{k}km" for k in [500, 1200, 1737, 2440, 3390, 6371, 8200, 14000, 24622, 32000, 45000, 58232, 69911, 84000, 110000]],
        "configs": ["Ring-3Band", "Ring-Tilt", "With-Moon", "Twin-Moon", "Cutaway-Core", "Orbital-Arc"],
    },
    "X32": {
        "archetype": "aurora_fx", "category": "Extreme Weather & Cosmos", "label": "Aurora, Rainbows & Optics",
        "unit": "km", "base_dims": (220.0, 95.0, 140.0), "density": 0.0001, "std": "NOAA SWPC G1–G5",
        "finish": "Volumetric Spectral Curtain", "temp": "-100 to +15 °C", "rating": "Kp 3–9 · 557.7/630nm",
        "subtypes": ["Emerald Aurora Curtain", "Violet-Cyan Corona Arc", "Double-Fold Ribbon", "Solar-Wind Pillar Veil", "Primary-Secondary Rainbow", "Ice-Crystal Sun Halo", "Noctilucent Wave Deck", "Polar Stratospheric", "Sub-Horizon Alpenglow", "Crepuscular Light Fan"],
        "materials": ["557.7nm Oxygen Green", "630nm Crimson Apex", "427.8nm Nitrogen Violet", "Spectral Prism Arc", "Snowy Alpine Ridge", "Dark Boreal Conifers", "Starfield Horizon", "Translucent Veil Wave", "Ice Mirror Lake", "High-Alt Cirrus"],
        "conditions": ["G4 Geomagnetic Peak", "Calm Arctic Night", "Folded Curtain Twist", "Moonlit Snow Glow", "Post-Storm Mist", "Dual-Ribbon Dance", "Zenith Overhead View", "Horizon Panoramic", "Mirror-Lake Reflect", "Twilight Deep Indigo"],
        "scales": [f"Alt-{k}km" for k in [80, 90, 100, 110, 125, 140, 160, 185, 210, 240, 280, 320, 370, 420, 500]],
        "configs": ["Curtain-Wave", "Ribbon-Fold", "Corona-Fan", "Dual-Arc", "Peak-Scene", "Lake-Ref"],
    },
}


def synthesize_wave2_sector(fid: str, local_idx: int) -> dict:
    """Zero-collision HD combinatorial sector generator for local_idx in [0, 78124]."""
    f = WAVE2_FAMILIES[fid]
    st, mt, cd, sc, cf = f["subtypes"], f["materials"], f["conditions"], f["scales"], f["configs"]
    n_st, n_mt, n_cd, n_sc, n_cf = len(st), len(mt), len(cd), len(sc), len(cf)
    i_st = local_idx % n_st
    r = local_idx // n_st
    i_mt = r % n_mt
    r //= n_mt
    i_cd = r % n_cd
    r //= n_cd
    i_sc = r % n_sc
    i_cf = (r // n_sc) % n_cf

    s_fac = 0.70 + ((local_idx * 2654435761) & 0xFFFF) / 65535.0 * 0.75
    bw, bd, bh = f["base_dims"]
    w_v = round(bw * s_fac, 1)
    d_v = round(bd * (0.84 + 0.34 * (((local_idx * 1597334677) & 0xFF) / 255.0)), 1)
    h_v = round(bh * (0.78 + 0.44 * (((local_idx * 3812015801) & 0xFF) / 255.0)), 1)

    # Approximate volume/mass estimate (scale factor aware, clamped cleanly)
    vol_m3 = max(1e-4, (w_v * d_v * h_v) * (1e-9 if f["unit"] == "mm" else (1.0 if f["unit"] == "m" else 1e-18)))
    mass_kg = round(min(1e12, vol_m3 * f["density"] * 0.18), 2)
    lod_tris = 1800 + ((local_idx * 1103515245 + 12345) & 0xFFF)
    dna = hashlib.blake2b(f"{fid}:{local_idx}:{st[i_st]}:{mt[i_mt]}".encode("utf-8"), digest_size=6).hexdigest().upper()

    name = f"{st[i_st]} — {mt[i_mt]} — {cd[i_cd]} ({sc[i_sc]}, {cf[i_cf]})"
    mat_txt = f"{mt[i_mt]}; {f['std']}; {f['finish']}; {f['temp']}; {f['rating']}"
    return {
        "name": name,
        "materials": mat_txt,
        "cond": cd[i_cd],
        "w": w_v, "d": d_v, "h": h_v, "unit": f["unit"],
        "density": f["density"],
        "cfg": cf[i_cf],
        "std": f["std"],
        "finish": f["finish"],
        "temp": f["temp"],
        "rating": f["rating"],
        "mass_kg": mass_kg,
        "lod_tris": lod_tris,
        "dna": dna,
    }


if __name__ == "__main__":
    cap = sum(len(v["subtypes"]) * len(v["materials"]) * len(v["conditions"]) * len(v["scales"]) * len(v["configs"]) for v in WAVE2_FAMILIES.values())
    print(f"Wave 2 families: {len(WAVE2_FAMILIES)} | Capacity/fam: 90,000 | Total capacity: {cap:,} | Target Wave 2: {32*78125:,} | Merged 5M: {2_500_000 + 32*78125:,}")
    print("Sample X02:", synthesize_wave2_sector("X02", 42111))
    print("Sample X31:", synthesize_wave2_sector("X31", 78124))
