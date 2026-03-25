import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score

QUESTIONS = [
    (
        "simple_machine_type",
        "1. What type of simple machine / component best describes this part?",
        [
            "lever", "pulley", "wheel", "inclined_plane", "wedge",
            "screw", "axle", "gear", "cam", "bearing",
            "bracket", "housing", "shaft", "spring", "structural"
        ],
    ),
    (
        "load_type",
        "2. What kind of load will this part experience?",
        ["static", "dynamic", "impact"],
    ),
    (
        "environment",
        "3. What is the operating environment?",
        ["indoor", "outdoor", "corrosive"],
    ),
    (
        "weight_sensitivity",
        "4. How weight-sensitive is this application?",
        ["low", "medium", "high"],       # low = heavy machinery fine, high = aerospace
    ),
    (
        "lifespan_cycles",
        "5. What is the expected service life / number of load cycles?",
        ["50000", "100000", "200000", "500000", "1000000", "2000000", "5000000"],
    ),
    (
        "cost_tier",
        "6. What is the cost priority for this part?",
        ["low", "medium", "high"],       # low = minimize cost, high = performance > cost
    ),
    (
        "part_complexity",
        "7. How geometrically complex is this part?",
        ["simple", "moderate", "complex"],
    ),
]


def _build_encoders():
    encoders = {}
    for key, _, options in QUESTIONS:
        le = LabelEncoder()
        if key == "lifespan_cycles":
            le.fit([int(o) for o in options])
        else:
            le.fit(options)
        encoders[key] = le
    return encoders

ENCODERS = _build_encoders()


def _encode_row(row: dict) -> list:
    vec = []
    for key, _, _ in QUESTIONS:
        val = row[key]
        if key == "lifespan_cycles":
            val = int(val)
        vec.append(ENCODERS[key].transform([val])[0])
    return vec


def load_needs_data(path: str = "data/needs_train.csv") -> pd.DataFrame:
    df = pd.read_csv(path)
    required = [
        "simple_machine_type", "load_type", "environment",
        "weight_sensitivity", "lifespan_cycles", "cost_tier",
        "part_complexity", "min_yield_strength_MPa", "max_density_g_cm3"
    ]
    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing column '{col}' in needs_train.csv.")
    return df.copy()


def train_needs_models(df: pd.DataFrame):
    X = pd.DataFrame([_encode_row(row) for _, row in df.iterrows()],
                     columns=[q[0] for q in QUESTIONS])
    y_strength = df["min_yield_strength_MPa"].astype(float)
    y_density  = df["max_density_g_cm3"].astype(float)

    X_tr, X_te, ys_tr, ys_te = train_test_split(X, y_strength, test_size=0.2, random_state=42)
    _,    _,    yd_tr, yd_te = train_test_split(X, y_density,  test_size=0.2, random_state=42)

    strength_model = GradientBoostingRegressor(n_estimators=200, max_depth=4, random_state=42)
    density_model  = GradientBoostingRegressor(n_estimators=200, max_depth=4, random_state=42)

    strength_model.fit(X_tr, ys_tr)
    density_model.fit(X_tr, yd_tr)

    # Evaluation metrics
    s_preds = strength_model.predict(X_te)
    d_preds = density_model.predict(X_te)

    metrics = {
        "strength_r2":  round(r2_score(ys_te, s_preds), 3),
        "strength_mae": round(mean_absolute_error(ys_te, s_preds), 2),
        "density_r2":   round(r2_score(yd_te, d_preds), 3),
        "density_mae":  round(mean_absolute_error(yd_te, d_preds), 3),
    }

    print("\n[Needs ML Layer] Models trained:")
    print(f"  Strength model — R²: {metrics['strength_r2']} (Higher=Better), "
          f"MAE: {metrics['strength_mae']} MPa (Lower=Better)")
    print(f"  Density  model — R²: {metrics['density_r2']} (Higher=Better), "
          f"MAE: {metrics['density_mae']} g/cm³ (Lower=Better)")

    return strength_model, density_model, metrics


def predict_constraints(strength_model, density_model, answers: dict) -> dict:
    vec = _encode_row(answers)
    X = pd.DataFrame([vec], columns=[q[0] for q in QUESTIONS])

    raw_strength = float(strength_model.predict(X)[0])
    raw_density  = float(density_model.predict(X)[0])

    min_strength = round(raw_strength * 1.10, 1)
    max_density  = round(raw_density  * 0.95, 2)

    min_strength = max(min_strength, 5.0)
    max_density  = max(max_density,  0.5)

    print(f"\nPredicted constraints from your answers:")
    print(f"  Minimum yield strength : {min_strength} MPa")
    print(f"  Maximum density        : {max_density} g/cm³")

    return min_strength, max_density