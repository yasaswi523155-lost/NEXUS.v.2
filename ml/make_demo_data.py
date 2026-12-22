"""DEMONSTRATION DATA generator.
Every row is INVENTED by random numbers using effects I chose myself.
It is NOT real accident data. Use it only to test the website.
Run:  python -m ml.make_demo_data
"""
import numpy as np, pandas as pd
from pathlib import Path
from ml.features import CATEGORICAL, SPEED_LIMITS

def main(n=6000, seed=42):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.choice(v, n, p=None) for c, v in CATEGORICAL.items()})
    df["speed_limit"] = rng.choice(SPEED_LIMITS, n, p=[.05, .35, .1, .1, .25, .15])
    df["hour"] = rng.integers(0, 24, n)
    # invented effects (log-odds) so the demo model has something to learn
    z = -1.6 + 0.03 * (df.speed_limit - 30)
    z += df.light.map({"Daylight": 0, "Darkness - lit": .4, "Darkness - unlit": .9})
    z += df.weather.map({"Fine": 0, "Rain": .1, "Snow": .2, "Fog": .3, "High winds": .15})
    z += df.vehicle_type.map({"Car": 0, "Motorcycle": 1.0, "Bicycle": .5, "Van": 0.05, "Bus": .1, "Heavy goods vehicle": .4})
    z += (df.area_type == "Rural") * .5 + (df.hour.isin([0, 1, 2, 3, 4, 22, 23])) * .4
    p = 1 / (1 + np.exp(-z))
    df["severe"] = (rng.random(n) < p).astype(int)
    centres = np.array([[51.50, -0.12], [53.48, -2.24], [52.48, -1.90], [55.95, -3.19], [51.45, -2.59]])
    idx = rng.integers(0, len(centres), n)
    df["latitude"] = centres[idx, 0] + rng.normal(0, .05, n)
    df["longitude"] = centres[idx, 1] + rng.normal(0, .05, n)
    out = Path(__file__).parent / "data" / "demo_accidents.csv"
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False)
    print(f"DEMONSTRATION DATA written to {out} ({len(df)} invented rows)")

if __name__ == "__main__":
    main()
