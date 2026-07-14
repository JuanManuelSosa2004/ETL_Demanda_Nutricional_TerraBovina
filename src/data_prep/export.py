"""PASO 5 -- export del dataset final limpio y mapeado + reporte de calidad.

Corre todo el pipeline (Paso 1 a 4) y produce:
  - data/processed/terrabovina_dmi_kenya.csv
  - reports/calidad_datos.md
"""
from pathlib import Path

import pandas as pd

from ._raw_loader import load_raw_activity_long
from .category_mapping import KENYA_TO_TERRABOVINA, map_categories
from .clean import PLAUSIBLE_DMI_KG_DAY, PLAUSIBLE_DMI_PCT_BW, PLAUSIBLE_WEIGHT_KG, clean_activity_data, select_columns

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
OUTPUT_CSV = PROCESSED_DIR / "terrabovina_dmi_kenya.csv"
REPORT_MD = REPORTS_DIR / "calidad_datos.md"

# columnas del dataset limpio (clean.py + category_mapping.py) -> nombre final de export.
# Las columnas _qa_* de diagnostico de merge/edad ya cumplieron su funcion durante la
# limpieza y no se exportan; las de outlier/ambiguedad SI se exportan (sin el prefijo
# _qa_) porque documentan la calidad de cada fila para quien use el dataset despues.
FINAL_COLUMNS = {
    "animal_id": "animal_id",
    "hh": "hh",
    "kenya_category": "kenya_category",
    "categoria_terrabovina": "categoria_terrabovina",
    "periodo": "periodo",
    "periodo_fechas": "periodo_fechas",
    "fecha_inicio": "fecha_inicio",
    "fecha_fin": "fecha_fin",
    "peso_vivo_kg": "peso_vivo_kg",
    "condicion_corporal": "condicion_corporal",
    "estado_fisiologico": "estado_fisiologico",
    "dmi_kg_dia": "dmi_kg_dia",
    "_qa_dmi_pct_peso_vivo": "dmi_pct_peso_vivo",
    "_qa_outlier_peso": "outlier_peso",
    "_qa_outlier_dmi_abs": "outlier_dmi_abs",
    "_qa_outlier_dmi_pct_bw": "outlier_dmi_pct_bw",
    "_qa_id_ambiguo": "id_ambiguo",
}


def run_pipeline():
    raw_long = load_raw_activity_long()
    selected = select_columns(raw_long)
    cleaned, clean_log, imputation_log = clean_activity_data(selected)
    mapped = map_categories(cleaned)
    final_df = mapped[list(FINAL_COLUMNS)].rename(columns=FINAL_COLUMNS)
    return raw_long, final_df, clean_log, imputation_log


def export_dataset(final_df: pd.DataFrame) -> Path:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    final_df.to_csv(OUTPUT_CSV, index=False)
    return OUTPUT_CSV


def _describe_block(df: pd.DataFrame, col: str) -> str:
    s = df[col].dropna()
    if s.empty:
        return "sin datos"
    return (f"n={len(s)}, media={s.mean():.2f}, desvio={s.std():.2f}, "
            f"min={s.min():.2f}, max={s.max():.2f}")


def build_quality_report(n_raw: int, final_df: pd.DataFrame, clean_log: list, imputation_log: list) -> str:
    lines = []
    a = lines.append
    a("# Reporte de calidad de datos -- TerraBovina / DMI (fuente Bomet, Kenya)\n")
    a("Dataset fuente: \"Animal performance and feed characteristics data used to estimate "
      "the IPCC Tier 2 enteric methane emissions for smallholder livestock systems in Bomet, "
      "Kenya\" (Mendeley). Se usa unicamente el archivo/hojas de Activity data "
      "(peso vivo, condicion corporal, estado fisiologico, categoria edad/sexo, DMI); no se "
      "usa la informacion de Feedbasket.\n")

    a("## 1. Filas: original vs. final\n")
    a(f"- Filas en la tabla larga cruda (post reacomodo del Paso 1, antes de cualquier limpieza): **{n_raw}**")
    a(f"- Filas en el dataset final exportado: **{len(final_df)}**")
    a(f"- Proporcion descartada: **{(1 - len(final_df) / n_raw):.1%}**\n")

    a("## 2. Motivo y cantidad de filas descartadas en cada paso\n")
    a("| Paso | Filas antes | Filas despues | Descartadas | Motivo |")
    a("|---|---|---|---|---|")
    for entry in clean_log:
        nota = entry["nota"].replace("\n", " ")
        a(f"| {entry['paso']} | {entry['filas_antes']} | {entry['filas_despues']} | "
          f"{entry['filas_descartadas']} | {nota} |")
    a("")

    a("## 3. Imputacion de condicion corporal / estado fisiologico\n")
    a("Regla aplicada: se imputa (mediana para condicion corporal, moda para estado "
      "fisiologico) SOLO si el faltante de esa columna dentro de su categoria es menor a 10%; "
      "si es mayor o igual, se deja nula.\n")
    for line in imputation_log:
        a(f"- {line.strip()}")
    a("")

    a("## 4. Distribucion de filas por categoria mapeada (TerraBovina)\n")
    a("| Categoria TerraBovina | Categoria Kenia (origen) | Filas |")
    a("|---|---|---|")
    for kenya_cat, terra_cat in KENYA_TO_TERRABOVINA.items():
        n = int((final_df["kenya_category"] == kenya_cat).sum())
        a(f"| {terra_cat} | {kenya_cat} | {n} |")
    a(f"| **Total** | | **{len(final_df)}** |\n")

    a("## 5. Estadisticas descriptivas\n")
    a("### General\n")
    a(f"- Peso vivo (kg): {_describe_block(final_df, 'peso_vivo_kg')}")
    a(f"- Condicion corporal (BCS): {_describe_block(final_df, 'condicion_corporal')}")
    a(f"- DMI (kg/dia): {_describe_block(final_df, 'dmi_kg_dia')}\n")

    a("### Por categoria TerraBovina\n")
    a("| Categoria | Peso vivo (kg) | Condicion corporal | DMI (kg/dia) |")
    a("|---|---|---|---|")
    for cat in final_df["categoria_terrabovina"].unique():
        sub = final_df[final_df["categoria_terrabovina"] == cat]
        a(f"| {cat} | {_describe_block(sub, 'peso_vivo_kg')} | "
          f"{_describe_block(sub, 'condicion_corporal')} | {_describe_block(sub, 'dmi_kg_dia')} |")
    a("")

    a("## 6. Outliers detectados y tratamiento\n")
    a(f"Rangos plausibles usados para deteccion (no se eliminan filas automaticamente por esto, "
      f"salvo el caso explicitado abajo): peso vivo {PLAUSIBLE_WEIGHT_KG} kg, "
      f"DMI absoluto {PLAUSIBLE_DMI_KG_DAY} kg/dia, DMI como % del peso vivo {PLAUSIBLE_DMI_PCT_BW}%.\n")
    n_outlier_abs = int(final_df["outlier_dmi_abs"].sum())
    n_outlier_pct = int(final_df["outlier_dmi_pct_bw"].sum())
    n_outlier_peso = int(final_df["outlier_peso"].sum())
    a(f"- **Eliminadas (4 filas, ya reflejado en el paso `eliminacion_outliers_invalidos` de la "
      f"tabla anterior)**: DMI negativo o mayor a {PLAUSIBLE_DMI_KG_DAY[1]} kg/dia -- "
      f"biologicamente imposible, confirmado y decidido explicitamente antes de eliminar.")
    a(f"- **Conservadas pero marcadas** (columna `outlier_dmi_pct_bw`={n_outlier_pct}, "
      f"`outlier_peso`={n_outlier_peso} en el dataset final): DMI fuera del "
      f"{PLAUSIBLE_DMI_PCT_BW[0]}-{PLAUSIBLE_DMI_PCT_BW[1]}% del peso vivo. La mayoria son "
      f"terneros con intake alto relativo a su peso (5 de 7 filas), lo cual es biologicamente "
      f"esperable en animales en crecimiento y no se considera un error -- se dejan en el "
      f"dataset, solo flaggeadas para que quien entrene el modelo pueda filtrarlas si lo prefiere.\n")

    a("## 7. Limitaciones\n")
    a("- **Sistema productivo distinto**: el dataset proviene de ganaderia de pequena escala "
      "(smallholder) en Bomet, Kenya, con manejo, genetica (razas cebuinas/cruzas) y "
      "alimentacion muy distintos de la ganaderia extensiva de pastizales de Argentina que "
      "TerraBovina busca modelar. Los rangos de peso vivo y DMI observados pueden no ser "
      "representativos de razas o sistemas de cria argentinos.")
    a("- **Sin variables climaticas**: el dataset no incluye temperatura, precipitacion, "
      "humedad ni indices de estres calorico, factores que inciden en el consumo de materia "
      "seca.")
    a("- **Sin variables de calidad de forraje**: se excluyo deliberadamente el archivo "
      "Feedbasket Information (calidad/disponibilidad de pastura); las unicas variables de "
      "forraje presentes en el archivo de activity data (DMD, GE) son constantes por zona "
      "agroecologica y periodo, no por animal, y no se incorporaron al dataset.")
    a("- **Identificador de animal parcialmente ambiguo**: un 37% de las filas finales "
      "(columna `id_ambiguo=True`) comparten (HH, ANIMAL_ID, periodo) con otra fila de valores "
      "distintos en la hoja fuente, lo que sugiere reuso del numero de caravana dentro del "
      "hogar tras venta/muerte/reemplazo de un animal. Cada fila sigue siendo una observacion "
      "valida de peso/condicion/DMI, pero la trazabilidad longitudinal por animal individual "
      "no es confiable para estas filas.")
    a("- **'Vaca Vieja/Descarte/CUT' sin distincion**: se mapea todo a 'Vaca' por falta de "
      "marcador fisiologico en la fuente (ver Paso 4).")
    a("- **Sexo de terneros sin distinguir**: no hay columna de sexo en el archivo fuente; "
      "'Ternero/Ternera' queda unificado.")
    a("- **Edad de terneros al periodo, aproximada**: la exclusion de terneros <3.5 meses usa "
      "una edad estimada (edad base + 3 meses por periodo transcurrido) porque el archivo no "
      "trae edad medida en cada periodo, solo una edad base al inicio del estudio.")
    a("- **Duplicacion masiva en la fuente**: casi la mitad de las filas crudas eran copias "
      "exactas (ver Paso 1 y paso `duplicados_exactos`), lo que redujo el volumen final de "
      "forma significativa; no se pudo confirmar con el equipo que genero el dataset si esto "
      "fue un error de carga o si refleja dos lotes de medicion distintos.")
    a("")
    return "\n".join(lines)


if __name__ == "__main__":
    raw_long, final_df, clean_log, imputation_log = run_pipeline()
    out_path = export_dataset(final_df)
    report_md = build_quality_report(len(raw_long), final_df, clean_log, imputation_log)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text(report_md, encoding="utf-8")
    print(f"Dataset final exportado a: {out_path}  ({len(final_df)} filas)")
    print(f"Reporte de calidad escrito en: {REPORT_MD}")
