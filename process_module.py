"""
process_module.py  —  BIDC Machine Matching Engine
----------------------------------------------------
Replaces the generic manufacturing-process ML classifier with a
physics-grounded constraint-satisfaction + weighted-scoring engine that
maps a user's part requirements to the exact BIDC machine(s) that can
manufacture it, based on real machine specs from purdue.edu/bidc/resources/

No ML training required.  The "match %" shown in the UI is a normalised
score (0-100) based on how well each machine satisfies the user's material,
dimensional, tolerance, and operation requirements.
"""
from __future__ import annotations

# Tolerance look-up: user choice -> required achievable mm accuracy
TOLERANCE_MM = {
    "rough":     2.00,
    "standard":  0.50,
    "precision": 0.05,
}

# ══════════════════════════════════════════════════════════════════════════
#  BIDC MACHINE DATABASE
# ══════════════════════════════════════════════════════════════════════════
BIDC_MACHINES = [
    # ── METAL WORKING LAB ────────────────────────────────────────────────
    {
        "id": "haas_umc500ss",
        "name": "Haas UMC-500SS",
        "full_name": "Haas UMC-500SS — 5-Axis CNC Mill",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "5-Axis CNC Milling",
        "process_desc": "Full simultaneous 5-axis milling for complex 3D metal parts with undercuts, compound angles, and multi-face features in a single setup.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel, stainless, aluminum, titanium, brass, copper",
        "env_x": 610, "env_y": 406, "env_z": 406,
        "best_ops": ["subtractive"],
        "best_shapes": ["complex_3d", "prismatic_3d", "cylindrical"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.005,
        "score_weights": {
            "op_subtractive": 25, "shape_complex_3d": 30, "shape_prismatic_3d": 20,
            "shape_cylindrical": 15, "tol_precision": 25, "tol_standard": 15,
            "mat_metal_ferrous": 10, "mat_metal_nonferrous": 15,
        },
        "equipment_detail": "12,000 RPM · CAT-40 · 50-tool ATC · B: -35 to 120 deg · C: 360 deg",
        "tip": "Best for parts with undercuts or features on multiple faces. 5-axis = fewer setups and better accuracy.",
    },
    {
        "id": "haas_vf4",
        "name": "Haas VF-4",
        "full_name": "Haas VF-4 — 4-Axis CNC Mill (Large Bed)",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "CNC Milling (4-Axis, Large)",
        "process_desc": "High-capacity 4-axis CNC mill with the largest work envelope in the metal shop — 50x20x25 inches — for large metal plates, frames, and fixtures.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel, stainless, aluminum, titanium, brass, copper",
        "env_x": 1270, "env_y": 508, "env_z": 635,
        "best_ops": ["subtractive"],
        "best_shapes": ["prismatic_3d", "flat_profile", "complex_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.01,
        "score_weights": {
            "op_subtractive": 25, "shape_prismatic_3d": 25, "shape_flat_profile": 15,
            "shape_complex_3d": 15, "dim_large": 30, "tol_precision": 20,
            "tol_standard": 15, "mat_metal_ferrous": 10, "mat_metal_nonferrous": 10,
        },
        "equipment_detail": "15,000 RPM · CAT-40 · 30-tool ATC · 50x20x25 inch travel",
        "tip": "Largest metal CNC mill at BIDC — ideal for big brackets, plates, and structural frames.",
    },
    {
        "id": "haas_vf2",
        "name": "Haas VF-2",
        "full_name": "Haas VF-2 — CNC Mill (Standard)",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "CNC Milling (3-Axis)",
        "process_desc": "Standard 3-axis CNC mill for medium-sized metal parts — 30x16x20 inch travel — covers the majority of machined metal part sizes.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel, stainless, aluminum, titanium, brass, copper",
        "env_x": 762, "env_y": 406, "env_z": 508,
        "best_ops": ["subtractive"],
        "best_shapes": ["prismatic_3d", "flat_profile"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.01,
        "score_weights": {
            "op_subtractive": 25, "shape_prismatic_3d": 25, "shape_flat_profile": 15,
            "tol_precision": 20, "tol_standard": 20,
            "mat_metal_ferrous": 10, "mat_metal_nonferrous": 10,
        },
        "equipment_detail": "15,000 RPM · CAT-40 · 20-tool ATC · 30x16x20 inch travel",
        "tip": "Go-to general-purpose metal CNC mill for brackets, housings, and most machined parts.",
    },
    {
        "id": "sharp_knee_mill",
        "name": "Sharp TMV-K-N",
        "full_name": "Sharp TMV-K-N — Manual Knee Mill",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "Manual Milling",
        "process_desc": "Manual Bridgeport-style knee mill for simple metal features, single operations, and setups that don't need CNC programming.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel, aluminum, brass, softer metals",
        "env_x": 991, "env_y": 414, "env_z": 400,
        "best_ops": ["subtractive"],
        "best_shapes": ["prismatic_3d", "flat_profile"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.05,
        "score_weights": {
            "op_subtractive": 15, "shape_prismatic_3d": 15,
            "tol_rough": 20, "tol_standard": 10,
        },
        "equipment_detail": "4,500 RPM · R8 spindle · 39x16.3 inch table",
        "tip": "No programming needed — great for simple slots, holes, and quick one-off features.",
    },
    {
        "id": "haas_st20y",
        "name": "Haas ST-20Y",
        "full_name": "Haas ST-20Y — CNC Lathe (Y-axis + Live Tooling)",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "CNC Turning with Live Tooling",
        "process_desc": "CNC lathe with Y-axis and live tooling — for complex turned parts that also need cross-holes, flats, or off-centre milled features in one setup.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel, stainless, aluminum, titanium, brass, copper",
        "env_x": 213, "env_y": 102, "env_z": 572,
        "best_ops": ["subtractive"],
        "best_shapes": ["cylindrical"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.005,
        "score_weights": {
            "op_subtractive": 20, "shape_cylindrical": 45,
            "tol_precision": 25, "tol_standard": 15,
            "mat_metal_ferrous": 10, "mat_metal_nonferrous": 15,
        },
        "equipment_detail": "4,000 RPM · 6-inch chuck · 12-tool turret · Y-axis 4 inch · Z 22.5 inch",
        "tip": "For shafts or turned parts that also need cross-holes, keyways, or off-centre features.",
    },
    {
        "id": "haas_st20",
        "name": "Haas ST-20",
        "full_name": "Haas ST-20 — CNC Lathe",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "CNC Turning",
        "process_desc": "Standard CNC lathe for cylindrical metal parts — shafts, bushings, pins, and threaded rods up to approx 8-inch diameter x 22-inch length.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel, stainless, aluminum, titanium, brass, copper",
        "env_x": 213, "env_y": 213, "env_z": 572,
        "best_ops": ["subtractive"],
        "best_shapes": ["cylindrical"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.005,
        "score_weights": {
            "op_subtractive": 20, "shape_cylindrical": 40,
            "tol_precision": 20, "tol_standard": 15,
            "mat_metal_ferrous": 10, "mat_metal_nonferrous": 10,
        },
        "equipment_detail": "4,000 RPM · 6-inch chuck · 12-tool turret · Z 22.5 inch",
        "tip": "For round/cylindrical turned parts. Max diameter approx 8 inch, max length 22 inch.",
    },
    {
        "id": "sharp_lathe",
        "name": "Sharp 1118H",
        "full_name": "Sharp 1118H — Manual Lathe",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "⚙️",
        "process": "Manual Turning",
        "process_desc": "Manual lathe for simple turning, facing, threading, and parting on smaller cylindrical metal stock.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel, aluminum, brass",
        "env_x": 279, "env_y": 279, "env_z": 457,
        "best_ops": ["subtractive"],
        "best_shapes": ["cylindrical"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.05,
        "score_weights": {
            "op_subtractive": 15, "shape_cylindrical": 25, "tol_rough": 20,
        },
        "equipment_detail": "4,000 RPM · 5C collet · 11-inch swing x 18-inch between centres",
        "tip": "No CNC needed — for simple OD/ID turning and threading on small round stock.",
    },
    {
        "id": "wardjet_waterjet",
        "name": "Wardjet A-1212",
        "full_name": "Wardjet A-1212 — Abrasive Waterjet Cutter",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "💧",
        "process": "Waterjet Cutting",
        "process_desc": "60,000 PSI abrasive waterjet cuts 2D flat profiles in virtually any metal up to 2 inches thick, plus composites, ceramics — zero heat-affected zone.",
        "material_classes": ["metal_ferrous", "metal_nonferrous", "composite", "ceramic"],
        "material_note": "Any material up to 1-inch (25 mm) thick — metals, composites, ceramics, glass",
        "env_x": 1219, "env_y": 1219, "env_z": 25,
        "best_ops": ["flat_cut", "subtractive"],
        "best_shapes": ["flat_profile"],
        "can_join": False, "flat_only": True, "min_tol_mm": 0.76,
        "score_weights": {
            "op_flat_cut": 45, "op_subtractive": 15, "shape_flat_profile": 45,
            "mat_metal_ferrous": 20, "mat_metal_nonferrous": 20,
            "mat_composite": 15, "tol_rough": 25, "tol_standard": 10,
        },
        "equipment_detail": "60,000 PSI · 4x4 ft bed · +/-0.030 inch tolerance · min hole 0.15 inch",
        "tip": "No heat-affected zone — great for heat-sensitive alloys, titanium, and composite flat profiles.",
    },
    {
        "id": "metal_bandsaw_horiz",
        "name": "DoAll C-916",
        "full_name": "DoAll C-916 — Horizontal Metal Bandsaw",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "🪚",
        "process": "Metal Band Sawing (Stock Cutoff)",
        "process_desc": "Horizontal bandsaw for cutting raw metal stock to near-net length before machining — mild steel, aluminum, and stainless up to 16x9 inch section.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel, aluminum, stainless steel",
        "env_x": 406, "env_y": 229, "env_z": 9999,
        "best_ops": ["subtractive", "flat_cut"],
        "best_shapes": ["flat_profile", "cylindrical", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 1.0,
        "score_weights": {
            "op_subtractive": 10, "tol_rough": 20,
            "mat_metal_ferrous": 10, "mat_metal_nonferrous": 10,
        },
        "equipment_detail": "16x9 inch max section · 105-275 SFM · 45-degree cuts",
        "tip": "Use first to cut stock to rough length, then move to mill or lathe for final dimensions.",
    },
    {
        "id": "metal_bandsaw_vert",
        "name": "DoAll 2013-V",
        "full_name": "DoAll 2013-V \u2014 Vertical Metal Bandsaw",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "\U0001fa9a",
        "process": "Vertical Band Sawing",
        "process_desc": "Vertical metal bandsaw for freehand curves and contour cuts in metal plate or bar stock \u2014 up to 12-inch height and 12-inch width from blade, 45-degree table tilt.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel, aluminum, stainless steel",
        "env_x": 305, "env_y": 305, "env_z": 9999,
        "best_ops": ["subtractive", "flat_cut"],
        "best_shapes": ["flat_profile", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 1.0,
        "score_weights": {
            "op_flat_cut": 15, "shape_flat_profile": 20,
            "mat_metal_ferrous": 10, "mat_metal_nonferrous": 10,
            "tol_rough": 20,
        },
        "equipment_detail": "12x12 inch capacity \u00b7 55-5200 SFM \u00b7 45-degree table tilt",
        "tip": "Use for contour cuts and curved profiles in metal that the horizontal bandsaw cannot do. Rougher tolerance than CNC \u2014 follow up on the mill for final dimensions.",
    },
    {
        "id": "ironworker_mp4000",
        "name": "MP4000 Ironworker",
        "full_name": "Metal Pro MP4000 — Ironworker Shear / Brake",
        "lab": "Metal Working",
        "lab_url": "https://www.purdue.edu/bidc/resources/metal-working/",
        "lab_icon": "🔩",
        "process": "Sheet Metal Shearing and Bending",
        "process_desc": "20-ton ironworker for shearing and brake-bending steel sheet and plate — up to 1/4-inch thick, 12-inch bend length.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel sheet up to 1/4-inch thick, aluminum sheet",
        "env_x": 305, "env_y": 203, "env_z": 6,
        "best_ops": ["flat_cut", "subtractive"],
        "best_shapes": ["flat_profile"],
        "can_join": False, "flat_only": True, "min_tol_mm": 0.5,
        "score_weights": {
            "op_flat_cut": 20, "shape_flat_profile": 25,
            "mat_metal_ferrous": 15, "mat_metal_nonferrous": 10,
            "tol_rough": 20, "tol_standard": 10,
        },
        "equipment_detail": "20-ton force · Bend 12x8 inch · Max 1/4-inch steel",
        "tip": "For bending sheet metal into brackets, channels, and enclosures.",
    },

    # ── PRINTING & PROTOTYPING LAB ───────────────────────────────────────
    {
        "id": "bambu_p1s",
        "name": "Bambu Lab P1S",
        "full_name": "Bambu Lab P1S — FDM 3D Printer",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🖨️",
        "process": "FDM 3D Printing",
        "process_desc": "Fast multi-material FDM printing in PLA, PETG, ABS, ASA, and TPU — fastest route from CAD to physical part for polymer prototypes and functional parts.",
        "material_classes": ["polymer"],
        "material_note": "PLA, PETG, ABS, ASA, TPU, PET, PVA — polymers ONLY",
        "env_x": 256, "env_y": 256, "env_z": 256,
        "best_ops": ["additive"],
        "best_shapes": ["complex_3d", "prismatic_3d", "flat_profile"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.2,
        "score_weights": {
            "op_additive": 40, "mat_polymer": 40,
            "shape_complex_3d": 20, "shape_prismatic_3d": 15,
            "tol_rough": 20, "tol_standard": 15,
        },
        "equipment_detail": "256x256x256 mm build volume · PLA / PETG / ABS / ASA / TPU / PET",
        "tip": "Fastest polymer printer at BIDC. Ideal for functional prototypes, enclosures, and test fits.",
    },
    {
        "id": "markforged_x7",
        "name": "Markforged X7",
        "full_name": "Markforged X7 — Composite FFF Printer",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🖨️",
        "process": "Composite 3D Printing (CF / Fiberglass / Aramid)",
        "process_desc": "Continuous fiber reinforcement — carbon fiber, fiberglass, or Kevlar — in an Onyx nylon base. Produces metal-strength-class parts without machining.",
        "material_classes": ["polymer", "composite"],
        "material_note": "Onyx (chopped-CF nylon) base + continuous CF, fiberglass, or Kevlar reinforcement",
        "env_x": 330, "env_y": 270, "env_z": 200,
        "best_ops": ["additive", "composite_layup"],
        "best_shapes": ["complex_3d", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.1,
        "score_weights": {
            "op_additive": 30, "op_composite_layup": 20,
            "mat_composite": 35, "mat_polymer": 20,
            "shape_complex_3d": 25, "tol_standard": 20, "tol_precision": 10,
        },
        "equipment_detail": "330x270x200 mm · Onyx + CF / fiberglass / Kevlar · 100-200 micron layers",
        "tip": "For lightweight structural parts needing metal-like stiffness without metal machining.",
    },
    {
        "id": "markforged_mark2",
        "name": "Markforged Mark 2",
        "full_name": "Markforged Mark 2 — Composite FFF Printer (Compact)",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🖨️",
        "process": "Composite 3D Printing (CF / Fiberglass) — Compact",
        "process_desc": "Same continuous-fiber composite printing as the X7 but with a smaller build envelope — best for smaller structural composite parts.",
        "material_classes": ["polymer", "composite"],
        "material_note": "Onyx + continuous CF, fiberglass, or Kevlar/aramid",
        "env_x": 320, "env_y": 132, "env_z": 154,
        "best_ops": ["additive", "composite_layup"],
        "best_shapes": ["complex_3d", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.1,
        "score_weights": {
            "op_additive": 25, "op_composite_layup": 15,
            "mat_composite": 30, "mat_polymer": 15,
            "shape_complex_3d": 20, "tol_standard": 15,
        },
        "equipment_detail": "320x132x154 mm · Onyx + CF / fiberglass / Kevlar",
        "tip": "Use when your part fits the smaller envelope and you need CF or fiberglass reinforcement.",
    },
    {
        "id": "formlabs_fuse1",
        "name": "Formlabs Fuse 1",
        "full_name": "Formlabs Fuse 1 — SLS 3D Printer (Nylon 12)",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🖨️",
        "process": "SLS 3D Printing — Nylon 12",
        "process_desc": "Selective laser sintering in Nylon 12 — no support structures needed, excellent for complex assemblies, living hinges, and durable nylon housings.",
        "material_classes": ["polymer"],
        "material_note": "Nylon 12 Gray only (SLS powder bed)",
        "env_x": 165, "env_y": 165, "env_z": 300,
        "best_ops": ["additive"],
        "best_shapes": ["complex_3d", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.25,
        "score_weights": {
            "op_additive": 35, "mat_polymer": 30,
            "shape_complex_3d": 35, "tol_rough": 20, "tol_standard": 15,
        },
        "equipment_detail": "165x165x300 mm · Nylon 12 · 110 micron Z resolution · Fuse Sift post-processing",
        "tip": "No support structures — perfect for organic shapes, lattices, and interlocking assemblies.",
    },
    {
        "id": "formlabs_form3b",
        "name": "Formlabs Form 3B+",
        "full_name": "Formlabs Form 3B+ — SLA Resin Printer",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🖨️",
        "process": "SLA Resin 3D Printing",
        "process_desc": "Highest-resolution printer at BIDC — 25 micron layer resolution in engineering resins: High-Temp, Rigid 10k, Elastic 50A, Castable Wax, BioMed Clear.",
        "material_classes": ["polymer"],
        "material_note": "High-Temp, Rigid 10k, Elastic 50A, Castable Wax, BioMed Clear resins",
        "env_x": 145, "env_y": 145, "env_z": 185,
        "best_ops": ["additive"],
        "best_shapes": ["complex_3d", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.025,
        "score_weights": {
            "op_additive": 30, "mat_polymer": 25,
            "shape_complex_3d": 30, "tol_precision": 35, "tol_standard": 20,
        },
        "equipment_detail": "145x145x185 mm · 25-300 micron layers · High-Temp / Rigid 10k / Elastic / Castable Wax",
        "tip": "Highest detail and surface finish. Requires Form Wash + Cure post-processing.",
    },
    {
        "id": "fablight_fl4500",
        "name": "Fablight FL4500",
        "full_name": "Fablight FL4500 — Metal Fiber Laser Cutter",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🔆",
        "process": "Metal Laser Cutting",
        "process_desc": "4,500W fiber laser for precision 2D metal profiles — mild steel up to 1/4-inch, stainless up to 3/16-inch, aluminum up to 1/8-inch, copper/brass up to 1/16-inch, titanium. Also cuts metal tube up to 2-inch diameter.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel <=1/4 in, stainless <=3/16 in, aluminum <=1/8 in, copper/brass/bronze <=1/16 in, titanium, molybdenum",
        "env_x": 1270, "env_y": 635, "env_z": 6,
        "best_ops": ["flat_cut"],
        "best_shapes": ["flat_profile"],
        "can_join": False, "flat_only": True, "min_tol_mm": 0.127,
        "score_weights": {
            "op_flat_cut": 50, "shape_flat_profile": 50,
            "mat_metal_ferrous": 25, "mat_metal_nonferrous": 25,
            "tol_standard": 20, "tol_rough": 15,
        },
        "equipment_detail": "50x25 inch sheet · Tube: 0.5-2 inch dia, 80 inch long · 4,500W pulsed fiber",
        "tip": "Best for metal 2D profiles and brackets from sheet stock. Min sheet 5x5 inch. Also cuts metal tube.",
    },
    {
        "id": "trotec_speedy400",
        "name": "Trotec Speedy 400 Flexx",
        "full_name": "Trotec Speedy 400 Flexx — CO2 Laser (Non-Metal)",
        "lab": "Printing and Prototyping",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "lab_icon": "🔆",
        "process": "Non-Metal Laser Cutting and Engraving",
        "process_desc": "CO2 laser cuts and engraves wood, acrylic, leather, cardboard, cotton, felt, paper, and HDPE up to 1/2-inch thick. Cannot cut PVC, fiberglass, carbon fiber, or polystyrene foam.",
        "material_classes": ["wood", "polymer"],
        "material_note": "Plywood, hardwood, acrylic, HDPE (<=1/8 in), cardboard, leather, cotton/felt, paper. PROHIBITED: PVC, fiberglass, carbon fiber, polystyrene foam, PET.",
        "env_x": 991, "env_y": 610, "env_z": 13,
        "best_ops": ["flat_cut", "wood_shaping"],
        "best_shapes": ["flat_profile"],
        "can_join": False, "flat_only": True, "min_tol_mm": 0.127,
        "score_weights": {
            "op_flat_cut": 45, "op_wood_shaping": 20, "shape_flat_profile": 45,
            "mat_wood": 35, "mat_polymer": 20, "tol_standard": 15, "tol_rough": 20,
        },
        "equipment_detail": "39x24 inch bed · 60-250W CO2 + 20-50W fiber · Max 0.5-inch thick",
        "tip": "For wood, acrylic, and fabric flat cutouts and engravings. Cannot cut PVC, fiberglass, or carbon fiber.",
    },

    # ── COMPOSITES LAB ────────────────────────────────────────────────────
    {
        "id": "composite_wet_layup",
        "name": "Wet Layup",
        "full_name": "Wet Layup — Composites Lab",
        "lab": "Composites",
        "lab_url": "https://www.purdue.edu/bidc/resources/composites/",
        "lab_icon": "🧱",
        "process": "Composite Wet Layup",
        "process_desc": "Hand layup of carbon fiber, fiberglass, or Kevlar fabric with epoxy resin over a mold (MDF, foam, tooling board, or 3D-printed). Best for body panels, shells, and moderately complex shapes.",
        "material_classes": ["composite"],
        "material_note": "Carbon fiber, fiberglass, Kevlar — epoxy matrix. Requires mold.",
        "env_x": 9999, "env_y": 9999, "env_z": 9999,
        "best_ops": ["composite_layup"],
        "best_shapes": ["flat_profile", "complex_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.5,
        "score_weights": {
            "op_composite_layup": 55, "mat_composite": 55,
            "shape_flat_profile": 20, "shape_complex_3d": 15,
            "tol_rough": 25, "tol_standard": 15,
        },
        "equipment_detail": "Carbon fiber / fiberglass / Kevlar · Epoxy resin · MDF or foam molds",
        "tip": "Plan your mold in advance. Cure time is 24h+. Contact the lab before your first session.",
    },
    {
        "id": "composite_vacuum_infusion",
        "name": "Vacuum Infusion",
        "full_name": "Vacuum Infusion — Composites Lab",
        "lab": "Composites",
        "lab_url": "https://www.purdue.edu/bidc/resources/composites/",
        "lab_icon": "🧱",
        "process": "Composite Vacuum Infusion",
        "process_desc": "Vacuum-assisted resin infusion achieves higher fiber volume fraction and better mechanical properties than wet layup — for structural composite panels and shells.",
        "material_classes": ["composite"],
        "material_note": "Carbon fiber, fiberglass, Kevlar — vacuum infusion resin system",
        "env_x": 9999, "env_y": 9999, "env_z": 9999,
        "best_ops": ["composite_layup"],
        "best_shapes": ["flat_profile", "complex_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.3,
        "score_weights": {
            "op_composite_layup": 55, "mat_composite": 55,
            "shape_flat_profile": 20, "shape_complex_3d": 20, "tol_standard": 20,
        },
        "equipment_detail": "Vacuum pump · Infusion mesh · Carbon fiber / fiberglass / Kevlar · Vacuum bag",
        "tip": "Better mechanical properties than wet layup. Requires vacuum pump setup — consult lab first.",
    },
    {
        "id": "composite_prepreg",
        "name": "Prepreg Oven",
        "full_name": "Prepreg Oven — Composites Lab",
        "lab": "Composites",
        "lab_url": "https://www.purdue.edu/bidc/resources/composites/",
        "lab_icon": "🧱",
        "process": "Prepreg Composite Layup",
        "process_desc": "Oven-cured prepreg for highest-performance composite parts — bring your own prepreg rolls. Best fiber volume fraction and surface finish of all composite methods.",
        "material_classes": ["composite"],
        "material_note": "Any prepreg (bring your own) — carbon fiber and fiberglass prepreg most common",
        "env_x": 9999, "env_y": 9999, "env_z": 9999,
        "best_ops": ["composite_layup"],
        "best_shapes": ["flat_profile", "complex_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.2,
        "score_weights": {
            "op_composite_layup": 55, "mat_composite": 55,
            "tol_standard": 20, "tol_precision": 25,
        },
        "equipment_detail": "Curing oven · Vacuum bag · Bring-your-own prepreg rolls",
        "tip": "Highest-performance composite method. Bring your own prepreg and plan cure schedule with the lab.",
    },

    # ── HOT WORKS LAB ─────────────────────────────────────────────────────
    {
        "id": "tig_welder",
        "name": "Lincoln Precision TIG 375",
        "full_name": "Lincoln Electric Precision TIG 375 — TIG Welder",
        "lab": "Hot Works",
        "lab_url": "https://www.purdue.edu/bidc/resources/hot-works/",
        "lab_icon": "🔥",
        "process": "TIG Welding (GTAW)",
        "process_desc": "High-precision AC/DC TIG welder up to 420A — clean, high-quality welds on steel, stainless, aluminum (AC mode), titanium, and copper alloys.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel, stainless, aluminum (AC mode), titanium, copper alloys",
        "env_x": 9999, "env_y": 9999, "env_z": 9999,
        "best_ops": ["joining"],
        "best_shapes": ["flat_profile", "prismatic_3d", "complex_3d", "cylindrical"],
        "can_join": True, "flat_only": False, "min_tol_mm": 0.5,
        "score_weights": {
            "op_joining": 55, "mat_metal_ferrous": 20, "mat_metal_nonferrous": 25,
            "tol_standard": 20, "tol_rough": 15,
        },
        "equipment_detail": "375A output · AC/DC · Steel, stainless, Al (AC), titanium",
        "tip": "Precision TIG — for thin or delicate joints where weld quality and appearance matter.",
    },
    {
        "id": "mig_welder",
        "name": "Lincoln Power MIG 210 MP",
        "full_name": "Lincoln Electric Power MIG 210 MP — MIG / Stick Welder",
        "lab": "Hot Works",
        "lab_url": "https://www.purdue.edu/bidc/resources/hot-works/",
        "lab_icon": "🔥",
        "process": "MIG Welding (GMAW)",
        "process_desc": "Multi-process MIG/Stick welder for fast structural welds on steel, stainless, and aluminum (with spool gun attachment).",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel, stainless, aluminum (with Magnum Pro 100SG spool gun)",
        "env_x": 9999, "env_y": 9999, "env_z": 9999,
        "best_ops": ["joining"],
        "best_shapes": ["flat_profile", "prismatic_3d"],
        "can_join": True, "flat_only": False, "min_tol_mm": 1.0,
        "score_weights": {
            "op_joining": 50, "mat_metal_ferrous": 25, "mat_metal_nonferrous": 15,
            "tol_rough": 20,
        },
        "equipment_detail": "120V: 20-140A · 230V: 20-220A · MIG + Stick + spool gun for aluminum",
        "tip": "Faster than TIG — ideal for structural tacks and frame welds on steel. Safety orientation required.",
    },
    {
        "id": "plasma_cutter",
        "name": "Hobart AirForce 27i",
        "full_name": "Hobart AirForce 27i — Plasma Cutter",
        "lab": "Hot Works",
        "lab_url": "https://www.purdue.edu/bidc/resources/hot-works/",
        "lab_icon": "🔥",
        "process": "Plasma Cutting",
        "process_desc": "Handheld plasma cutter for freehand cuts in mild steel, stainless, and aluminum. Fast rough cutting before secondary machining or grinding.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Mild steel, stainless steel, aluminum",
        "env_x": 9999, "env_y": 9999, "env_z": 50,
        "best_ops": ["flat_cut", "subtractive"],
        "best_shapes": ["flat_profile"],
        "can_join": False, "flat_only": True, "min_tol_mm": 2.0,
        "score_weights": {
            "op_flat_cut": 20, "shape_flat_profile": 20,
            "mat_metal_ferrous": 15, "tol_rough": 25,
        },
        "equipment_detail": "14-30A · 120V / 240V · Freehand handheld · Mild steel, stainless, aluminum",
        "tip": "For rough prep cuts only — not precision. Follow with grinding or machining to final size.",
    },
    {
        "id": "oxy_acetylene",
        "name": "Harris Model 85",
        "full_name": "Harris Model 85 — Oxy-Acetylene Torch",
        "lab": "Hot Works",
        "lab_url": "https://www.purdue.edu/bidc/resources/hot-works/",
        "lab_icon": "🔥",
        "process": "Oxy-Acetylene Welding / Brazing / Cutting",
        "process_desc": "Oxy-acetylene torch for cutting steel plate up to 5 inches thick, welding thin steel up to 1/2 inch, and brazing dissimilar metals like copper, brass, and bronze.",
        "material_classes": ["metal_ferrous", "metal_nonferrous"],
        "material_note": "Steel (cutting and welding), copper/brass/bronze (brazing)",
        "env_x": 9999, "env_y": 9999, "env_z": 127,
        "best_ops": ["joining", "flat_cut"],
        "best_shapes": ["flat_profile"],
        "can_join": True, "flat_only": False, "min_tol_mm": 2.0,
        "score_weights": {
            "op_joining": 25, "op_flat_cut": 15,
            "mat_metal_ferrous": 15, "mat_metal_nonferrous": 15, "tol_rough": 25,
        },
        "equipment_detail": "Cuts <=5 inch plate · Welds <=1/2 inch steel · Brazing copper/brass/bronze",
        "tip": "Use for brazing dissimilar metals or torch-cutting thick plate where plasma is unavailable.",
    },

    # ── BLACKSMITHING LAB ─────────────────────────────────────────────────
    {
        "id": "forge_and_press",
        "name": "Propane Forge + Hydraulic Press",
        "full_name": "Propane Forge + 15kW Induction Forge + 16-Ton Press — Blacksmithing Lab",
        "lab": "Blacksmithing",
        "lab_url": "https://www.purdue.edu/bidc/resources/blacksmithing/",
        "lab_icon": "🔨",
        "process": "Hot Forging",
        "process_desc": "Propane or 15kW induction forge heats steel to forging temp; 16-ton hydraulic press shapes it. For blades, tools, and high-strength steel parts where forged grain structure is required.",
        "material_classes": ["metal_ferrous"],
        "material_note": "Mild steel (1018), 80CrV2, 15N20, Damascus billet stock — ferrous steels only",
        "env_x": 600, "env_y": 300, "env_z": 150,
        "best_ops": ["forging"],
        "best_shapes": ["flat_profile", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 1.0,
        "score_weights": {
            "op_forging": 60, "mat_metal_ferrous": 40,
            "tol_rough": 25, "tol_standard": 10,
        },
        "equipment_detail": "Propane forge · 15kW induction forge · 16-ton hydraulic press · 40+ tongs and hammers",
        "tip": "For forged-grain steel tools and blades. Forging improves fatigue life vs cast or machined parts.",
    },

    # ── WOODWORKING LAB ───────────────────────────────────────────────────
    {
        "id": "shopsabre_cnc_router",
        "name": "Shopsabre Pro 404",
        "full_name": "Shopsabre Pro 404 — CNC Gantry Router (Wood)",
        "lab": "Woodworking",
        "lab_url": "https://www.purdue.edu/bidc/resources/woodworking/",
        "lab_icon": "🪵",
        "process": "CNC Wood Routing",
        "process_desc": "Large-format CNC gantry router for precision cutting and carving of full 4x8 ft wood sheets with 12-inch gantry clearance. Ideal for furniture, panels, and composite molds.",
        "material_classes": ["wood"],
        "material_note": "Hardwoods, softwoods, plywood, MDF — wood only",
        "env_x": 2438, "env_y": 1219, "env_z": 305,
        "best_ops": ["subtractive", "wood_shaping", "flat_cut"],
        "best_shapes": ["flat_profile", "prismatic_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.25,
        "score_weights": {
            "op_wood_shaping": 45, "op_subtractive": 20, "op_flat_cut": 25,
            "mat_wood": 50, "shape_flat_profile": 35, "shape_prismatic_3d": 20,
            "dim_large": 25,
        },
        "equipment_detail": "48x96 inch bed · 12-inch gantry clearance · Hardwoods, plywood, MDF",
        "tip": "Full 4x8 ft sheet capacity — ideal for panels, furniture, CNC-carved parts, and composite molds.",
    },
    {
        "id": "wood_bandsaw",
        "name": "Powermatic PM2415B",
        "full_name": "Powermatic PM2415B — Wood Bandsaw",
        "lab": "Woodworking",
        "lab_url": "https://www.purdue.edu/bidc/resources/woodworking/",
        "lab_icon": "🪵",
        "process": "Wood Band Sawing",
        "process_desc": "Wood/plastic bandsaw for curved cuts and resawing — up to 24-inch width, 15-inch height, 45-degree table tilt.",
        "material_classes": ["wood", "polymer"],
        "material_note": "Wood and plastic only — no metal",
        "env_x": 610, "env_y": 381, "env_z": 9999,
        "best_ops": ["wood_shaping", "flat_cut", "subtractive"],
        "best_shapes": ["flat_profile", "complex_3d"],
        "can_join": False, "flat_only": False, "min_tol_mm": 1.0,
        "score_weights": {
            "op_wood_shaping": 30, "mat_wood": 30, "mat_polymer": 15, "shape_flat_profile": 20,
        },
        "equipment_detail": "24x15 inch capacity · 45-degree right / 10-degree left tilt · Wood and plastic",
        "tip": "For curved wood cuts and resawing lumber. Also handles plastic sheet.",
    },
    {
        "id": "wood_lathe",
        "name": "Powermatic 3520C",
        "full_name": "Powermatic 3520C — Wood Lathe",
        "lab": "Woodworking",
        "lab_url": "https://www.purdue.edu/bidc/resources/woodworking/",
        "lab_icon": "🪵",
        "process": "Wood Turning",
        "process_desc": "Wood lathe for turning bowls, cylinders, spindles, and round wood profiles up to 20-inch diameter x 35-inch length.",
        "material_classes": ["wood"],
        "material_note": "Wood only",
        "env_x": 508, "env_y": 508, "env_z": 889,
        "best_ops": ["wood_shaping", "subtractive"],
        "best_shapes": ["cylindrical"],
        "can_join": False, "flat_only": False, "min_tol_mm": 0.5,
        "score_weights": {
            "op_wood_shaping": 40, "mat_wood": 45, "shape_cylindrical": 40,
        },
        "equipment_detail": "2hp · 35 inch between centres · 20 inch max diameter · Wood only",
        "tip": "For round wood parts — bowls, handles, legs, and spindles.",
    },
    {
        "id": "wood_planer",
        "name": "Powermatic 209HH-3",
        "full_name": "Powermatic 209HH-3 — Thickness Planer",
        "lab": "Woodworking",
        "lab_url": "https://www.purdue.edu/bidc/resources/woodworking/",
        "lab_icon": "🪵",
        "process": "Wood Planing and Surfacing",
        "process_desc": "Helical-head thickness planer for surfacing and dimensioning rough lumber to precise thickness — up to 20-inch wide, 8-inch thick.",
        "material_classes": ["wood"],
        "material_note": "Wood only — no metal, no plastic",
        "env_x": 508, "env_y": 203, "env_z": 9999,
        "best_ops": ["wood_shaping", "subtractive"],
        "best_shapes": ["flat_profile"],
        "can_join": False, "flat_only": True, "min_tol_mm": 0.5,
        "score_weights": {
            "op_wood_shaping": 30, "mat_wood": 35, "shape_flat_profile": 25,
        },
        "equipment_detail": "5,000 RPM helical head · 20 inch wide x 8 inch thick · Min 10 inch long stock",
        "tip": "For flattening and dimensioning rough-sawn lumber to exact thickness before further processing.",
    },
]


# ══════════════════════════════════════════════════════════════════════════
#  MATERIAL CLASS CLASSIFIER
# ══════════════════════════════════════════════════════════════════════════
def classify_material_class(name: str, density: float) -> str:
    n = name.lower()
    if any(k in n for k in ["carbon fiber","fiberglass","glass fiber","kevlar","aramid",
                             "basalt fiber","cf blend","gf blend","rtm","composite",
                             "laminate","carbon foam","fiber composite"]):
        return "composite"
    if any(k in n for k in ["ceramic","carbide","alumina","zirconia","boron",
                             "silicon carbide","silica ceramic"]):
        return "ceramic"
    if any(k in n for k in ["wood","lumber","pine","oak","maple","plywood","mdf"]):
        return "wood"
    polymer_kw = ["polymer","plastic","resin","rubber","polyimide","peek","pom",
                  "pvc","abs","pla","nylon","hdpe","ldpe","pet","tpu","silicone",
                  "nitrile","butyl","epdm","phenolic","polyurethane","aerogel",
                  "acrylic","polycarbonate"]
    if density < 2.1 or any(k in n for k in polymer_kw):
        return "polymer"
    ferrous_kw = ["steel","iron","cast iron","ductile iron","maraging","aisi","inconel",
                  "nickel alloy","high mn"]
    if any(k in n for k in ferrous_kw):
        return "metal_ferrous"
    return "metal_nonferrous"


# ══════════════════════════════════════════════════════════════════════════
#  CONSTRAINT FILTERING
# ══════════════════════════════════════════════════════════════════════════
def _dims_fit(machine: dict, dx: float, dy: float, dz: float) -> bool:
    if machine["env_x"] == 9999 and machine["env_y"] == 9999:
        return True
    user_dims = sorted([dx, dy, dz], reverse=True)
    mach_dims = sorted([machine["env_x"], machine["env_y"], machine["env_z"]], reverse=True)
    return all(u <= m for u, m in zip(user_dims, mach_dims))


def _tol_ok(machine: dict, required_tol_mm: float) -> bool:
    return machine["min_tol_mm"] <= required_tol_mm


# ══════════════════════════════════════════════════════════════════════════
#  SCORING
# ══════════════════════════════════════════════════════════════════════════
def _op_compatible(machine: dict, operation: str) -> bool:
    """
    Hard filter: machine must support the requested operation.
    subtractive <-> flat_cut are cross-compatible (waterjet, CNC mills do both).
    """
    ops = machine["best_ops"]
    if operation in ops:
        return True
    equiv = {"subtractive": {"flat_cut"}, "flat_cut": {"subtractive"}}
    return bool(equiv.get(operation, set()) & set(ops))


def _score_machine(machine: dict, user: dict) -> tuple:
    w = machine["score_weights"]
    score = 0.0
    reasons = []
    op      = user["operation"]
    shape   = user["shape"]
    mat_cls = user["material_class"]
    tol     = user["tolerance"]
    max_dim = max(user["dim_x"], user["dim_y"], user["dim_z"])

    for key, label in [
        (f"op_{op}",     f"Suited for {op.replace('_',' ')} operations"),
        (f"shape_{shape}", f"Handles {shape.replace('_',' ')} geometry"),
        (f"mat_{mat_cls}", f"Compatible with {mat_cls.replace('_',' ')} materials"),
        (f"tol_{tol}",   f"Achieves {tol} tolerance"),
    ]:
        if key in w:
            score += w[key]
            reasons.append(label)

    if "dim_large" in w and max_dim > 500:
        score += w["dim_large"]
        reasons.append("Large work envelope for big parts")

    if user.get("needs_joining") and machine["can_join"]:
        score += 20
        reasons.append("Supports welding / joining")

    return score, reasons


# ══════════════════════════════════════════════════════════════════════════
#  PUBLIC API
# ══════════════════════════════════════════════════════════════════════════
def match_bidc_machine(user_input: dict) -> list:
    """
    Filter and score all BIDC machines against the user's requirements.

    user_input keys
    ───────────────
    material_class : metal_ferrous | metal_nonferrous | polymer | wood | composite | ceramic
    operation      : subtractive | additive | flat_cut | joining |
                     composite_layup | forging | wood_shaping
    shape          : flat_profile | prismatic_3d | cylindrical | complex_3d
    dim_x, dim_y, dim_z : float  (mm)
    tolerance      : rough | standard | precision
    needs_joining  : bool

    Returns list of dicts sorted by match % descending:
      {"machine": <dict>, "score": <0-100 float>, "reasons": [<str>]}
    """
    mat_cls = user_input["material_class"]
    tol_mm  = TOLERANCE_MM[user_input["tolerance"]]
    dx = float(user_input["dim_x"])
    dy = float(user_input["dim_y"])
    dz = float(user_input["dim_z"])

    candidates = []
    for m in BIDC_MACHINES:
        if mat_cls not in m["material_classes"]:
            continue
        if not _op_compatible(m, user_input["operation"]):
            continue
        if not _dims_fit(m, dx, dy, dz):
            continue
        if not _tol_ok(m, tol_mm):
            continue
        raw, reasons = _score_machine(m, user_input)
        candidates.append({"machine": m, "raw": raw, "reasons": reasons})

    if not candidates:
        return []

    max_raw = max(c["raw"] for c in candidates) or 1.0
    results = []
    for c in candidates:
        results.append({
            "machine": c["machine"],
            "score":   round((c["raw"] / max_raw) * 100, 1),
            "reasons": c["reasons"],
        })
    results.sort(key=lambda x: x["score"], reverse=True)
    return results



# ══════════════════════════════════════════════════════════════════════════
#  NO-MATCH DIAGNOSTICS
# ══════════════════════════════════════════════════════════════════════════
# Lab contact info used in diagnostic messages
_LAB_CONTACTS = {
    "Metal Working":           ("Metal Working Lab",       "https://www.purdue.edu/bidc/resources/metal-working/"),
    "Printing & Prototyping":  ("Printing and Prototyping",  "https://www.purdue.edu/bidc/resources/printing-and-prototyping/"),
    "Printing and Prototyping": ("Printing and Prototyping",  "https://www.purdue.edu/bidc/resources/printing-and-prototyping/"),
    "Composites Lab":          ("Composites Lab",           "https://www.purdue.edu/bidc/resources/composites/"),
    "Composites":              ("Composites Lab",           "https://www.purdue.edu/bidc/resources/composites/"),
    "Hot Works":               ("Hot Works Lab",            "https://www.purdue.edu/bidc/resources/hot-works/"),
    "Blacksmithing":           ("Blacksmithing Lab",        "https://www.purdue.edu/bidc/resources/blacksmithing/"),
    "Woodworking":             ("Woodworking Lab",          "https://www.purdue.edu/bidc/resources/woodworking/"),
    "Electronics Lab":         ("Electronics Lab",          "https://www.purdue.edu/bidc/resources/electronics/"),
}

# Which lab to recommend first for each material class (fallback contact)
_MATERIAL_LAB_HINT = {
    "metal_ferrous":    "Metal Working",
    "metal_nonferrous": "Metal Working",
    "polymer":          "Printing and Prototyping",
    "composite":        "Composites",
    "wood":             "Woodworking",
    "ceramic":          "Metal Working",
}

# Human-readable labels
_OP_LABELS = {
    "subtractive":     "subtractive machining (milling / turning / cutting)",
    "additive":        "additive manufacturing (3D printing)",
    "flat_cut":        "flat profile cutting (laser / waterjet)",
    "joining":         "welding or brazing",
    "composite_layup": "composite layup",
    "forging":         "forging / blacksmithing",
    "wood_shaping":    "wood shaping (CNC router / lathe)",
}
_MAT_LABELS = {
    "metal_ferrous":    "ferrous metal (steel / stainless / iron)",
    "metal_nonferrous": "non-ferrous metal (aluminum / titanium / copper / brass)",
    "polymer":          "polymer / plastic",
    "composite":        "composite material (carbon fiber / fiberglass / Kevlar)",
    "wood":             "wood",
    "ceramic":          "ceramic",
}
_TOL_NEXT = {"precision": "standard", "standard": "rough"}
_TOL_LABELS = {"rough": ">1 mm (rough)", "standard": "0.1–1 mm (standard)", "precision": "<0.1 mm (precision)"}


def diagnose_no_match(user_input: dict) -> dict:
    """
    Called when match_bidc_machine() returns [].
    Returns a rich dict explaining exactly WHY no machine matched and what
    specific, numeric changes would unlock a recommendation.

    Returns:
      {
        "headline":      short one-liner,
        "reasons":       [str],           # why it failed (bullet points)
        "suggestions":   [str],           # exactly what to change (bullet points)
        "contact_lab":   str,
        "contact_url":   str,
      }
    """
    mat_cls  = user_input["material_class"]
    operation = user_input["operation"]
    tol_key  = user_input["tolerance"]
    tol_mm   = TOLERANCE_MM[tol_key]
    dx = float(user_input["dim_x"])
    dy = float(user_input["dim_y"])
    dz = float(user_input["dim_z"])

    reasons     = []
    suggestions = []

    # ── Probe 1: Material × Operation compatibility (ignore dims & tol) ────
    mat_op_candidates = [
        m for m in BIDC_MACHINES
        if mat_cls in m["material_classes"] and _op_compatible(m, operation)
    ]
    mat_op_impossible = len(mat_op_candidates) == 0

    # ── Probe 2: Does material have ANY machine at all? ────────────────────
    mat_only = [m for m in BIDC_MACHINES if mat_cls in m["material_classes"]]

    # ── Probe 3: Dimension filter (remove dims, keep mat+op+tol) ──────────
    no_dim_candidates = [
        m for m in BIDC_MACHINES
        if mat_cls in m["material_classes"]
        and _op_compatible(m, operation)
        and _tol_ok(m, tol_mm)
    ]

    # ── Probe 4: Tolerance filter (remove tol, keep mat+op+dims) ──────────
    no_tol_candidates = [
        m for m in BIDC_MACHINES
        if mat_cls in m["material_classes"]
        and _op_compatible(m, operation)
        and _dims_fit(m, dx, dy, dz)
    ]

    # ── Probe 5: Remove both dim and tol (pure mat+op) ────────────────────
    # (same as mat_op_candidates above)

    # ══ REASON A: Material + operation combo doesn't exist at BIDC ════════
    if mat_op_impossible:
        op_label  = _OP_LABELS.get(operation, operation)
        mat_label = _MAT_LABELS.get(mat_cls, mat_cls)
        reasons.append(
            f"BIDC has no equipment that can perform {op_label} on {mat_label}."
        )

        # What operations ARE available for this material?
        available_ops = sorted({
            op for m in mat_only
            for op in (m["best_ops"] or [])
        })
        if available_ops:
            # Filter out ops that are semantically wrong for this material
            _bad_ops_for_mat = {
                "polymer":          {"joining", "forging", "wood_shaping"},
                "metal_ferrous":    {"additive", "wood_shaping", "composite_layup"},
                "metal_nonferrous": {"additive", "wood_shaping", "composite_layup"},
                "composite":        {"joining", "forging", "wood_shaping"},
                "wood":             {"joining", "forging", "composite_layup", "additive"},
                "ceramic":          {"joining", "forging", "additive", "composite_layup", "wood_shaping"},
            }
            blocked = _bad_ops_for_mat.get(mat_cls, set())
            shown_ops = [o for o in available_ops if o not in blocked]
            if not shown_ops:
                shown_ops = available_ops  # fallback: show all if filter removes everything
            op_names = [_OP_LABELS.get(o, o) for o in shown_ops]
            suggestions.append(
                f"For {mat_label}, BIDC can do: {'; '.join(op_names)}. "
                "Consider redesigning the part to use one of these processes."
            )
        else:
            suggestions.append(
                f"BIDC currently has limited capability for {mat_label}. "
                "Contact the front desk to discuss options."
            )

        # Special cases with concrete advice
        if mat_cls in ("metal_ferrous", "metal_nonferrous") and operation == "additive":
            suggestions.append(
                "Metal 3D printing (DMLS/SLM) is not available at BIDC. "
                "Consider switching to a polymer or composite additive process, "
                "or use subtractive machining instead."
            )
        if mat_cls == "polymer" and operation == "joining":
            suggestions.append(
                "Welding is for metals only. For polymers, use adhesive bonding, "
                "press-fits, or mechanical fasteners — no machine reservation needed."
            )
        if mat_cls == "ceramic":
            suggestions.append(
                "Ceramics are very limited at BIDC — only waterjet cutting is possible. "
                "Switch process to flat_cut, or contact the Metal Working Lab for advice."
            )

    # ══ REASON B: Part is too large ═══════════════════════════════════════
    # Only relevant when mat+op is valid but dims fail
    elif len(no_dim_candidates) > 0 and len(no_tol_candidates) == 0:
        # Dims pass but tol fails — handled in REASON C below
        pass

    if not mat_op_impossible:
        # Separate machines by whether they have a real bounded envelope vs. freehand
        # (freehand machines like plasma/oxy have env_x==9999 — they have no table size limit
        #  but also have poor tolerance; don't use them as "size-passing" for the purposes
        #  of dimension diagnostics)
        bounded_candidates = [m for m in mat_op_candidates
                               if not (m["env_x"] == 9999 and m["env_y"] == 9999)]
        freehand_candidates = [m for m in mat_op_candidates
                                if m["env_x"] == 9999 and m["env_y"] == 9999]

        # ── REASON B: Part too large ───────────────────────────────────────
        passing_dims_bounded = [m for m in bounded_candidates if _dims_fit(m, dx, dy, dz)]
        passing_dims_freehand = [m for m in freehand_candidates if _dims_fit(m, dx, dy, dz)]
        passing_dims = passing_dims_bounded + passing_dims_freehand

        dims_are_problem = (not passing_dims_bounded) and bounded_candidates

        if dims_are_problem:
            # Find the largest bounded work envelope
            best_envs = []
            for m in bounded_candidates:
                # Replace sentinel 9999 with readable description
                dims = [d if d < 9000 else None for d in [m["env_x"], m["env_y"], m["env_z"]]]
                finite = sorted([d for d in dims if d is not None], reverse=True)
                best_envs.append((finite, m["name"], m["lab"]))
            best_envs.sort(key=lambda x: x[0][0] if x[0] else 0, reverse=True)

            user_sorted = sorted([dx, dy, dz], reverse=True)
            if best_envs:
                biggest = best_envs[0]
                env = biggest[0]
                reasons.append(
                    f"Your part ({dx:.0f}×{dy:.0f}×{dz:.0f} mm) is too large for every "
                    f"machine at BIDC that does {_OP_LABELS.get(operation, operation)} "
                    f"on {_MAT_LABELS.get(mat_cls, mat_cls)}."
                )
                suggestions.append(
                    f"Largest usable work envelope: {env[0]:.0f}×{env[1]:.0f}×{env[2]:.0f} mm "
                    f"({biggest[1]}, {biggest[2]} Lab). "
                    "Scale the part to fit within these bounds — or break it into sub-parts "
                    "that are welded or bolted together."
                )
                over_axes = [
                    ax for ax, u, e in zip(["length", "width", "height/thickness"],
                                           user_sorted, env) if u > e
                ]
                if over_axes:
                    suggestions.append(
                        f"Oversized dimension(s): {', '.join(over_axes)}. "
                        "Try re-orienting the part on the machine table or redesigning in sections."
                    )

        # ── REASON C: Tolerance too tight ─────────────────────────────────
        # Only fire when the part physically FITS a bounded machine (dims OK)
        # but that machine cannot hit the required tolerance.
        # NEVER include freehand machines (plasma/oxy, env=9999) here — their
        # ±2–5 mm tolerance is irrelevant for machining / precision contexts.
        tol_failures_bounded = []
        bounded_passing_dims = [m for m in passing_dims_bounded]  # already computed
        passing_tol_bounded  = []
        for m in bounded_passing_dims:
            if _tol_ok(m, tol_mm):
                passing_tol_bounded.append(m)
            else:
                tol_failures_bounded.append(m)


        if not dims_are_problem and tol_failures_bounded and not passing_tol_bounded:
            best_machine_tol = min(tol_failures_bounded, key=lambda m: m["min_tol_mm"])
            best_tol         = best_machine_tol["min_tol_mm"]
            current_label    = _TOL_LABELS.get(tol_key, tol_key)
            next_tol         = _TOL_NEXT.get(tol_key)
            reasons.append(
                f"Your part dimensions fit the machine bed, but no machine that accepts "
                f"{_MAT_LABELS.get(mat_cls, mat_cls)} can achieve {current_label} tolerance "
                f"at this size."
            )
            suggestions.append(
                f"Tightest tolerance available for a part this size: "
                f"\u00b1{best_tol:.3f} mm ({best_machine_tol['name']} \u2014 {best_machine_tol['lab']})."
            )
            if next_tol:
                suggestions.append(
                    f"Try changing tolerance from '{tol_key}' \u2192 '{next_tol}' "
                    f"({_TOL_LABELS[next_tol]}) to unlock machines that otherwise fit."
                )

        # ── REASON D: Compound failure (size AND tolerance both wrong) ─────
        # Don't confuse the user with a misleading "best tolerance" from a
        # plasma cutter — just tell them to fix size first, then re-run.
        if dims_are_problem and tol_key != "rough":
            suggestions.append(
                f"Your part is also requesting {_TOL_LABELS.get(tol_key, tol_key)} tolerance. "
                "Fix the size issue first (scale down or split into sections), then re-check tolerance."
            )

    # ── Determine best contact lab ─────────────────────────────────────────
    # Score labs by machines that match BOTH material AND operation.
    lab_op_counts: dict = {}
    for m in BIDC_MACHINES:
        if mat_cls in m["material_classes"] and _op_compatible(m, operation):
            lab_op_counts[m["lab"]] = lab_op_counts.get(m["lab"], 0) + 1

    if lab_op_counts:
        best_lab_key = max(lab_op_counts, key=lab_op_counts.get)
    else:
        lab_mat_counts: dict = {}
        for m in BIDC_MACHINES:
            if mat_cls in m["material_classes"]:
                lab_mat_counts[m["lab"]] = lab_mat_counts.get(m["lab"], 0) + 1
        best_lab_key = (
            max(lab_mat_counts, key=lab_mat_counts.get)
            if lab_mat_counts
            else _MATERIAL_LAB_HINT.get(mat_cls, "Metal Working")
        )

    lab_name, lab_url = _LAB_CONTACTS.get(
        best_lab_key, ("BIDC Front Desk", "https://www.purdue.edu/bidc/contact/")
    )

    # Tailor the contact note to the specific failure reason
    if mat_op_impossible:
        contact_note = (
            f"The {lab_name} peer mentors can review your design and suggest a "
            f"BIDC-compatible approach for {_MAT_LABELS.get(mat_cls, mat_cls)}."
        )
    elif dims_are_problem:
        contact_note = (
            f"The {lab_name} peer mentors can help you break the design into "
            "BIDC-sized sub-parts or point you to the best available machine."
        )
    else:
        contact_note = (
            f"The {lab_name} peer mentors can discuss tolerance and process options "
            "for your design\u2014even if that means recommending an off-campus service."
        )

    suggestions.append(contact_note)

    headline = (
        "No BIDC machine can build this part as specified."
        if not mat_op_impossible else
        f"BIDC cannot perform {_OP_LABELS.get(operation, operation)} on "
        f"{_MAT_LABELS.get(mat_cls, mat_cls)} — process not available."
    )

    # ── Build structured fixes list for frontend "exact changes" panel ──────
    fixes = []

    if not mat_op_impossible:
        # Dimension fixes: per-axis how much to reduce
        if dims_are_problem and best_envs:
            env = best_envs[0][0]  # sorted dims of largest machine
            user_sorted = sorted([dx, dy, dz], reverse=True)
            axis_names  = ["Length", "Width", "Height/Thickness"]
            for ax, u, e in zip(axis_names, user_sorted, env):
                if u > e:
                    fixes.append({
                        "type":        "dimension",
                        "axis":        ax,
                        "current_mm":  round(u, 1),
                        "max_mm":      round(e, 1),
                        "reduce_by":   round(u - e, 1),
                        "machine":     best_envs[0][1],
                        "lab":         best_envs[0][2],
                    })

        # Tolerance fix
        if not dims_are_problem and tol_failures_bounded and not passing_tol_bounded:
            next_tol = _TOL_NEXT.get(tol_key)
            if next_tol:
                fixes.append({
                    "type":          "tolerance",
                    "current":       tol_key,
                    "current_label": _TOL_LABELS.get(tol_key, tol_key),
                    "relax_to":      next_tol,
                    "relax_label":   _TOL_LABELS.get(next_tol, next_tol),
                })
    else:
        # Operation/material incompatibility fix
        available_ops_for_mat = sorted({
            op for m in mat_only for op in (m["best_ops"] or [])
        })
        _bad_ops_for_mat = {
            "polymer":          {"joining", "forging", "wood_shaping"},
            "metal_ferrous":    {"additive", "wood_shaping", "composite_layup"},
            "metal_nonferrous": {"additive", "wood_shaping", "composite_layup"},
            "composite":        {"joining", "forging", "wood_shaping"},
            "wood":             {"joining", "forging", "composite_layup", "additive"},
            "ceramic":          {"joining", "forging", "additive", "composite_layup", "wood_shaping"},
        }
        blocked = _bad_ops_for_mat.get(mat_cls, set())
        available_ops_for_mat = [o for o in available_ops_for_mat if o not in blocked]
        fixes.append({
            "type":              "operation",
            "current_operation": operation,
            "current_label":     _OP_LABELS.get(operation, operation),
            "available":         [{"op": o, "label": _OP_LABELS.get(o, o)} for o in available_ops_for_mat],
        })

    return {
        "headline":    headline,
        "reasons":     reasons,
        "suggestions": suggestions,
        "contact_lab": lab_name,
        "contact_url": lab_url,
        "fixes":       fixes,
    }


# ══════════════════════════════════════════════════════════════════════════
#  SPECIALTY LABS  (fast-path for non-standard fabrication needs)
# ══════════════════════════════════════════════════════════════════════════
SPECIALTY_LABS = {
    "electronics_pcb": {
        "name": "Electronics Lab — PCB & Circuit Fabrication",
        "icon": "🔌",
        "lab": "Electronics Lab",
        "lab_url": "https://www.purdue.edu/bidc/resources/electronics/",
        "description": (
            "BIDC has a dedicated Electronics Lab with everything needed to design, mill, "
            "solder, and test a printed circuit board from start to finish. The Accurate A636 "
            "PCB mill handles single and double-sided boards directly from Gerber files — no "
            "chemical etching required. A reflow oven, hot-air rework station, and full bench "
            "test equipment round out the lab."
        ),
        "equipment": [
            "Accurate A636 PCB Mill — 100,000 RPM, single and double-sided boards, Gerber files",
            "KSGER T12 Soldering Station — 75W cartridge-style iron (120W peak)",
            "Quick 957DW+ Hot Air Rework Station — 580W, adjustable airflow and temperature",
            "Tenma 21-10130 SMD Rework Station — 50W iron + 800W hot air combo",
            "Reflow oven for SMD paste soldering",
            "Oscilloscopes, signal generators, bench power supplies, multimeters",
            "Full range of consumables — solder, flux, solder wick, PCB blanks",
        ],
        "tip": (
            "Contact the Electronics Lab peer mentors before your first visit — they will "
            "walk you through the PCB mill workflow from Gerber export to finished board. "
            "For complex multi-layer boards, an external PCB fab service (JLCPCB, PCBWay) "
            "is recommended; BIDC handles 1-2 layer prototypes on-site."
        ),
    },
    "fabric_textile": {
        "name": "Fabrics Lab — Sewn & Soft Components",
        "icon": "🧵",
        "lab": "Fabrics Lab",
        "lab_url": "https://www.purdue.edu/bidc/capabilities/fabrics/",
        "description": (
            "BIDC has a dedicated Fabrics Lab with industrial sewing machines for garments, "
            "soft robotics, wearables, team apparel, and upholstery. The Juki HZL DX7 handles "
            "precision stitching with 287 stitch patterns; the Singer Heavy Duty 4452 powers "
            "through denim, canvas, and heavy fabric. Note: leather and canvas are NOT allowed "
            "on the Juki — use the Singer for heavy materials. The Trotec laser cutter in "
            "Printing & Prototyping can also cut flat fabric, felt, and cotton shapes."
        ),
        "equipment": [
            "Juki HZL DX7 — 1050 SPM, 287 stitches, free-motion quilting, max stitch 5mm | NOTE: no leather or canvas",
            "Singer Heavy Duty 4452 — 110 stitches, rated for denim and canvas",
            "Trotec Speedy 400 Flexx (P&P Lab) — laser-cuts flat fabric, felt, cotton, leather (39×24 in bed)",
            "Irons, pressing tools, seam rippers, and basic sewing notions",
            "Peer mentors available for embroidery and sewing guidance",
        ],
        "tip": (
            "Bring your pattern files and pre-cut or roll fabric. For laser-cut fabric pieces, "
            "book a session in Printing & Prototyping with a DXF or SVG pattern file. "
            "No PVC or synthetic rubber in the laser cutter. Contact the Fabrics Lab for "
            "embroidery capabilities and current machine availability."
        ),
    },
    "casting_molding": {
        "name": "Casting, Molding & Wax Patterns",
        "icon": "🫙",
        "lab": "Hot Works / Printing & Prototyping Lab",
        "lab_url": "https://www.purdue.edu/bidc/resources/printing-and-prototyping/",
        "description": (
            "BIDC supports two casting workflows. For investment casting or urethane casting: "
            "print a master pattern in Castable Wax resin on the Formlabs Form 3B+, then pour "
            "silicone to make a mold or send the wax pattern to an external metal casting service. "
            "For small metal casting (pewter, bronze, low-melting alloys): Hot Works has a "
            "casting station with centrifugal and gravity casting — contact the lab for available "
            "metals and safety orientation requirements."
        ),
        "equipment": [
            "Formlabs Form 3B+ — Castable Wax resin for investment casting masters (145×145×185 mm)",
            "Hot Works casting station — centrifugal and gravity casting, low-melting alloys",
            "Silicone mold making + urethane casting (contact lab for resin materials)",
            "Composites Lab — large fiberglass or epoxy tooling molds via wet layup",
        ],
        "tip": (
            "For metal parts via casting: print your pattern in Castable Wax on the Form 3B+, "
            "make a silicone or plaster mold, then either cast on-site in Hot Works or send "
            "to an external casting house. Book a Hot Works consult before your first pour."
        ),
    },
    "jewelry_small_metal": {
        "name": "Jewelry & Small Metal Fabrication",
        "icon": "💍",
        "lab": "Hot Works Lab",
        "lab_url": "https://www.purdue.edu/bidc/resources/hot-works/",
        "description": (
            "The Hot Works lab includes a fully equipped jewelry-making workbench alongside its "
            "welding and cutting stations. Capabilities include ring forming, stone setting, "
            "soldering, metal forming, and small metal casting. Peer mentors can guide you "
            "through the process — from designing your piece to the finished product."
        ),
        "equipment": [
            "Jewelry workbench — ring mandrel, bench pin, flex shaft, metal shears",
            "Tools for stone setting (including diamonds), ring sizing, and forming",
            "Oxy-acetylene torch (Harris Model 85) — jewelry soldering and brazing",
            "Small metal casting station — centrifugal and gravity casting",
            "Lincoln TIG 375 and Power MIG 210 MP — for larger metal assemblies",
        ],
        "tip": (
            "Book a Hot Works consult to discuss your jewelry project with a peer mentor. "
            "BIDC provides base metal stock; precious metals (gold, silver) must be brought "
            "by the student. Safety orientation is required before using any Hot Works equipment."
        ),
    },
}


# ══════════════════════════════════════════════════════════════════════════
#  OPERATION CLASSIFIER  (ML: purpose + context → predicted operation)
# ══════════════════════════════════════════════════════════════════════════
OPERATION_PURPOSE_VALUES  = ["structural_frame","mechanism","enclosure",
                              "prototype_model","art_decor","tool_jig","blade_cutting"]
OPERATION_PRIORITY_VALUES = ["precision_fit","strength","surface_finish",
                              "flexibility","lightweight","heat_resistance","cost"]
OPERATION_STAGE_VALUES    = ["concept","prototype","final"]
OPERATION_LABELS          = ["subtractive","additive","flat_cut",
                              "joining","composite_layup","forging","wood_shaping"]


def _op_weights(purpose: str, priority: str, stage: str,
                material_class: str, shape: str, rng) -> dict:
    """Return probabilistic operation weights given feature combination + noise."""
    noise = lambda scale=1.0: max(0.0, float(rng.normal(scale, scale * 0.15)))

    # ── Hard material constraints ────────────────────────────────────────
    if material_class == "wood":
        return {
            "subtractive": 0, "additive": 0, "joining": 0,
            "composite_layup": 0, "forging": 0,
            "flat_cut":    noise(5) if shape == "flat_profile" else noise(2),
            "wood_shaping": noise(10),
        }

    if material_class == "composite":
        return {
            "subtractive": 0, "joining": 0, "forging": 0, "wood_shaping": 0,
            "flat_cut":         noise(1),
            "composite_layup":  noise(10),
            "additive": noise(4) if purpose in ("prototype_model","enclosure","art_decor") else noise(1),
        }

    if material_class == "ceramic":
        return {
            "additive": 0, "joining": 0, "forging": 0, "wood_shaping": 0,
            "composite_layup": 0,
            "flat_cut":    noise(5),
            "subtractive": noise(2),
        }

    # Metals: no additive / wood / composite operations at BIDC
    if material_class in ("metal_ferrous", "metal_nonferrous"):
        w = {op: noise(1) for op in OPERATION_LABELS}
        w["additive"]       = 0
        w["wood_shaping"]   = 0
        w["composite_layup"]= 0

    # Polymers: no joining, forging, wood, composite
    elif material_class == "polymer":
        w = {op: noise(1) for op in OPERATION_LABELS}
        w["joining"]        = 0
        w["forging"]        = 0
        w["wood_shaping"]   = 0
        w["composite_layup"]= 0
    else:
        w = {op: noise(1) for op in OPERATION_LABELS}

    # ── Purpose contributions ────────────────────────────────────────────
    purpose_bonus = {
        "structural_frame": {
            "metal_ferrous":    {"joining":8,"subtractive":5,"flat_cut":4},
            "metal_nonferrous": {"subtractive":7,"joining":5,"flat_cut":4},
            "polymer":          {"additive":6},
        },
        "mechanism": {
            "metal_ferrous":    {"subtractive":10,"joining":2},
            "metal_nonferrous": {"subtractive":10,"joining":2},
            "polymer":          {"additive":8,"subtractive":3},
        },
        "enclosure": {
            "metal_ferrous":    {"subtractive":5,"flat_cut":5,"joining":3},
            "metal_nonferrous": {"subtractive":5,"flat_cut":5},
            "polymer":          {"additive":10},
        },
        "prototype_model": {
            "metal_ferrous":    {"subtractive":6,"flat_cut":4},
            "metal_nonferrous": {"subtractive":6,"flat_cut":4},
            "polymer":          {"additive":12},
        },
        "art_decor": {
            "metal_ferrous":    {"flat_cut":8,"subtractive":4},
            "metal_nonferrous": {"flat_cut":8,"subtractive":4},
            "polymer":          {"additive":8,"flat_cut":5},
        },
        "tool_jig": {
            "metal_ferrous":    {"subtractive":10,"flat_cut":3},
            "metal_nonferrous": {"subtractive":10,"flat_cut":3},
            "polymer":          {"additive":7,"subtractive":4},
        },
        "blade_cutting": {
            "metal_ferrous":    {"forging":8,"subtractive":6},
            "metal_nonferrous": {"subtractive":8,"flat_cut":3},
            "polymer":          {"additive":5},
        },
    }
    for op, bonus in purpose_bonus.get(purpose, {}).get(material_class, {}).items():
        w[op] = w.get(op, 0) + noise(bonus)

    # ── Priority contributions ───────────────────────────────────────────
    if priority == "precision_fit":
        w["subtractive"] = w.get("subtractive", 0) + 5
        w["forging"]     = max(0, w.get("forging", 0) - 3)
    elif priority == "surface_finish" and material_class == "polymer":
        w["additive"]    = w.get("additive", 0) + 5
    elif priority == "cost" and material_class == "polymer":
        w["additive"]    = w.get("additive", 0) + 4
    elif priority == "cost" and material_class in ("metal_ferrous","metal_nonferrous"):
        w["flat_cut"]    = w.get("flat_cut", 0) + 3
    elif priority in ("strength","heat_resistance") and material_class in ("metal_ferrous","metal_nonferrous"):
        w["subtractive"] = w.get("subtractive", 0) + 4
        w["joining"]     = w.get("joining", 0) + 2
    elif priority == "lightweight" and material_class == "composite":
        w["composite_layup"] = w.get("composite_layup", 0) + 6

    # ── Shape contributions ──────────────────────────────────────────────
    if shape == "flat_profile":
        w["flat_cut"] = w.get("flat_cut", 0) + 6
    elif shape == "cylindrical" and material_class in ("metal_ferrous","metal_nonferrous"):
        w["subtractive"] = w.get("subtractive", 0) + 8
    elif shape == "complex_3d" and material_class == "polymer":
        w["additive"]    = w.get("additive", 0) + 6
    elif shape in ("prismatic_3d","complex_3d") and material_class in ("metal_ferrous","metal_nonferrous"):
        w["subtractive"] = w.get("subtractive", 0) + 5

    # ── Stage contributions ──────────────────────────────────────────────
    if stage == "concept" and material_class == "polymer":
        w["additive"] = w.get("additive", 0) + 5
    elif stage == "final" and material_class in ("metal_ferrous","metal_nonferrous"):
        w["subtractive"] = w.get("subtractive", 0) + 3

    return {k: max(0.01, v) for k, v in w.items()}


def generate_operation_training_data(n_samples: int = 800, seed: int = 42):
    """Generate physics-grounded synthetic training data for operation classifier."""
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n_samples):
        purpose  = rng.choice(OPERATION_PURPOSE_VALUES)
        priority = rng.choice(OPERATION_PRIORITY_VALUES)
        stage    = rng.choice(OPERATION_STAGE_VALUES)
        mat_cls  = rng.choice(["metal_ferrous","metal_nonferrous","polymer",
                                "wood","composite","ceramic"])
        shape    = rng.choice(["flat_profile","prismatic_3d","cylindrical","complex_3d"])
        max_dim  = float(rng.uniform(10, 1200))
        wts  = _op_weights(purpose, priority, stage, mat_cls, shape, rng)
        ops  = list(wts.keys())
        vals = np.array([wts[o] for o in ops], dtype=float)
        vals = np.maximum(vals, 0.0)
        vals = vals / vals.sum()
        operation = str(rng.choice(ops, p=vals))
        rows.append({"purpose": purpose, "priority": priority, "stage": stage,
                     "material_class": mat_cls, "shape": shape,
                     "max_dim_mm": round(max_dim, 1), "operation": operation})
    return pd.DataFrame(rows)


def train_operation_classifier(df):
    """Train a Random Forest classifier: purpose context → manufacturing operation."""
    import pandas as pd
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import LabelEncoder
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score

    cat_cols = ["purpose", "priority", "stage", "material_class", "shape"]
    encoders: dict = {}
    Xd: dict = {}

    for col in cat_cols:
        le = LabelEncoder()
        Xd[col] = le.fit_transform(df[col])
        encoders[col] = le

    Xd["max_dim_mm"] = df["max_dim_mm"].values / 1200.0
    X = pd.DataFrame(Xd)

    le_op = LabelEncoder()
    y = le_op.fit_transform(df["operation"])
    encoders["operation"] = le_op

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42)
    model = RandomForestClassifier(n_estimators=300, max_depth=10,
                                   min_samples_leaf=2, random_state=42)
    model.fit(X_tr, y_tr)

    acc = accuracy_score(y_te, model.predict(X_te))
    print(f"[Operation Classifier] Accuracy: {acc:.3f}  ({len(df)} training rows  "
          f"| {df['operation'].nunique()} operation classes)")
    return model, encoders


def predict_operation(model, encoders: dict, features: dict) -> dict:
    """
    Given purpose-driven user answers, predict the manufacturing operation.

    features keys: purpose, priority, stage, material_class, shape, max_dim_mm
    Returns: { operation, confidence, probabilities:{op: float} }
    """
    import pandas as pd
    cat_cols = ["purpose", "priority", "stage", "material_class", "shape"]
    row: dict = {}
    for col in cat_cols:
        le  = encoders[col]
        val = features.get(col, le.classes_[0])
        row[col] = int(le.transform([val])[0]) if val in le.classes_ else 0
    row["max_dim_mm"] = float(features.get("max_dim_mm", 200)) / 1200.0

    X = pd.DataFrame([row])
    proba = model.predict_proba(X)[0]
    le_op = encoders["operation"]
    prob_dict = {str(le_op.inverse_transform([i])[0]): round(float(p), 4)
                 for i, p in enumerate(proba)}
    top_op    = max(prob_dict, key=prob_dict.get)
    return {"operation": top_op, "confidence": prob_dict[top_op],
            "probabilities": prob_dict}



# ══════════════════════════════════════════════════════════════════════════
#  BOOKING-DRIVEN WEIGHT ADJUSTMENT  (item #8)
# ══════════════════════════════════════════════════════════════════════════
def adjust_weights_from_bookings(bookings_path: str) -> None:
    """
    Read data/bookings.csv (written every time a user clicks "Visit Lab")
    and boost score_weights for machines that have been chosen by real users.
    Bonus = min(sqrt(count) * 3, 15) per (machine, weight_key) pair so that
    popular machines rise in ranking without runaway amplification.

    Called once at startup — mutates BIDC_MACHINES score_weights in-place.
    """
    import os, csv, math
    from collections import Counter

    if not os.path.exists(bookings_path):
        return

    counts: Counter = Counter()   # (machine_id, weight_key) -> booking count

    try:
        with open(bookings_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                mid   = (row.get("machine_id")   or "").strip()
                mat   = (row.get("material_class") or "").strip()
                op    = (row.get("operation")     or "").strip()
                shape = (row.get("shape")         or "").strip()
                if not mid:
                    continue
                if op:    counts[(mid, f"op_{op}")]       += 1
                if shape: counts[(mid, f"shape_{shape}")] += 1
                if mat:   counts[(mid, f"mat_{mat}")]     += 1
    except Exception as exc:
        print(f"[Bookings] Could not read {bookings_path}: {exc}")
        return

    if not counts:
        return

    machine_map = {m["id"]: m for m in BIDC_MACHINES}
    adjusted = 0
    for (mid, wkey), cnt in counts.items():
        m = machine_map.get(mid)
        if m and wkey in m["score_weights"]:
            bonus = min(int(math.sqrt(cnt) * 3), 15)
            m["score_weights"][wkey] += bonus
            adjusted += 1

    total_events = sum(counts.values())
    print(f"[Bookings] {total_events} booking events → {adjusted} weight boosts applied.")
