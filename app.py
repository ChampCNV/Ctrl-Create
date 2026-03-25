import os, copy, csv, pickle, hashlib
from datetime import datetime, timezone

from flask import Flask, render_template, request, jsonify

from needs_module    import load_needs_data, train_needs_models, predict_constraints
from material_module import load_material_data, train_material_model, predict_materials
from process_module  import (match_bidc_machine, classify_material_class,
                              generate_operation_training_data, train_operation_classifier,
                              predict_operation, SPECIALTY_LABS, diagnose_no_match,
                              adjust_weights_from_bookings)
from cost_module     import calculate_mass_kg

app = Flask(__name__)
os.makedirs("data",        exist_ok=True)
os.makedirs("model_cache", exist_ok=True)


# ── Model pickle cache helpers  (#13) ────────────────────────────────────

def _file_hash(path: str) -> str:
    """First 12 hex chars of MD5 of file content — used as cache key."""
    try:
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()[:12]
    except FileNotFoundError:
        return "missing"


def _load_pkl(path: str):
    """Return unpickled object or None on any error."""
    try:
        with open(path, "rb") as f:
            return pickle.load(f)
    except Exception:
        return None


def _save_pkl(path: str, obj) -> None:
    try:
        with open(path, "wb") as f:
            pickle.dump(obj, f)
    except Exception as exc:
        print(f"[Cache] Could not write {path}: {exc}")


# ── Startup: train or load from cache ────────────────────────────────────

print("Ctrl+Create — loading models…")

# Needs models (GradientBoosting)
_needs_hash  = _file_hash("data/needs_train.csv")
_needs_cache = f"model_cache/needs_{_needs_hash}.pkl"
_cached = _load_pkl(_needs_cache)
if _cached:
    _sm, _dm = _cached
    print("  ✓ Needs models  (from cache)")
else:
    _needs_df    = load_needs_data("data/needs_train.csv")
    _sm, _dm, _  = train_needs_models(_needs_df)
    _save_pkl(_needs_cache, (_sm, _dm))
    print("  ✓ Needs models  (trained + cached)")

# Material model (DecisionTree) + DataFrame
_mat_hash  = _file_hash("data/materials.csv")
_mat_cache = f"model_cache/material_{_mat_hash}.pkl"
_cached = _load_pkl(_mat_cache)
if _cached:
    _mm, _mat_df = _cached
    print("  ✓ Material model  (from cache)")
else:
    _mat_df = load_material_data("data/materials.csv")
    _mm     = train_material_model(_mat_df)
    _save_pkl(_mat_cache, (_mm, _mat_df))
    print("  ✓ Material model  (trained + cached)")

# Operation classifier (RandomForest, fixed seed — no CSV dependency)
_op_cache = "model_cache/op_classifier_v1.pkl"
_cached   = _load_pkl(_op_cache)
if _cached:
    _op_model, _op_encoders = _cached
    print("  ✓ Operation classifier  (from cache)")
else:
    _op_df = generate_operation_training_data(800)
    _op_model, _op_encoders = train_operation_classifier(_op_df)
    _save_pkl(_op_cache, (_op_model, _op_encoders))
    print("  ✓ Operation classifier  (trained + cached)")

# Booking-driven weight adjustments (#8)
adjust_weights_from_bookings("data/bookings.csv")

print("Models ready.\n")


# ── Validation helpers  (#12) ─────────────────────────────────────────────

def _coerce_bool(v):
    if isinstance(v, bool): return v
    if isinstance(v, str):  return v.lower() in ("true", "1", "yes")
    return bool(v)

def _pos_float(v):
    f = float(v)
    if f <= 0:
        raise ValueError("must be > 0")
    return f

def _pos_int(v):
    i = int(v)
    if i < 1:
        raise ValueError("must be >= 1")
    return i

def _validate(body, schema: dict):
    """
    schema: { field: (coerce_fn, required) }
    Returns (values_dict, error_list).
    Stops collecting after 3 errors to keep messages readable.
    """
    if not isinstance(body, dict):
        return {}, ["Request body must be a JSON object"]
    errors, values = [], {}
    for field, (coerce, required) in schema.items():
        raw = body.get(field)
        if raw is None:
            if required:
                errors.append(f"Missing required field: '{field}'")
                if len(errors) >= 3:
                    break
        else:
            try:
                values[field] = coerce(raw)
            except (ValueError, TypeError):
                errors.append(f"Invalid value for '{field}'")
                if len(errors) >= 3:
                    break
    return values, errors


_PREDICT_SCHEMA = {
    "simple_machine_type": (str,       True),
    "load_type":           (str,       True),
    "environment":         (str,       True),
    "weight_sensitivity":  (str,       True),
    "lifespan_cycles":     (float,     True),
    "cost_tier":           (str,       True),
    "part_complexity":     (str,       True),
    "max_cost":            (_pos_float, True),
}

_SPECIALTY_SCHEMA = {
    "path": (str, True),
}

_MATCH_SCHEMA = {
    "purpose":        (str,        True),
    "priority":       (str,        True),
    "stage":          (str,        True),
    "shape":          (str,        True),
    "tolerance":      (str,        True),
    "dim_x":          (_pos_float, True),
    "dim_y":          (_pos_float, True),
    "dim_z":          (_pos_float, True),
    "quantity":       (_pos_int,   True),
    "material_class": (str,        False),
    "needs_joining":  (_coerce_bool, False),
}


# ── Flask routes ──────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/predict", methods=["POST"])
def api_predict():
    """Step 01 → 02: Run needs ML, return constraints + top-3 materials."""
    try:
        body = request.get_json(silent=True) or {}
        _, errors = _validate(body, _PREDICT_SCHEMA)
        if errors:
            return jsonify({"error": errors[0]}), 400

        answers  = {k: v for k, v in body.items() if k != "max_cost"}
        max_cost = float(body["max_cost"])

        min_strength, max_density = predict_constraints(_sm, _dm, answers)
        constraints = {
            "target_strength": round(min_strength, 1),
            "max_density":     round(max_density, 2),
            "max_cost":        max_cost,
        }
        mat_preds = predict_materials(_mm, _mat_df, copy.deepcopy(constraints))
        if mat_preds.empty:
            return jsonify({"error": "No materials found — try adjusting your constraints."})

        rows = mat_preds.head(3).to_dict(orient="records")
        for row in rows:
            row["mat_class"] = classify_material_class(row["name"], row["density_g_cm3"])

        return jsonify({"constraints": constraints, "materials": rows})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/specialty", methods=["POST"])
def api_specialty():
    """Specialty bypass: return lab info for PCB, fabrics, casting, jewelry."""
    try:
        body = request.get_json(silent=True) or {}
        _, errors = _validate(body, _SPECIALTY_SCHEMA)
        if errors:
            return jsonify({"error": errors[0]}), 400

        path = str(body.get("path", ""))
        lab  = SPECIALTY_LABS.get(path)
        if not lab:
            return jsonify({"error": f"Unknown specialty path: '{path}'"}), 400
        return jsonify(lab)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/machine-match", methods=["POST"])
def api_machine_match():
    """Step 03 → 04: ML-infer operation, match BIDC machines."""
    try:
        body = request.get_json(silent=True) or {}
        validated, errors = _validate(body, _MATCH_SCHEMA)
        if errors:
            return jsonify({"error": errors[0]}), 400

        mat     = body.get("material") or {}
        mat_cls = str(body.get("material_class", "metal_nonferrous"))
        shape   = validated.get("shape", "prismatic_3d")
        max_dim = max(validated["dim_x"], validated["dim_y"], validated["dim_z"])

        op_result = predict_operation(_op_model, _op_encoders, {
            "purpose":        str(body.get("purpose",  "structural_frame")),
            "priority":       str(body.get("priority", "strength")),
            "stage":          str(body.get("stage",    "prototype")),
            "material_class": mat_cls,
            "shape":          shape,
            "max_dim_mm":     max_dim,
        })
        inferred_op   = op_result["operation"]
        inferred_conf = op_result["confidence"]

        if validated.get("needs_joining") and mat_cls in ("metal_ferrous", "metal_nonferrous"):
            inferred_op   = "joining"
            inferred_conf = 1.0

        user_input = {
            "material_class": mat_cls,
            "operation":      inferred_op,
            "shape":          shape,
            "dim_x":          validated["dim_x"],
            "dim_y":          validated["dim_y"],
            "dim_z":          validated["dim_z"],
            "tolerance":      validated.get("tolerance", "standard"),
            "needs_joining":  bool(validated.get("needs_joining", False)),
        }

        results = match_bidc_machine(user_input)

        if not results:
            diag = diagnose_no_match(user_input)
            return jsonify({
                "no_match":    True,
                "headline":    diag["headline"],
                "reasons":     diag["reasons"],
                "suggestions": diag["suggestions"],
                "contact_lab": diag["contact_lab"],
                "contact_url": diag["contact_url"],
                "fixes":       diag.get("fixes", []),
            })

        top         = results[0]
        top_machine = top["machine"]

        all_matches = [
            {
                "name":      m["machine"]["name"],
                "full_name": m["machine"]["full_name"],
                "lab":       m["machine"]["lab"],
                "lab_url":   m["machine"]["lab_url"],
                "lab_icon":  m["machine"]["lab_icon"],
                "process":   m["machine"]["process"],
                "score":     m["score"],
            }
            for m in results
        ]

        cost = None
        if mat:
            try:
                density     = float(mat.get("density_g_cm3", 2.7))
                cost_per_kg = float(mat.get("cost_usd_per_kg", 5.0))
                vol_mm3     = user_input["dim_x"] * user_input["dim_y"] * user_input["dim_z"]
                fill        = 0.45 if shape == "complex_3d" else 0.60
                vol_cm3     = vol_mm3 / 1000.0 * fill
                mass_kg     = calculate_mass_kg(vol_cm3, density)
                mat_cost    = cost_per_kg * mass_kg
                qty         = validated["quantity"]
                cost = {
                    "mass_kg":                round(mass_kg, 4),
                    "material_cost_per_part":  round(mat_cost, 2),
                    "total_material_cost":     round(mat_cost * qty, 2),
                }
            except Exception:
                cost = None

        return jsonify({
            "top_machine":         top_machine,
            "top_reasons":         top["reasons"],
            "all_matches":         all_matches,
            "cost":                cost,
            "inferred_operation":  inferred_op,
            "inferred_confidence": round(inferred_conf, 3),
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    """#2 — Append a thumbs-up/down rating + optional note to data/feedback.csv."""
    try:
        body   = request.get_json(silent=True) or {}
        rating = str(body.get("rating", ""))[:20]
        if rating not in ("positive", "negative"):
            return jsonify({"error": "rating must be 'positive' or 'negative'"}), 400

        note     = str(body.get("note",          ""))[:400]
        mat      = str(body.get("material_name", ""))[:80]
        machine  = str(body.get("machine_name",  ""))[:80]
        op       = str(body.get("operation",     ""))[:40]
        ts       = datetime.now(timezone.utc).isoformat()

        fb_path     = "data/feedback.csv"
        write_header = not os.path.exists(fb_path)
        with open(fb_path, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if write_header:
                w.writerow(["timestamp", "rating", "material", "machine", "operation", "note"])
            w.writerow([ts, rating, mat, machine, op, note])

        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/log-booking", methods=["POST"])
def api_log_booking():
    """#8 — Log a lab visit click to data/bookings.csv."""
    try:
        body = request.get_json(silent=True) or {}
        ts   = datetime.now(timezone.utc).isoformat()

        bk_path     = "data/bookings.csv"
        write_header = not os.path.exists(bk_path)
        with open(bk_path, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if write_header:
                w.writerow(["timestamp", "machine_id", "machine_name",
                             "lab", "material_class", "operation", "shape"])
            w.writerow([
                ts,
                str(body.get("machine_id",    ""))[:40],
                str(body.get("machine_name",  ""))[:80],
                str(body.get("lab",           ""))[:40],
                str(body.get("material_class",""))[:30],
                str(body.get("operation",     ""))[:30],
                str(body.get("shape",         ""))[:30],
            ])

        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("====== Ctrl+Create  —  Bechtel Innovation Design Center ======")
    print("Open:  http://127.0.0.1:5000\n")
    app.run(debug=False, port=5000)
