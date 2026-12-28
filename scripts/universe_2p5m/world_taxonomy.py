#!/usr/bin/env python3
"""Combinatorial 2,500,000-sector Universe & Infrastructure taxonomy.

Guarantees 2,400,000 zero-collision uniquely named sectors across 32 new
procedural world families (W01-W32, 75,000 sectors each), paired with the
100,000 existing OPO hardware sectors (S01-S25: 50,000 real Drive rows +
50,000 queued 100K slots) for exactly 2,500,000 total sectors across 57 families.
"""
from __future__ import annotations

# 5-axis combinatorial space per family: 10 x 10 x 10 x 15 x 5 = 75,000 unique sectors/family
WORLD_FAMILIES: dict[str, dict] = {
    "W01": {
        "archetype": "terrain", "category": "Environments & Terrain", "label": "Whole Terrains & Reliefs",
        "unit": "m", "base_dims": (1200.0, 1200.0, 280.0), "density": 2650.0,
        "subtypes": ["Alpine Ridge Massif", "Stepped Mesa Canyon", "Coastal Sea-Cliff", "Volcanic Caldera Rim", "Erg Sand Dune Field", "Glacial Fjord Valley", "Karst Limestone Hills", "River Delta Floodplain", "Tundra Permafrost Basin", "Island Archipelago Shelf"],
        "materials": ["Granite-Gneiss Bedrock", "Basalt Columnar Crust", "Red Sandstone Strata", "Dolomite Limestone", "Quartzite-Slate", "Windblown Silica Sand", "Volcanic Tuff-Obsidian", "Alluvial Silt-Loam", "Glacial Till-Ice", "Laterite Ironstone"],
        "conditions": ["Temperate Clear", "High-Altitude Frost", "Monsoon Saturated", "Arid Xeriscape", "Sub-Arctic Snowpack", "Coastal Salt-Mist", "Dawn Inversion Fog", "Tectonic Active", "Boreal Canopy Edge", "Twilight Alpenglow"],
        "scales": [f"Grid-{k}m" for k in [64, 128, 192, 256, 384, 512, 768, 1024, 1280, 1536, 2048, 3072, 4096, 6144, 8192]],
        "configs": ["LOD0-Hero", "LOD1-Regional", "LOD2-Horizon", "Hydro-Eroded", "Terraced-Civil"],
    },
    "W02": {
        "archetype": "biome_diorama", "category": "Environments & Terrain", "label": "Environments & Ecosystems",
        "unit": "m", "base_dims": (400.0, 400.0, 95.0), "density": 1420.0,
        "subtypes": ["Old-Growth Temperate Basin", "Tropical Cloud Forest", "Savanna Watering Hole", "Coral Reef Lagoon", "Mangrove Tidal Estuary", "Alpine Lake Cirque", "Mediterranean Grove", "Boreal Taiga Clearing", "Oasis Desert Hollow", "Urban Eco-Park Tile"],
        "materials": ["Loam-Moss Substrate", "Peat-Wetland Humus", "Limestone-Reef Sand", "River Cobble-Silt", "Volcanic Ash Soil", "Sandy Clay-Gravel", "Podzol Pine Duff", "Terra-Rossa Clay", "Alluvial Mudflat", "Biochar-Topsoil Mix"],
        "conditions": ["Spring Bloom", "Summer Zenith", "Autumn Foliage", "Winter Dormancy", "After-Rain Mist", "Golden Hour", "Overcast Soft", "Drought Low-Water", "Storm Front", "Night Bioluminescent"],
        "scales": [f"Plot-{k}ha" for k in [0.5, 1, 2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 256, 512]],
        "configs": ["Intact-Wild", "Survey-Grid", "Watershed-Core", "Wildlife-Corridor", "Rewilded-Zone"],
    },
    "W03": {
        "archetype": "civil_infra", "category": "Infrastructure & Construction", "label": "Civil Infrastructure & Utilities",
        "unit": "m", "base_dims": (28.0, 18.0, 14.0), "density": 2400.0,
        "subtypes": ["Hydro Aqueduct Pier", "Grid Substation Bay", "Stormwater Retention Vault", "District Thermal Manifold", "Subsurface Utility Culvert", "Retaining Gabion Wall", "Fiber Trunk Exchange", "Solar Microgrid Skid", "Pumping Lift Station", "Hydrogen Buffer Pad"],
        "materials": ["Post-Tension Concrete", "Hot-Dip Galv Steel", "Ductile Cast Iron", "FRP Composite Liner", "HDPE Corrugated Pipe", "Granite Ashlar Masonry", "Weathering Corten", "Aluminum Busbar", "Shotcrete Fiber-Reinf", "Geopolymer Low-CO2"],
        "conditions": ["Seismic Zone-4", "Marine IP68", "Freeze-Thaw Class F", "High-Wind Gust", "Flood-Proof 500yr", "Chemical Resistant", "Sub-Zero Arctic", "Desert UV-Rated", "Urban Vibration", "Fire-Rated 4hr"],
        "scales": [f"DN{k}-Class" for k in [300, 450, 600, 750, 900, 1050, 1200, 1500, 1800, 2100, 2400, 3000, 3600, 4200, 4800]],
        "configs": ["Single-Line", "Redundant-2N", "Modular-Precast", "Buried-Vault", "Elevated-Rack"],
    },
    "W04": {
        "archetype": "construction_rig", "category": "Infrastructure & Construction", "label": "Construction Systems & Rigs",
        "unit": "m", "base_dims": (46.0, 18.0, 52.0), "density": 7850.0,
        "subtypes": ["Hammerhead Tower Crane", "Luffing-Jib Sky Crane", "Modular Ring Scaffold", "Slip-Form Core Rig", "Boom Concrete Pump", "Rebar Shear Cage", "Gantry Segment Launcher", "Pile-Driving Mast", "Tunnel Boring Shield", "Prefab Hoist Frame"],
        "materials": ["ASTM A992 Steel", "High-Tensile S690", "Forged Alloy 4140", "Galvanized Tube Q345", "Aluminum Deck Plank", "Reinforced Grade-60", "Wire-Rope IWRC", "Cast Manganese", "Hydraulic Chromoly", "Carbon Boom-Layup"],
        "conditions": ["Standard Lift", "High-Rise Wind", "Coastal Crane Coat", "Night LED Worksite", "Cold-Weather Steel", "Tight Urban Footprint", "Heavy Tandem Pick", "Seismic Guyed", "Remote Solar Site", "Dust-Sealed Drive"],
        "scales": [f"Cap-{k}t" for k in [4, 6, 8, 12, 16, 20, 25, 32, 40, 50, 64, 80, 100, 125, 160]],
        "configs": ["Base-Pinned", "Rail-Travel", "Climb-External", "Climb-Internal", "Counter-Jib"],
    },
    "W05": {
        "archetype": "road_deck", "category": "Infrastructure & Construction", "label": "Roads, Highways & Interchanges",
        "unit": "m", "base_dims": (42.0, 16.0, 6.5), "density": 2350.0,
        "subtypes": ["Six-Lane Expressway", "Curved Mountain Switchback", "Urban Boulevard Median", "Signalized Roundabout", "Permeable Eco-Driveway", "Toll Overhead Gantry", "Bus-Rapid-Transit Lane", "Airport Runway Apron", "Gravel Service Track", "Bike-Ped Green Corridor"],
        "materials": ["SMA Asphalt Concrete", "Warm-Mix Rubber Asphalt", "Jointed PCC Concrete", "Pervious Porous AC", "Basalt Cobble Paver", "Compacted Crushed Stone", "Reflective Thermoplastic", "Precast Jersey Barrier", "Recycled RAP Base", "Photoluminescent Coat"],
        "conditions": ["Dry Daylight", "Wet Specular Rain", "Snow-Cleared Salted", "Night Highway Lamps", "Coastal Fog", "Heavy Freight Wear", "Heat-Wave Expansion", "Mountain Freeze", "Desert Dust", "Construction Taper"],
        "scales": [f"Seg-{k}m" for k in [12, 18, 24, 30, 36, 48, 60, 75, 90, 120, 150, 180, 240, 300, 500]],
        "configs": ["Straight-Tang", "Banked-3pct", "Superelevated", "Bridge-Approach", "Split-Grade"],
    },
    "W06": {
        "archetype": "bridge", "category": "Infrastructure & Construction", "label": "Bridges & Viaducts",
        "unit": "m", "base_dims": (140.0, 22.0, 48.0), "density": 7850.0,
        "subtypes": ["Cable-Stayed Span", "Suspension Main Tower", "Steel Box-Girder Viaduct", "Through-Arch Tied Span", "Warren Truss Crossing", "Prestressed Segmental", "Bascule Drawbridge", "Pedestrian Ribbon Arch", "Rail Double-Track Deck", "Cantilever Balanced Span"],
        "materials": ["Weathering Steel A588", "Orthotropic Steel Deck", "Ultra-High Perf Concrete", "Spiral-Strand Cable", "Titanium Stay Anchor", "Carbon-Cable Tendon", "Marine Epoxy Concrete", "Duplex Stainless Rail", "Glulam Timber Arch", "Composite FRP Deck"],
        "conditions": ["Coastal Salt-Mist", "High-Seismic Dampers", "River Scour Pier", "Ice-Load Arctic", "Hurricane Aero-Deck", "High-Speed Rail", "Canyon Deep-Pier", "Urban Overpass", "Fog Beacon Lit", "Heavy Truck AASHTO"],
        "scales": [f"Span-{k}m" for k in [40, 60, 80, 100, 125, 150, 200, 260, 320, 400, 480, 600, 750, 900, 1200]],
        "configs": ["Dual-Pylon", "Single-Mast", "Twin-Deck", "Arch-Rib", "Pier-Modular"],
    },
    "W07": {
        "archetype": "air_bridge", "category": "Infrastructure & Construction", "label": "Air Bridges for Flying Vehicles",
        "unit": "m", "base_dims": (96.0, 28.0, 36.0), "density": 4420.0,
        "subtypes": ["Elevated eVTOL Skyway", "Magnetic Ring Air-Bridge", "Tower-to-Tower Boarding Tube", "Dual-Deck Hover Corridor", "Vertiport Approach Ramp", "Autonomous Drone Tube", "Pressurized Glass Skywalk", "Rooftop Air-Shuttle Dock", "Canyon Aero-Truss Span", "Orbital-Tether Transfer Bay"],
        "materials": ["Ti-6Al-4V Truss Spine", "3K Forged CFRP Fairing", "Laminated Low-E Glass", "Anodized Navy #0B2545", "Superconducting Coil Bus", "Optical Cyan Guidance", "Polycarbonate Canopy", "Honeycomb Al Deck", "Fire-Stop Aerogel Core", "Graphene Lightning Mesh"],
        "conditions": ["Clear VFR Corridor", "Crosswind Stabilized", "Zero-Vis LiDAR Guided", "Night Cyan-Lit", "De-Icing Heated Deck", "Urban Canyon Quiet", "High-Density 120/hr", "Emergency Drop-Bay", "Coastal Gust Damp", "Rooftop Seismic Base"],
        "scales": [f"Alt-{k}m" for k in [24, 36, 48, 60, 80, 100, 120, 150, 180, 220, 260, 300, 360, 420, 500]],
        "configs": ["Open-Deck", "Semi-Canopy", "Glass-Enclosed", "Stacked-Dual", "Radial-Hub"],
    },
    "W08": {
        "archetype": "car", "category": "Vehicles & Aerial Craft", "label": "Cars & Passenger Vehicles",
        "unit": "mm", "base_dims": (4680.0, 1920.0, 1380.0), "density": 1480.0,
        "subtypes": ["Aero Electric Coupe", "Compact Urban Hatchback", "All-Terrain Crossover SUV", "Long-Range Touring Sedan", "Two-Seat Open Roadster", "Autonomous Family MPV", "Shooting-Brake Wagon", "City Micro-Pod EV", "Track GT Hyper-Coupe", "Rally Raid Off-Roader"],
        "materials": ["Bonded Al Monocoque", "Forged CFRP Tub", "AHSS Safety Cage", "Polycarbonate Roof", "Acoustic Laminated Glass", "Recycled Interior Felt", "Ceramic Brake Rotor", "Cobalt Clearcoat Paint", "Crimson Metallic Coat", "Pearl White Tri-Coat"],
        "conditions": ["Studio Showroom", "City Night Wet", "Highway Aero-Test", "Winter Snow-Grip", "Desert Thermal", "Coastal Cruise", "Autonomy LiDAR Pod", "Track Downforce", "Fast-Charge Parked", "Mud-Trail Ready"],
        "scales": [f"WB-{k}mm" for k in [2250, 2400, 2550, 2650, 2720, 2780, 2850, 2900, 2960, 3020, 3080, 3150, 3220, 3300, 3400]],
        "configs": ["RWD-Single", "AWD-Dual", "Tri-Motor", "Quad-Torque", "Autonomous-L4"],
    },
    "W09": {
        "archetype": "truck", "category": "Vehicles & Aerial Craft", "label": "Trucks, Haulers & Heavy Vehicles",
        "unit": "mm", "base_dims": (8900.0, 2550.0, 3850.0), "density": 2100.0,
        "subtypes": ["Class-8 Aero Semi-Tractor", "Articulated Box Trailer", "Quarry Dump Hauler", "Flatbed Equipment Carrier", "Concrete Mixer Drum", "Fire-Rescue Ladder Rig", "Utility Bucket Truck", "Refrigerated Reefer Van", "Port Yard Terminal Rig", "Mining Electric Haul"],
        "materials": ["High-Tensile Steel Rail", "Extruded Al Cargo Body", "Composite Aero Fairing", "Hardox Wear Plate", "HDPE Liner Bed", "Stainless Tank Shell", "Forged Alloy Wheel", "Safety Orange Enamel", "Galvanized Subframe", "Reinforced Rubber Tire"],
        "conditions": ["Long-Haul Interstate", "Heavy Grade Climb", "Arctic Convoy Spec", "Quarry Dust-Sealed", "Urban Quiet EV", "Night Work-Light", "Port Salt-Protected", "Autonomous Platoon", "Off-Road 6x6", "Emergency Beacon"],
        "scales": [f"GVW-{k}t" for k in [7.5, 10, 12, 16, 18, 22, 26, 30, 36, 40, 44, 52, 65, 80, 120]],
        "configs": ["4x2-DayCab", "6x4-Sleeper", "8x4-Heavy", "Electric-800V", "Hydrogen-FC"],
    },
    "W10": {
        "archetype": "aerial_craft", "category": "Vehicles & Aerial Craft", "label": "Aerial Craft & Flying Vehicles",
        "unit": "mm", "base_dims": (6400.0, 5800.0, 2150.0), "density": 820.0,
        "subtypes": ["Tilt-Rotor eVTOL Air-Taxi", "Quad-Ducted Hover Car", "Personal Sky-Glider", "Regional Hybrid Commuter", "Solar High-Alt Wing", "Autonomous Cargo Air-Lift", "Coaxial Rescue Rotorcraft", "Hydrogen Airship Gondola", "Supersonic Delta Probe", "Urban Air-Bridge Shuttle"],
        "materials": ["3K Prepreg CFRP Skin", "Ti-6Al-4V Rotor Hub", "Nomex Honeycomb Core", "Avionics Canopy Glass", "Kevlar Fan Containment", "Copper Winding Stator", "Balsa-Foam Core", "Ceramic Thermal Leading", "Pearl Aero Finish", "Navy Stealth Coat"],
        "conditions": ["Urban Low-Noise", "High-Alt Cruise", "Air-Bridge Docked", "Icing Certified", "Crosswind Hover", "Night Nav-Strobes", "Autonomous Corridor", "Maritime Float-Skid", "Hot-High Takeoff", "Payload Max-Lift"],
        "scales": [f"MTOW-{k}kg" for k in [250, 450, 700, 950, 1200, 1600, 2200, 2800, 3400, 4200, 5200, 6800, 8500, 11000, 14000]],
        "configs": ["1-Seat-Pod", "2-Seat-Coupe", "4-Seat-Taxi", "6-Seat-Shuttle", "Cargo-Bay"],
    },
    "W11": {
        "archetype": "tree", "category": "Flora, Trees & Water", "label": "Trees (Procedural Branching)",
        "unit": "m", "base_dims": (9.5, 9.5, 16.0), "density": 690.0,
        "subtypes": ["Broadleaf White Oak", "Alpine Ponderosa Pine", "Coastal Redwood Spire", "Silver Birch Clump", "Weeping River Willow", "Japanese Red Maple", "Royal Coconut Palm", "Desert Baobab Crown", "Mediterranean Olive", "Boreal Blue Spruce"],
        "materials": ["Oak Furrowed Bark", "Pine Scaly Bark", "Redwood Fibrous Bark", "Birch Paper Bark", "Willow Grey Bark", "Emerald Summer Leaf", "Deep Conifer Needle", "Autumn Crimson Leaf", "Silver-Green Frond", "Blossom Pink Canopy"],
        "conditions": ["Mature Full-Canopy", "Sapling Young", "Wind-Swept Lean", "Autumn Peak Color", "Winter Bare-Branch", "Rain-Glistening", "Snow-Dusted", "Sunlit Backlit", "Urban Tree-Pit", "Forest-Edge Asymmetric"],
        "scales": [f"H-{k}m" for k in [3.5, 5, 6.5, 8, 10, 12, 14, 16, 19, 22, 26, 30, 36, 44, 55]],
        "configs": ["L3-Branching", "L4-Dense", "Single-Trunk", "Multi-Stem", "Root-Flare"],
    },
    "W12": {
        "archetype": "shrub", "category": "Flora, Trees & Water", "label": "Shrubs, Bushes & Hedges",
        "unit": "m", "base_dims": (2.2, 2.2, 1.4), "density": 580.0,
        "subtypes": ["Trimmed Boxwood Hedge", "Flowering Azalea Mound", "Highland Lavender Clump", "Woodland Sword Fern", "Desert Sagebrush", "Coastal Juniper Spread", "Wild Blackberry Bramble", "Bamboo Screen Cluster", "Hydrangea Border Bush", "Alpine Dwarf Pine"],
        "materials": ["Woody Twig Core", "Glossy Evergreen Leaf", "Velvet Petal Cluster", "Silvery Aromatic Leaf", "Feathery Frond Blade", "Flowering Berry Spray", "Hollow Green Culm", "Variegated Hedge Leaf", "Mossy Basal Mat", "Dry Autumn Stem"],
        "conditions": ["Fresh-Trimmed Formal", "Natural Overgrown", "Full Blossom", "Morning Dew", "Winter Frost-Tip", "Arid Sun-Bleached", "Shade Understory", "Coastal Wind-Pruned", "Planter Box Grown", "Slope Erosion Hold"],
        "scales": [f"W-{k}cm" for k in [45, 60, 75, 90, 110, 130, 150, 180, 210, 240, 280, 320, 380, 440, 500]],
        "configs": ["Spherical", "Rect-Hedge", "Spreading", "Arching", "Clustered"],
    },
    "W13": {
        "archetype": "grass", "category": "Flora, Trees & Water", "label": "Grass, Turf & Groundcover",
        "unit": "m", "base_dims": (2.0, 2.0, 0.55), "density": 420.0,
        "subtypes": ["Lawn Fescue Turf", "Prairie Switchgrass", "Wetland Reed Stalks", "Golden Wheat Patch", "Coastal Dune Marram", "Clover Micro-Meadow", "Bamboo Moss Carpet", "Ornamental Pampas", "Highland Sedge Tuft", "Wildflower Strip"],
        "materials": ["Lush Emerald Blade", "Sun-Warm Golden Stalk", "Blue-Green Fescue", "Sage Prairie Grass", "Velvet Forest Moss", "Dark Peat Root Mat", "Flowering Clover", "Amber Seed Plume", "Wet Gloss Blade", "Dry Straw Blade"],
        "conditions": ["Still Calm", "Breeze Wave-Bent", "Heavy Rain flattened", "Morning Dew Beads", "Summer Golden-Dry", "Frost-Rimed", "Freshly Mowed", "Wild Tall-Growth", "Shaded Dappled", "Footpath Trampled"],
        "scales": [f"Patch-{k}cm" for k in [50, 75, 100, 125, 150, 180, 200, 250, 300, 400, 500, 600, 800, 1000, 1200]],
        "configs": ["Dense-Sod", "Tuft-Scatter", "Row-Crop", "Edge-Border", "Mixed-Height"],
    },
    "W14": {
        "archetype": "water_body", "category": "Flora, Trees & Water", "label": "Water Bodies & Hydraulics",
        "unit": "m", "base_dims": (24.0, 24.0, 4.2), "density": 1000.0,
        "subtypes": ["Deep Ocean Swell Tile", "Alpine Stream Cascade", "Breaking Surf Shore", "Tranquil Reflecting Pond", "River Rapids Chute", "Infinity Pool Sheet", "Waterfall Curtain Drop", "Wetland Marsh Mirror", "Rain-Rippled Puddle", "Hydro-Dam Spillway"],
        "materials": ["Seawater IOR 1.333", "Glacial Clear Freshwater", "Turquoise Reef Shallows", "Emerald River Silt", "Deep Abyssal Navy", "Aerated White Foam", "Translucent Mist Veil", "Subsurface Caustic", "Frozen Ice-Edge", "Storm-Chop Slate"],
        "conditions": ["Mirror Calm", "Light Ripple", "Beaufort-4 Chop", "Gale Whitecaps", "Backlit Caustics", "Raindrop Rings", "Twilight Reflection", "Shore Foam Crest", "Turbid Flood", "Crystal Overhead"],
        "scales": [f"Cell-{k}m" for k in [2, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 256, 512, 1024]],
        "configs": ["Tileable-Slice", "Shore-Ramp", "Cascade-Step", "Basin-Filled", "Cutaway-Block"],
    },
    "W15": {
        "archetype": "door", "category": "Architecture, Rooms & Decor", "label": "Doors, Gates & Entry Assemblies",
        "unit": "mm", "base_dims": (1020.0, 180.0, 2240.0), "density": 680.0,
        "subtypes": ["Flush Pivot Entry Door", "Six-Panel Classic Slab", "Double French Glass", "Sliding Barn Timber", "Steel Security Blast", "Acoustic Studio Door", "Bi-Fold Patio Wall", "Revolving Atrium Gate", "Arched Oak Portal", "Pocket Interior Slab"],
        "materials": ["Solid White Oak", "Black Walnut Veneer", "Anodized Navy Aluminum", "Galvanized Hollow Steel", "Tempered Low-E Glass", "Matte Lacquer MDF", "Brushed Brass Trim", "Stainless Lever Set", "Acoustic Mineral Core", "Carbon Composite Skin"],
        "conditions": ["Interior Dry", "Exterior Weather-Seal", "Fire-Rated 90min", "Coastal Corrosion", "Smart-Lock Ready", "Wheelchair ADA-36", "Acoustic STC-48", "Thermal Break R-8", "Storm Impact Rated", "Heavy Commercial"],
        "scales": [f"W{k}mm" for k in [610, 710, 760, 810, 860, 915, 965, 1020, 1100, 1220, 1525, 1830, 2135, 2440, 3050]],
        "configs": ["LH-Inswing", "RH-Inswing", "LH-Outswing", "Slider-Track", "Double-Leaf"],
    },
    "W16": {
        "archetype": "window", "category": "Architecture, Rooms & Decor", "label": "Windows, Curtain Walls & Glazing",
        "unit": "mm", "base_dims": (1800.0, 220.0, 1650.0), "density": 2500.0,
        "subtypes": ["Unitized Curtain-Wall Bay", "Double-Hung Sash", "Casement Crank Unit", "Awning Hopper Vent", "Projected Bay Window", "Clerestory Ribbon", "Roof Skylight Pyramid", "Picture Panoramic Fixed", "Arched Heritage Mullion", "Electrochromic Smart IGU"],
        "materials": ["Thermally-Broken Al", "Fiberglass Pultrusion", "White Oak Interior", "Triple-Glazed Low-E", "Laminated Acoustic Glass", "Argon Sealed Spacer", "Anodized Bronze Frame", "Navy Powder Mullion", "Stainless Friction Stay", "EPDM Gasket Seal"],
        "conditions": ["Passive-House U0.7", "Hurricane Missile", "High-Rise Wind-180", "Solar-Control SHGC0.28", "Soundproof STC-44", "Frosted Privacy", "Heated Defog", "Bird-Safe Frit", "Daylight Diffuse", "Polar Cold-Edge"],
        "scales": [f"Bay-{k}mm" for k in [600, 800, 900, 1050, 1200, 1350, 1500, 1650, 1800, 2100, 2400, 2700, 3000, 3600, 4200]],
        "configs": ["Fixed-1x1", "Split-2x1", "Grid-2x2", "Grid-3x2", "Corner-90"],
    },
    "W17": {
        "archetype": "interior_decor", "category": "Architecture, Rooms & Decor", "label": "Interior Decor & Furniture",
        "unit": "mm", "base_dims": (2100.0, 1250.0, 1180.0), "density": 540.0,
        "subtypes": ["Sculpted Lounge Chair", "Architectural Sofa", "Walnut Credenza Console", "Arc Floor Lamp", "Cantilever Dining Table", "Modular Bookcase Wall", "Ceramic Planter Set", "Framed Gallery Triptych", "Acoustic Slat Panel", "Pendant Light Cluster"],
        "materials": ["Black Walnut Timber", "Boucle Cream Fabric", "Slate Wool Upholstery", "Honed Carrara Marble", "Brushed Brass Accent", "Powder-Coat Black Steel", "Kiln-Fired Ceramic", "Smoked Ribbed Glass", "Saddle Full-Grain Leather", "Natural Linen Shade"],
        "conditions": ["Nordic Minimal", "Mid-Century Warm", "Industrial Loft", "Japandi Zen", "Biophilic Plant-Lit", "Executive Study", "Hospitality Contract", "Soft Ambient Night", "Sunlit Gallery", "Compact Studio"],
        "scales": [f"Set-{k}cm" for k in [45, 60, 75, 90, 110, 125, 140, 160, 180, 200, 220, 240, 280, 320, 360]],
        "configs": ["Solo-Piece", "Paired-Sym", "Cluster-3pc", "Corner-L", "Wall-Mount"],
    },
    "W18": {
        "archetype": "exterior_decor", "category": "Architecture, Rooms & Decor", "label": "Exterior Decor & Streetscape",
        "unit": "mm", "base_dims": (3800.0, 2400.0, 3100.0), "density": 1850.0,
        "subtypes": ["Timber Shade Pergola", "Architectural Park Bench", "LED Streetlight Bollard", "Tiered Stone Fountain", "Cortan Planter Wall", "Bus Shelter Canopy", "Plaza Wayfinding Kiosk", "Cafe Retractable Awning", "Cycle Rack Loop", "Garden Trellis Arch"],
        "materials": ["Cedar Heartwood Slats", "Board-Formed Concrete", "Weathering Corten Steel", "Cast Ductile Iron", "Anodized Navy Aluminum", "Granite Paver Plinth", "Polycarbonate Roof", "Outdoor Marine Fabric", "Tempered Signage Glass", "Stainless Fasteners"],
        "conditions": ["Urban Plaza Day", "Wet Evening Glow", "Coastal Salt-Rated", "Winter Freeze-Ready", "Solar Self-Lit", "High-Traffic Civic", "Historic District", "Botanical Courtyard", "Desert Shade-Max", "ADA Clear-Zone"],
        "scales": [f"Span-{k}cm" for k in [80, 100, 120, 150, 180, 210, 240, 280, 320, 360, 420, 480, 560, 640, 720]],
        "configs": ["Standalone", "Linear-Row", "Plaza-Corner", "Modular-Bay", "Lit-Integrated"],
    },
    "W19": {
        "archetype": "house_room", "category": "Architecture, Rooms & Decor", "label": "House Rooms & Interior Cutaways",
        "unit": "m", "base_dims": (5.4, 4.6, 3.0), "density": 920.0,
        "subtypes": ["Open-Plan Living Room", "Chef Island Kitchen", "Primary Bedroom Suite", "Spa Bath & Vanity", "Home Engineering Study", "Sunlit Dining Room", "Mudroom & Laundry", "Walk-In Wardrobe", "Home Cinema Den", "Indoor Wintergarden"],
        "materials": ["Wide-Plank Oak Floor", "Limewash Plaster Wall", "Honed Marble Island", "Acoustic Cedar Ceiling", "Matte Black Fixtures", "Brushed Brass Pulls", "Low-E Window Wall", "Terrazzo Wet Floor", "Porcelain Subway Tile", "Boucle Area Rug"],
        "conditions": ["Morning East Light", "Midday Skylight", "Golden West Sun", "Warm Evening LEDs", "Minimal Staged", "Family Lived-In", "Smart-Home Automated", "Passive Vent Cross", "Quiet Acoustic", "High-Ceiling 3.6m"],
        "scales": [f"Area-{k}m2" for k in [9, 12, 15, 18, 22, 26, 30, 35, 40, 46, 54, 62, 72, 85, 100]],
        "configs": ["Cutaway-NE", "Cutaway-SW", "Section-Flat", "Corner-Isometric", "Furnished-Full"],
    },
    "W20": {
        "archetype": "house", "category": "Buildings, Towers & Orbit", "label": "Full Houses & Residences",
        "unit": "m", "base_dims": (14.5, 11.2, 8.4), "density": 1150.0,
        "subtypes": ["Modern Cantilever Villa", "Two-Story Gable Colonial", "Net-Zero Courtyard Home", "Alpine A-Frame Chalet", "Coastal Stilt Pavilion", "Brick Urban Townhouse", "Scandinavian Timber Box", "Desert Rammed-Earth", "Accessory Garden ADU", "Solar-Roof Craftsman"],
        "materials": ["Warm Stucco Facade", "Red Clay Brick", "Charred Shou-Sugi Cedar", "Standing-Seam Slate", "Board-Formed Concrete", "Triple-Glazed Ribbon", "Galvanized Porch Steel", "Stone Hearth Veneer", "Terracotta Tile Roof", "Mass-Timber CLT"],
        "conditions": ["Suburban Lot", "Hillside Slope", "Coastal Hurricane", "Snow-Load Alpine", "Desert Passive-Cool", "Net-Zero Battery", "Corner Urban Plot", "Forest Clearing", "Evening Warm Glow", "Drought Xeriscape"],
        "scales": [f"GFA-{k}m2" for k in [48, 72, 96, 120, 150, 180, 215, 250, 290, 340, 390, 450, 520, 600, 720]],
        "configs": ["1-Story", "2-Story", "Split-Level", "With-Garage", "Rooftop-Deck"],
    },
    "W21": {
        "archetype": "skyscraper", "category": "Buildings, Towers & Orbit", "label": "Buildings & Skyscrapers",
        "unit": "m", "base_dims": (48.0, 42.0, 168.0), "density": 1820.0,
        "subtypes": ["Stepped Glass Supertall", "Biophilic Terrace High-Rise", "Mass-Timber Office Tower", "Civic Atrium Library", "Cleanroom Fab Campus", "Residential Podium Tower", "Hospital Core Block", "University Science Hall", "Logistics Fulfillment Hub", "Mixed-Use Transit Tower"],
        "materials": ["Unitized Blue Curtain-Wall", "Precast Concrete Fins", "Anodized Navy Mullions", "Cross-Laminated Timber", "Composite Steel Core", "Terracotta Rainscreen", "Perforated Al Brise", "Stainless Spire Mast", "Low-Carbon Flyash", "PV Solar Glass Skin"],
        "conditions": ["Urban Core Dense", "High-Seismic Tuned", "Typhoon Aerodynamic", "LEED Platinum", "Sky-Bridge Linked", "Vertiport Roof Pad", "Night Crown Lit", "Waterfront Podium", "District Thermal", "Blast-Hardened Base"],
        "scales": [f"Fl-{k}" for k in [3, 5, 8, 12, 16, 20, 26, 32, 40, 48, 56, 68, 80, 96, 118]],
        "configs": ["Box-Extrude", "Tapered-Setback", "Twin-Linked", "Twisted-Diagrid", "Podium-Cantilever"],
    },
    "W22": {
        "archetype": "tower", "category": "Buildings, Towers & Orbit", "label": "Towers, Masts & Spires",
        "unit": "m", "base_dims": (16.0, 16.0, 76.0), "density": 7850.0,
        "subtypes": ["Lattice Telecom Tower", "Air-Traffic Control Tower", "Coastal Masonry Lighthouse", "Elevated Water Standpipe", "Wind-Turbine Nacelle Mast", "Observation Needle Spire", "Radio Array Monopole", "Power Pylon Double-Circ", "Fire-Lookout Timber Cab", "Lightning Arrestor Mast"],
        "materials": ["Hot-Dip Galv Lattice", "Slip-Formed Concrete", "Painted White Steel", "Weathering Corten", "Aluminum Radar Radome", "Composite Wind Blade", "Copper Ground Strap", "Tempered Cab Glass", "Aviation Red-White", "Carbon Guy-Stay"],
        "conditions": ["Mountain Peak Ice", "Coastal Gale Salt", "Urban Rooftop", "Airport Clear Zone", "Desert High-Temp", "Night Beacon Blink", "Offshore Monopile", "Seismic Base-Isol", "Forest Canopy Above", "Arctic Permafrost"],
        "scales": [f"H-{k}m" for k in [18, 24, 32, 40, 50, 62, 76, 92, 110, 132, 158, 190, 225, 270, 320]],
        "configs": ["Self-Support", "Guyed-3Way", "Monopole", "Tapered-Shell", "Observation-Pod"],
    },
    "W23": {
        "archetype": "satellite", "category": "Buildings, Towers & Orbit", "label": "Satellites & Orbital Structures",
        "unit": "mm", "base_dims": (9200.0, 2400.0, 2600.0), "density": 480.0,
        "subtypes": ["LEO Optical-Relay Bus", "GEO Comms High-Gain", "SAR Radar Earth-Obs", "QKD Quantum Key Node", "CubeSat 12U Carrier", "Solar Power Collector", "Deep-Space Probe", "Orbital Tug Servicer", "Debris-Capture Craft", "GPS Timing Constellation"],
        "materials": ["Gold MLI Kapton Foil", "CFRP Honeycomb Bus", "GaAs Triple-Junction PV", "Titanium Gimbal Yoke", "SiC Mirror Dish", "Beryllium Truss", "Xenon Ion Thruster", "Silver Teflon Radiator", "Fused-Silica Lens", "BeCu RF Feed Horn"],
        "conditions": ["Sun-Lit LEO 550km", "Eclipse Shadow Cold", "GEO 35786km Hard-Rad", "Lunar Transfer Orbit", "Lagrange L2 Cryo", "Debris-Shielded Whipple", "Thruster Burn Plume", "Stowed Fairing Fold", "Deployed Full-Span", "Docking Approach"],
        "scales": [f"Mass-{k}kg" for k in [12, 24, 50, 120, 240, 420, 680, 950, 1400, 2100, 3200, 4500, 6200, 8500, 12000]],
        "configs": ["Dual-Wing", "Quad-Wing", "Drum-Spin", "Dish-Apex", "Tether-Boom"],
    },
    "W24": {
        "archetype": "animal", "category": "Fauna & Insects", "label": "Animals (Articulated Fauna)",
        "unit": "mm", "base_dims": (1950.0, 620.0, 1480.0), "density": 985.0,
        "subtypes": ["Highland Elk / Stag", "Gray Timber Wolf", "Equine Thoroughbred", "Coastal Bottlenose Dolphin", "Golden Eagle Soaring", "Grizzly Forest Bear", "Desert Arabian Oryx", "Arctic Polar Bear", "Coral Sea Turtle", "Savanna African Elephant"],
        "materials": ["Warm Fawn Coat Fur", "Silver-Ash Pelt", "Ivory Cream Fleece", "Smooth Marine Skin", "Layered Dark Feather", "Gloss Keratin Hoof", "Translucent Eye Lens", "Bony Antler Rack", "Thick Hide Texture", "Dappled Coastal Shell"],
        "conditions": ["Alert Standing", "Full Stride Trot", "Resting Calm", "Winter Heavy Coat", "Summer Sleek Coat", "Alpine Cold Mist", "Sunlight Rim-Lit", "Juvenile Proportions", "Swimming Glide", "Takeoff Wing-Spread"],
        "scales": [f"L-{k}cm" for k in [35, 55, 75, 95, 120, 145, 170, 195, 225, 260, 300, 360, 440, 560, 720]],
        "configs": ["Neutral-Pose", "Walk-Cycle", "Low-Poly-LOD", "Rig-Ready", "Sculpt-Subdiv"],
    },
    "W25": {
        "archetype": "insect", "category": "Fauna & Insects", "label": "Insects & Arthropods",
        "unit": "mm", "base_dims": (48.0, 62.0, 18.0), "density": 1060.0,
        "subtypes": ["Emerald Jewel Beetle", "Blue Darner Dragonfly", "Honeybee Pollinator", "Leafcutter Worker Ant", "Orchid Praying Mantis", "Monarch Wing Butterfly", "Stag Horned Beetle", "Cicada Canopy Singer", "Firefly Lantern Bug", "Atlas Moth Glider"],
        "materials": ["Iridescent Teal Chitin", "Amber Translucent Exoskel", "Velvet Black Thorax", "Veined Wing Membrane", "Fine Golden Setae", "Metallic Bronze Elytra", "Compound Ommatidia", "Hardened Mandible", "Waxy Pollinia Dust", "Bioluminescent Belly"],
        "conditions": ["Macro Studio Sharp", "Hovering Wing-Beat", "Leaf Perch", "Bark Camouflage", "Morning Dew Drops", "Sun-Refracting Shell", "Rest Wings Folded", "Flight Wings Open", "Burrow Emerge", "Night Glow Signal"],
        "scales": [f"Len-{k}mm" for k in [4, 6, 9, 12, 16, 20, 26, 32, 40, 48, 58, 70, 84, 102, 125]],
        "configs": ["Folded-Wing", "Spread-Wing", "Macro-Detail", "Bio-Robot-Ref", "Field-LOD"],
    },
    "W26": {
        "archetype": "cardboard", "category": "Raw Materials, Paper & Alloys", "label": "Cardboard & Corrugated Packaging",
        "unit": "mm", "base_dims": (520.0, 380.0, 320.0), "density": 320.0,
        "subtypes": ["A-Flute Heavy RSC Box", "B-Flute Retail Mailer", "C-Flute Pallet Shipper", "E-Flute Micro Display", "BC-Double-Wall Crate", "Die-Cut Foam Insert", "Honeycomb Core Slab", "Folded Corner Protector", "Open-Flap Shipping Box", "Corrugated Tube Cylinder"],
        "materials": ["Unbleached Kraft Liner", "Bleached White Top", "Recycled Testliner", "Moisture-Wax Coat", "High-Ring-Crush Medium", "Starch Adhesive Bond", "Printed Ink Label", "Glassine Greaseproof", "Anti-Static ESD Liner", "Bio-Barrier Hemp Pulp"],
        "conditions": ["Crisp Unopened", "Open Flaps Cutaway", "Edge-Crush Loaded", "High-Humidity Test", "Flat Die-Cut Blank", "Pallet Stacked", "Tape-Sealed Ready", "Recycle Compressed", "Moisture Dampened", "Drop-Test Impact"],
        "scales": [f"ECT-{k}" for k in [23, 26, 29, 32, 36, 40, 44, 48, 51, 55, 61, 71, 82, 95, 110]],
        "configs": ["Single-Wall", "Double-Wall", "Triple-Wall", "Cutaway-Flute", "Flat-Sheet"],
    },
    "W27": {
        "archetype": "paper", "category": "Raw Materials, Paper & Alloys", "label": "Paper, Sheets & Fiber Stock",
        "unit": "mm", "base_dims": (380.0, 290.0, 195.0), "density": 780.0,
        "subtypes": ["Archival Cotton Rag Ream", "Kraft Wrapping Roll", "Vellum Drafting Sheet", "Heavy Watercolor Cold", "Newsprint Jumbo Spool", "Glassine Interleaf", "Origami Crease Blank", "Hardcover Notebook Block", "Thermal Receipt Coil", "Molded Pulp Tray"],
        "materials": ["100pct Cotton Rag", "Softwood Kraft Pulp", "Hardwood Bleached", "Bamboo Fiber Blend", "Hemp Archival Stock", "Linen Laid Texture", "Recycled Post-Consumer", "Kaolin Clay Coated", "Translucent Trace Film", "Cotton-Mulberry Washi"],
        "conditions": ["Dry Flat Ream", "Curled Corner Edge", "Fresh-Cut Trim", "Deckle Torn Edge", "Printed Blueprint Grid", "Pressed Emboss", "Spool Wound Tight", "Fan-Spread Cascade", "Aged Cream Tone", "Water-Ripple Wave"],
        "scales": [f"{k}-gsm" for k in [45, 60, 75, 80, 90, 100, 120, 150, 180, 210, 250, 300, 350, 400, 500]],
        "configs": ["Flat-Ream", "Spool-Roll", "Fan-Sheet", "Bound-Block", "Die-Fold"],
    },
    "W28": {
        "archetype": "metal_alloy", "category": "Raw Materials, Paper & Alloys", "label": "Metals & Engineered Alloys",
        "unit": "mm", "base_dims": (920.0, 560.0, 440.0), "density": 7850.0,
        "subtypes": ["Structural Wide-Flange I-Beam", "CNC Billet Bar Stock", "Perforated Mesh Sheet", "Hexagonal Forged Ingot", "Spun Coil Strip Roll", "Welded Pipe Flange", "Extruded Heat-Sink Fin", "Threaded Fastener Array", "Cast Turbine Blank", "Precision Shim Pack"],
        "materials": ["Structural Steel A36", "Stainless 316L", "Titanium Ti-6Al-4V", "Aluminum 6061-T6", "Aluminum 7075-T6", "Copper C11000", "Naval Brass C46400", "Inconel 718 Superalloy", "Tool Steel D2", "Magnesium AZ31B"],
        "conditions": ["Mill Scale Raw", "Bead-Blasted Matte", "Brushed Linear Grain", "Mirror Lapped", "Anodized Navy #0B2545", "Heat-Tinted Weld", "Hot-Dip Galvanized", "Shot-Peened Fatigue", "Passivated Clean", "Patina Aged"],
        "scales": [f"Thk-{k}mm" for k in [0.8, 1.5, 2.5, 3.2, 5, 6, 8, 10, 12, 16, 20, 25, 32, 40, 50]],
        "configs": ["Profile-Bar", "Sheet-Plate", "Ingot-Cast", "Tube-Hollow", "Specimen-Kit"],
    },
    "W29": {
        "archetype": "raw_material", "category": "Raw Materials, Paper & Alloys", "label": "All Raw Materials & Minerals",
        "unit": "mm", "base_dims": (860.0, 620.0, 480.0), "density": 2650.0,
        "subtypes": ["Hex Quartz Crystal Cluster", "Stacked Kiln Timber Logs", "Core-Drilled Granite Sample", "Glass Cullet Hopper Batch", "Polymer Pellet Feedstock", "Raw Rubber Bale Stack", "Calcined Ceramic Powder", "Copper Chalcopyrite Ore", "Graphite Electrode Block", "Basalt Fiber Spool"],
        "materials": ["Clear SiO2 Quartz", "Amethyst Purple Quartz", "Hardwood White Oak", "Sierra Granite Core", "Soda-Lime Cullet", "Recycled PET Pellets", "Natural Hevea Latex", "Alumina 99.5% Ceramic", "High-Grade Iron Ore", "Carbon Pitch Coke"],
        "conditions": ["Raw Quarry Cut", "Washed Graded", "Crushed Aggregate", "Kiln-Dried 8pct", "Lab Assay Polished", "Wet Excavated", "Thermal Annealed", "Bulk Bag Pallet", "High-Purity 5N", "Fractured Cleavage"],
        "scales": [f"Batch-{k}kg" for k in [5, 10, 25, 50, 100, 200, 350, 500, 750, 1000, 1500, 2000, 3000, 5000, 10000]],
        "configs": ["Single-Specimen", "Cluster-Group", "Pallet-Cube", "Core-Cylinder", "Bulk-Tray"],
    },
    "W30": {
        "archetype": "fire_fx", "category": "Atmospheric FX (Fire, Clouds, Lightning)", "label": "Fire & Combustion Plumes",
        "unit": "m", "base_dims": (3.2, 3.2, 6.4), "density": 0.35,
        "subtypes": ["Campfire Wood Flame", "Industrial Flare Stack", "Jet Afterburner Plume", "Wildfire Crown Tongue", "Candle Micro-Taper", "Plasma Arc Torch", "Forge Furnace Hearth", "Rocket Engine Exhaust", "Gas Stove Ring", "Beacon Brazier Fire"],
        "materials": ["Yellow-White 1400C Core", "Amber-Orange Outer", "Soot-Rich Dark Smoke", "Glowing Red Ember", "Blue Methane Clean", "Hydrogen Faint Plume", "Copper Green Flame", "Ionized Violet Plasma", "Steam-Mixed Exhaust", "Sparks Cascade"],
        "conditions": ["Calm Vertical Rise", "Crosswind Tilted", "Low-Oxygen Smoky", "High-Pressure Mach", "Ignition Burst", "Sustained Steady", "Dying Coals Glow", "Night Exposure", "Rain-Sizzle Steam", "Turbulent Vortex"],
        "scales": [f"Pwr-{k}kW" for k in [1, 5, 15, 40, 100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000, 250000]],
        "configs": ["Core-Shell", "Ribbon-Twist", "Column-Smoke", "Nozzle-Jet", "Radial-Ring"],
    },
    "W31": {
        "archetype": "cloud_fx", "category": "Atmospheric FX (Fire, Clouds, Lightning)", "label": "Clouds & Weather Decks",
        "unit": "m", "base_dims": (800.0, 620.0, 240.0), "density": 0.001,
        "subtypes": ["Fair-Weather Cumulus", "Anvil Cumulonimbus", "Layered Stratus Deck", "High Cirrus Wisps", "Lenticular Mountain Cap", "Altocumulus Mackerel", "Mammatus Storm Pouch", "Shelf Cloud Roll", "Valley Radiation Fog", "Oragraphic Crest Mist"],
        "materials": ["Sunlit White Droplet", "Cool Blue Shadow Base", "Storm Slate Density", "Ice-Crystal Cirrus", "Golden Sunset Rim", "Silver-Lining Scatter", "Warm Peach Dusk", "Heavy Rain Virga", "Noctilucent Cyan", "Sub-Zero Supercooled"],
        "conditions": ["Midday High-Sun", "Sunset Backlit", "Thunderhead Charged", "Dawn Mist Low", "High-Wind Sheared", "Moonlit Night", "Broken Partly-Cloudy", "Solid Overcast", "Post-Storm Clearing", "Pre-Front Building"],
        "scales": [f"Base-{k}m" for k in [150, 300, 500, 800, 1200, 1600, 2000, 2600, 3200, 4000, 5000, 6500, 8000, 10000, 12000]],
        "configs": ["Multi-Lobe", "Flat-Deck", "Anvil-Tower", "Wisp-Band", "Ring-Cap"],
    },
    "W32": {
        "archetype": "lightning_fx", "category": "Atmospheric FX (Fire, Clouds, Lightning)", "label": "Lightning & Electrical Discharges",
        "unit": "m", "base_dims": (180.0, 120.0, 420.0), "density": 0.002,
        "subtypes": ["Cloud-to-Ground Negative", "Positive Superbolt", "Intra-Cloud Sheet Fork", "Volcanic Plume Strike", "Tower Upward Leader", "Tesla Coil Arc Tree", "Ball Plasma Discharge", "Jacobs-Ladder Climb", "Static ESD Micro-Spark", "Upper-Atmos Blue Jet"],
        "materials": ["White-Cyan 30kK Core", "Electric Violet Halo", "Ionized Indigo Branch", "Pure Blue Corona", "Magenta Sprite Glow", "Amber Dust Strike", "Green Copper Arc", "Soft Scattering Bloom", "High-Contrast Strobe", "Sub-Pixel Stepped Leader"],
        "conditions": ["Single Return Stroke", "Multi-Fork Cascade", "Heavy Storm Night", "Dry-Lightning Arid", "Over-Ocean Strike", "Skyscraper Arrestor", "Twin Parallel Bolts", "Branch-Dense Canopy", "Slow-Mo Leader", "Distant Horizon"],
        "scales": [f"Peak-{k}kA" for k in [5, 10, 18, 25, 35, 48, 65, 85, 110, 140, 175, 220, 270, 320, 400]],
        "configs": ["Vertical-Strike", "Fork-Tree", "Horizontal-Sheet", "Coil-Arc", "Multi-Branch"],
    },
}


def synthesize_world_sector(fam_id: str, local_idx: int) -> tuple:
    """Deterministic zero-collision combinatorial generator for local_idx in [0, 74999].

    Returns (product_name, materials, biome_cond, w_val, d_val, h_val, unit, density, config).
    """
    f = WORLD_FAMILIES[fam_id]
    st, mt, cd, sc, cf = f["subtypes"], f["materials"], f["conditions"], f["scales"], f["configs"]
    n_st, n_mt, n_cd, n_sc, n_cf = len(st), len(mt), len(cd), len(sc), len(cf)
    # Mixed-radix bijection guarantees 75,000 UNIQUE titles per family!
    i_st = local_idx % n_st
    r = local_idx // n_st
    i_mt = r % n_mt
    r //= n_mt
    i_cd = r % n_cd
    r //= n_cd
    i_sc = r % n_sc
    i_cf = (r // n_sc) % n_cf

    # Deterministic gentle parametric scaling per variant
    s_fac = 0.72 + ((local_idx * 2654435761) & 0xFFFF) / 65535.0 * 0.68
    bw, bd, bh = f["base_dims"]
    w_v = round(bw * s_fac, 1)
    d_v = round(bd * (0.85 + 0.30 * (((local_idx * 1597334677) & 0xFF) / 255.0)), 1)
    h_v = round(bh * (0.80 + 0.42 * (((local_idx * 3812015801) & 0xFF) / 255.0)), 1)

    name = f"{st[i_st]} — {mt[i_mt]} — {cd[i_cd]} ({sc[i_sc]}, {cf[i_cf]})"
    mat_txt = f"{mt[i_mt]}; {f['label']}; {cd[i_cd]}; density {f['density']} kg/m³"
    return (name, mat_txt, cd[i_cd], w_v, d_v, h_v, f["unit"], f["density"], cf[i_cf])


if __name__ == "__main__":
    total = sum(len(v["subtypes"]) * len(v["materials"]) * len(v["conditions"]) * len(v["scales"]) * len(v["configs"]) for v in WORLD_FAMILIES.values())
    print(f"Families: {len(WORLD_FAMILIES)} | Procedural capacity: {total:,} unique zero-collision sectors (+100,000 existing OPO = {total + 100_000:,})")
    for fid in ("W01", "W06", "W07", "W10", "W11", "W20", "W23", "W25", "W26", "W30", "W31", "W32"):
        print(fid, synthesize_world_sector(fid, 12345))
