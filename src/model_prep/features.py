"""Preparacion de features para entrenamiento (NO entrena ni define un modelo).

Parte de data/processed/terrabovina_dmi_kenya.csv (salida de src/data_prep) y
produce:
  - X: matriz de features
  - y: target (dmi_kg_dia)
  - meta: columnas de trazabilidad/agrupamiento (hh, animal_id, etc.), para
    usar en el split (model_prep/split.py) y en el analisis de resultados,
    pero que NUNCA deben entrar como feature del modelo.

Decisiones de esta etapa (acordadas explicitamente con el usuario):
  - BCS y estado fisiologico se usan SOLO para la categoria "Vaca" (la unica
    con cobertura razonable, <10% de faltante); para el resto de categorias
    se fuerzan a nulo aunque el dato exista, para no meterle al modelo una
    senial parcial/ruidosa en las demas categorias.
  - estado_fisiologico se normaliza de texto (espacios, mayusculas) antes de
    usarse como categorica.
  - periodo/fechas, identificadores (hh, animal_id, kenya_category) y
    columnas de fuga/diagnostico (dmi_pct_peso_vivo, outlier_*, id_ambiguo)
    quedan fuera de X -- documentado en EXCLUDED_COLUMNS_EXPLAINED.
"""
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_CSV = PROJECT_ROOT / "data" / "processed" / "terrabovina_dmi_kenya.csv"

TARGET_COLUMN = "dmi_kg_dia"
GROUP_COLUMN = "hh"
STRATIFY_COLUMN = "categoria_terrabovina"
CATEGORIA_CON_BCS_ESTADO = "Vaca"

NUMERIC_FEATURES = ["peso_vivo_kg", "condicion_corporal"]
CATEGORICAL_FEATURES = ["categoria_terrabovina", "estado_fisiologico_norm"]
FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES

META_COLUMNS = ["animal_id", "hh", "kenya_category", "categoria_terrabovina", "periodo",
                "id_ambiguo", "outlier_peso", "outlier_dmi_abs", "outlier_dmi_pct_bw"]

EXCLUDED_COLUMNS_EXPLAINED = {
    "animal_id": "identificador de alta cardinalidad; se usa para trazabilidad, no como feature",
    "hh": "identificador de hogar; se usa como GRUPO para el split (evita que el modelo memorice "
          "patrones de hogar), no como feature",
    "kenya_category": "redundante con categoria_terrabovina (misma informacion, 1 a 1)",
    "periodo": "especifico del calendario de recoleccion en Kenia (4 ventanas de ~3 meses); no "
               "tiene un mapeo confiable a estaciones de Argentina",
    "periodo_fechas": "descriptiva, redundante con periodo",
    "fecha_inicio": "fecha calendario puntual, no generaliza entre datasets/paises",
    "fecha_fin": "idem",
    "dmi_pct_peso_vivo": "FUGA DE TARGET: se calcula como dmi_kg_dia/peso_vivo_kg, nunca usar como feature",
    "outlier_peso": "flag de diagnostico de calidad de datos, no es una feature de negocio",
    "outlier_dmi_abs": "idem (siempre False en el dataset final, esas filas ya se eliminaron)",
    "outlier_dmi_pct_bw": "idem",
    "id_ambiguo": "flag de calidad del identificador, no es feature de negocio",
}


def load_processed_dataset(path: Path = PROCESSED_CSV) -> pd.DataFrame:
    return pd.read_csv(path)


def normalize_estado_fisiologico(series: pd.Series) -> pd.Series:
    """Limpia ruido de formato (espacios, mayusculas/minusculas) sin reinterpretar
    el significado de los codigos ni resolver las combinaciones (ej. 'B/L')."""
    out = series.astype("string").str.strip().str.upper()
    out = out.replace("", pd.NA)
    return out


def restrict_bcs_estado_to_categoria(df: pd.DataFrame, categoria: str = CATEGORIA_CON_BCS_ESTADO) -> pd.DataFrame:
    """Fuerza a nulo condicion_corporal / estado_fisiologico_norm fuera de `categoria`."""
    df = df.copy()
    mask_fuera = df["categoria_terrabovina"] != categoria
    df.loc[mask_fuera, "condicion_corporal"] = np.nan
    df.loc[mask_fuera, "estado_fisiologico_norm"] = pd.NA
    return df, int(mask_fuera.sum())


def build_feature_matrix(df: pd.DataFrame):
    """Devuelve (X, y, meta). No ajusta ningun modelo."""
    df = df.copy()
    df["estado_fisiologico_norm"] = normalize_estado_fisiologico(df["estado_fisiologico"])
    df, n_restringidas = restrict_bcs_estado_to_categoria(df)

    X = df[FEATURE_COLUMNS].copy()
    for col in CATEGORICAL_FEATURES:
        X[col] = X[col].astype("category")

    y = df[TARGET_COLUMN].copy()
    meta = df[META_COLUMNS].copy()

    return X, y, meta, n_restringidas


def report_feature_matrix(X: pd.DataFrame, y: pd.Series, meta: pd.DataFrame, n_restringidas: int) -> None:
    print("=" * 100)
    print("PREPARACION DE FEATURES (no entrena ningun modelo)")
    print("=" * 100)
    print(f"Filas: {len(X)}")
    print()
    print("-- Features incluidas (X) --")
    print(X.dtypes.to_string())
    print()
    print(f"Filas donde se forzo BCS/estado a nulo por no ser categoria "
          f"'{CATEGORIA_CON_BCS_ESTADO}': {n_restringidas} de {len(X)}")
    print()
    print("-- Faltantes por feature (tras la restriccion a Vaca) --")
    print(X.isna().sum().to_string())
    print()
    print("-- Valores de estado_fisiologico_norm tras normalizar texto (dentro de Vaca) --")
    print(sorted(X.loc[meta['categoria_terrabovina'] == CATEGORIA_CON_BCS_ESTADO,
                        'estado_fisiologico_norm'].dropna().unique().tolist()))
    print()
    print("-- Target (y = dmi_kg_dia) --")
    print(y.describe().to_string())
    print()
    print("-- Columnas del dataset final EXCLUIDAS de X, y motivo --")
    for col, reason in EXCLUDED_COLUMNS_EXPLAINED.items():
        print(f"  {col:20s}: {reason}")
    print()
    print("-- meta (para split/auditoria, no para el modelo) --")
    print(meta.dtypes.to_string())


if __name__ == "__main__":
    raw = load_processed_dataset()
    X, y, meta, n_restringidas = build_feature_matrix(raw)
    report_feature_matrix(X, y, meta, n_restringidas)
