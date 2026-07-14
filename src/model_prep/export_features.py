"""Materializa a disco la version del dataset con las decisiones de
model_prep ya aplicadas (normalizacion de texto + restriccion de BCS/estado
a Vaca), para que se pueda entrenar sin pasar por features.py.

Sigue sin entrenar ni definir ningun modelo. Es un espejo de
data/processed/terrabovina_dmi_kenya.csv con dos columnas modificadas:
  - estado_fisiologico -> estado_fisiologico_norm (texto limpio)
  - condicion_corporal / estado_fisiologico_norm -> nulos fuera de "Vaca"

El CSV original (data_prep/export.py) NO se toca ni se sobreescribe: sigue
siendo la version "cruda limpia" reusable para otros propositos.
"""
from pathlib import Path

import pandas as pd

from .features import (
    CATEGORIA_CON_BCS_ESTADO,
    load_processed_dataset,
    normalize_estado_fisiologico,
    restrict_bcs_estado_to_categoria,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_CSV = PROJECT_ROOT / "data" / "processed" / "terrabovina_dmi_kenya_features.csv"


def build_features_dataset(df: pd.DataFrame):
    df = df.copy()
    df["estado_fisiologico_norm"] = normalize_estado_fisiologico(df["estado_fisiologico"])
    df = df.drop(columns=["estado_fisiologico"])
    df, n_restringidas = restrict_bcs_estado_to_categoria(df)
    return df, n_restringidas


def export(df: pd.DataFrame) -> Path:
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    return OUTPUT_CSV


if __name__ == "__main__":
    raw = load_processed_dataset()
    features_df, n_restringidas = build_features_dataset(raw)
    out_path = export(features_df)
    print(f"Dataset con features aplicadas exportado a: {out_path}")
    print(f"Filas: {len(features_df)}  (sin cambios de volumen respecto al CSV original)")
    print(f"Filas con BCS/estado forzado a nulo (categoria != '{CATEGORIA_CON_BCS_ESTADO}'): {n_restringidas}")
    print()
    print("Columnas:", features_df.columns.tolist())
