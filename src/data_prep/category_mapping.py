"""PASO 4 -- mapeo de categorias de edad/sexo de Kenia a categorias de TerraBovina.

Se aplica sobre la salida de clean.clean_activity_data() (post Paso 3). No
elimina ni modifica ninguna otra columna, solo agrega `categoria_terrabovina`.
"""
import pandas as pd

# Mapeo explicito Kenia -> TerraBovina. Cada entrada documenta el criterio usado
# y, donde corresponde, la limitacion de no poder distinguir mas finamente.
KENYA_TO_TERRABOVINA = {
    # Hembra adulta (>2 anios). TerraBovina tambien distingue "Vaca Vieja/Descarte/CUT",
    # pero el dataset de Kenia no trae ningun marcador fisiologico (motivo de descarte,
    # productividad, edad de corte, etc.) que permita separar ese subconjunto de forma
    # confiable dentro de "Adult females (>2 years)". TODO el grupo se mapea a "Vaca";
    # se documenta que no hay distincion fisiologica exacta disponible para separar
    # "vieja/descarte" con los datos de este archivo.
    "Adult females (>2 years)": "Vaca",
    # Hembra de 1-2 anios (vaquillona), en general previo al primer parto.
    "Heifers (1-2 years)": "Vaquilla",
    # Macho joven de 1-2 anios.
    "Young Males (1-2 years)": "Novillo",
    # Macho adulto >2 anios.
    "Adult males (>2 years)": "Toro",
    # Terneros/as <1 anio. El archivo NO distingue sexo en esta categoria (no existe
    # columna de sexo en ninguna de las 19 hojas del workbook, verificado explicitamente).
    # Se deja sin diferenciar como "Ternero/Ternera" -- no se inventa el sexo.
    "Calves (<1 year, both sexes)": "Ternero/Ternera",
}


def map_categories(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    unmapped = sorted(set(df["kenya_category"].unique()) - set(KENYA_TO_TERRABOVINA))
    if unmapped:
        raise ValueError(f"Categorias de Kenia sin mapeo definido en KENYA_TO_TERRABOVINA: {unmapped}")
    df["categoria_terrabovina"] = df["kenya_category"].map(KENYA_TO_TERRABOVINA)
    return df


def report_mapping(df: pd.DataFrame) -> None:
    print("=" * 100)
    print("PASO 4 -- MAPEO DE CATEGORIAS (Kenia -> TerraBovina)")
    print("=" * 100)
    for k, v in KENYA_TO_TERRABOVINA.items():
        print(f"  {k:35s} -> {v}")
    print()
    print("-- Filas por categoria TerraBovina, tras el mapeo --")
    print(df["categoria_terrabovina"].value_counts().to_string())
    print()
    print("Limitaciones de este mapeo (sin equivalente en el dataset de Kenia):")
    print("  - 'Vaca Vieja/Descarte/CUT': no hay marcador fisiologico para separarla de 'Vaca'.")
    print("  - Sexo de terneros: no existe columna de sexo en el archivo; 'Ternero/Ternera' queda")
    print("    sin diferenciar por sexo.")


if __name__ == "__main__":
    from ._raw_loader import load_raw_activity_long
    from .clean import clean_activity_data, select_columns

    raw_long = load_raw_activity_long()
    selected = select_columns(raw_long)
    cleaned, clean_log, imputation_log = clean_activity_data(selected)
    mapped = map_categories(cleaned)
    report_mapping(mapped)
