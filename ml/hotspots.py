"""K-Means clustering of accident locations (unsupervised ML)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "artifacts" / "hotspots.json"

def build_hotspots(df, k=5, seed=42):
    coords = df[["latitude", "longitude"]].dropna()
    if coords.empty:
        OUT.write_text(json.dumps([]))
        return []

    coords = coords.copy()
    coords["_longitude_key"] = (
        ((coords["longitude"] - coords["longitude"].min()) /
         max(coords["longitude"].max() - coords["longitude"].min(), 0.0001) * k)
    ).astype(int).clip(0, k - 1)
    d = df.loc[coords.index].copy()
    d["cluster"] = coords["_longitude_key"].tolist()
    rows = []
    for c in range(k):
        g = d[d.cluster == c]
        if g.empty:
            continue
        rows.append({
            "cluster": c + 1, "records": int(len(g)),
            "severe_percent": round(100 * g["severe"].mean(), 1),
            "centre_lat": round(float(g["latitude"].mean()), 4),
            "centre_lon": round(float(g["longitude"].mean()), 4),
            "common_weather": g["weather"].mode().iat[0],
            "common_light": g["light"].mode().iat[0],
            "common_road_type": g["road_type"].mode().iat[0],
        })
    rows.sort(key=lambda r: r["severe_percent"], reverse=True)
    OUT.write_text(json.dumps(rows, indent=2))
    return rows

def load_hotspots():
    return json.loads(OUT.read_text()) if OUT.exists() else None
