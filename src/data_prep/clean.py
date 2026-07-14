"""PASO 2 (seleccion de columnas) y PASO 3 (limpieza) sobre la tabla larga cruda.

parte 1 - select_columns(): se queda unicamente con las columnas pedidas
(identificador, peso vivo, condicion corporal, estado fisiologico, categoria
edad/sexo, periodo/fecha, DMI). Descarta explicitamente todo lo demas,
documentando el motivo de cada columna descartada. El archivo fuente no trae
columnas de calidad de forraje o feed-basket a nivel de fila -- los unicos
datos de forraje presentes (DMD, GE(MJ/Kg DM)) son constantes de zona
agroecologica que viven en filas de metadata de las hojas EF y nunca se
incorporaron a la tabla larga (ver _raw_loader.py), asi que no hay nada que
"descartar" ahi, pero se deja documentado para que quede explicito.

parte 2 - clean_activity_data(): limpieza propiamente dicha (Paso 3).
"""
import pandas as pd

from ._raw_loader import load_raw_activity_long

# columna cruda -> nombre final. Todo lo que no aparezca aca se descarta en el Paso 2.
KEEP_AND_RENAME = {
    "hh": "hh",
    "animal_id": "animal_id",
    "kenya_category": "kenya_category",
    "period": "periodo",
    "period_label": "periodo_fechas",
    "date_start": "fecha_inicio",
    "date_end": "fecha_fin",
    "lw_average": "peso_vivo_kg",
    "bcs": "condicion_corporal",
    "status_raw": "estado_fisiologico",
    "dmi_kg_day": "dmi_kg_dia",
    # columnas de auditoria interna (no son features de modelado): necesarias para el
    # Paso 3, se descartan antes del export final (Paso 5).
    "lw_key_duplicated": "_qa_lw_key_duplicated",
    "ef_key_duplicated": "_qa_ef_key_duplicated",
    "_merge": "_qa_merge_status",
    # NOTA (revision post Paso 2): el Paso 2 no pedia la edad puntual, solo la categoria
    # edad/sexo. Pero el Paso 3 exige excluir terneros de 0 a 3.5 meses, y sin la edad no
    # hay forma de aplicar ese filtro. Se reincorpora "age_months" como columna auxiliar
    # (no feature de modelado) exclusivamente para poder calcular esa exclusion.
    "age_months": "_qa_edad_meses_base",
}

DROPPED_COLUMNS_EXPLAINED = {
    "aez": "zona agroecologica (ubicacion) - no pedida en el Paso 2",
    "sublocation": "sublocalidad (ubicacion) - no pedida en el Paso 2",
    "class_raw": "codigo numerico (1-6) sin diccionario en el archivo fuente; no se usa para no inventar significado",
    "parity": "paridad (numero de partos) - no pedida en el Paso 2",
    "lw_start": "peso al inicio del periodo - se conserva solo el promedio del periodo (peso_vivo_kg)",
    "lw_end": "peso al fin del periodo - idem",
    "lw_flux_kg_day": "variacion diaria de peso (ganancia/perdida) - no pedida en el Paso 2",
    "mean_lw_ef": "peso promedio recalculado en la hoja EF, redundante con peso_vivo_kg",
    "mer_total_mj_day": "requerimiento de energia metabolizable - intermedio del calculo de metano IPCC, no DMI",
    "dmp_ch4_g_day": "emision de metano enterico - variable objetivo del dataset ORIGINAL (metano), no la nuestra (DMI)",
    "source_lw_sheet": "columna de auditoria interna (de que hoja vino la fila), no es un dato de negocio",
    "source_ef_sheet": "columna de auditoria interna, no es un dato de negocio",
}


def select_columns(df: pd.DataFrame) -> pd.DataFrame:
    """PASO 2: selecciona y renombra columnas. No elimina filas ni cambia valores."""
    df = df.copy()
    # el ANIMAL_ID crudo no es unico por si solo (ver hallazgo del Paso 1: se reutiliza
    # dentro de un mismo hogar); el identificador de registro real es (HH, ANIMAL_ID).
    df["animal_id"] = "HH" + df["hh"].astype(str) + "-" + df["animal_id"].astype(str)
    return df[list(KEEP_AND_RENAME.keys())].rename(columns=KEEP_AND_RENAME)


def report_column_selection(raw_df: pd.DataFrame, selected_df: pd.DataFrame) -> None:
    print("=" * 100)
    print("PASO 2 -- SELECCION DE COLUMNAS")
    print("=" * 100)
    print(f"Columnas en la tabla larga cruda: {raw_df.shape[1]}  ->  columnas conservadas: {selected_df.shape[1]}")
    print(f"Filas: {len(selected_df)} (sin cambios respecto al Paso 1: este paso no elimina filas)")
    print()
    print("-- Columnas conservadas (crudo -> final) --")
    for raw_name, final_name in KEEP_AND_RENAME.items():
        print(f"  {raw_name:20s} -> {final_name}")
    print()
    print("  (nota: '_qa_edad_meses_base' se reincorporo tras el reporte original del Paso 2;")
    print("   el Paso 3 la necesita para excluir terneros de 0-3.5 meses. No es feature de modelado.)")
    print()
    print("-- Columnas descartadas y motivo --")
    for col, reason in DROPPED_COLUMNS_EXPLAINED.items():
        print(f"  {col:20s}: {reason}")
    print()
    print("-- Nota sobre columnas de calidad de forraje / feed-basket --")
    print("  El archivo no trae columnas de forraje a nivel de fila (DMD, GE(MJ/Kg DM) son")
    print("  constantes de zona agroecologica en filas de metadata de las hojas EF; nunca se")
    print("  incorporaron a la tabla larga). No hay nada que descartar en ese sentido, pero se")
    print("  deja documentado explicitamente por pedido del Paso 2.")
    print()
    print("-- Vista previa (5 filas) --")
    print(selected_df.head(5).to_string())
    print()
    print("-- dtypes finales --")
    print(selected_df.dtypes.to_string())


MIN_AGE_MONTHS_NON_CALF = 3.5  # el propio dataset excluye terneros de rumen no desarrollado
# rangos biologicamente plausibles para bovinos (todas las categorias combinadas); se usan
# solo para DETECTAR y REPORTAR, nunca para eliminar filas automaticamente.
PLAUSIBLE_WEIGHT_KG = (15, 900)
PLAUSIBLE_DMI_KG_DAY = (0.2, 20)
PLAUSIBLE_DMI_PCT_BW = (0.5, 6.0)  # DMI como % del peso vivo (tipico NRC/IPCC ~1.5-3.5%)


def clean_activity_data(df: pd.DataFrame):
    """PASO 3: limpieza sobre la salida de select_columns(). Devuelve (df_limpio, log, outliers).

    `log` es una lista de pasos con filas antes/despues/motivo, para el reporte del Paso 5.
    `outliers` es el subconjunto de filas del resultado final marcadas como sospechosas
    (columna `_qa_outlier`); NO se eliminan aca, se dejan para decidir con el usuario.
    """
    df = df.copy()
    log = []

    def step(name, before, after, note):
        log.append(dict(paso=name, filas_antes=before, filas_despues=after,
                         filas_descartadas=before - after, nota=note))

    n0 = len(df)

    # -- coercion numerica de peso y DMI (texto crudo tipo '-', '#VALUE!', '#DIV/0!' -> NaN) --
    peso_antes_na = df["peso_vivo_kg"].isna().sum()
    dmi_antes_na = df["dmi_kg_dia"].isna().sum()
    df["peso_vivo_kg"] = pd.to_numeric(df["peso_vivo_kg"], errors="coerce")
    df["dmi_kg_dia"] = pd.to_numeric(df["dmi_kg_dia"], errors="coerce")
    peso_coercionados = df["peso_vivo_kg"].isna().sum() - peso_antes_na
    dmi_coercionados = df["dmi_kg_dia"].isna().sum() - dmi_antes_na
    step("coercion_numerica", n0, n0,
         f"no elimina filas; convierte a NaN {peso_coercionados} valores de texto invalido en "
         f"peso_vivo_kg y {dmi_coercionados} en dmi_kg_dia")

    # -- 1) duplicados exactos (misma fila en todas las columnas de negocio) --
    business_cols = ["hh", "animal_id", "kenya_category", "periodo", "peso_vivo_kg",
                      "condicion_corporal", "estado_fisiologico", "dmi_kg_dia"]
    n_before = len(df)
    df = df.drop_duplicates(subset=business_cols, keep="first")
    step("duplicados_exactos", n_before, len(df),
         "filas identicas en hh+animal_id+periodo+peso+BCS+estado+DMI (copia/pegado en la hoja fuente)")

    # -- 2) claves (animal_id, periodo) repetidas con valores EN CONFLICTO --
    # no se pueden resolver (probable reuso del numero de caravana tras venta/muerte/reemplazo,
    # ver Paso 1). No se elimina ninguna fila: se desambigua el identificador para que cada
    # fila siga siendo trazable, y se marca con _qa_id_ambiguo para dejarlo visible.
    dup_mask = df.duplicated(subset=["animal_id", "periodo"], keep=False)
    df["_qa_id_ambiguo"] = dup_mask
    n_ambiguous_rows = int(dup_mask.sum())
    if n_ambiguous_rows:
        suffix = df.groupby(["animal_id", "periodo"]).cumcount().astype(str)
        df.loc[dup_mask, "animal_id"] = df.loc[dup_mask, "animal_id"] + "#" + suffix[dup_mask]
    log.append(dict(paso="claves_en_conflicto_desambiguadas", filas_antes=len(df), filas_despues=len(df),
                     filas_descartadas=0,
                     nota=f"{n_ambiguous_rows} filas comparten (animal_id, periodo) con valores distintos; "
                          f"no se eliminan, se desambigua el id y se marcan en _qa_id_ambiguo"))

    # -- 3) eliminar filas sin DMI o sin peso vivo (no se imputan, son centrales) --
    n_before = len(df)
    faltan_peso = df["peso_vivo_kg"].isna().sum()
    faltan_dmi = df["dmi_kg_dia"].isna().sum()
    df = df.dropna(subset=["peso_vivo_kg", "dmi_kg_dia"])
    step("sin_peso_o_dmi", n_before, len(df),
         f"se eliminan filas con peso_vivo_kg y/o dmi_kg_dia faltante (no se imputan). "
         f"faltaban: peso={faltan_peso}, dmi={faltan_dmi}")

    # -- 4) excluir terneros de 0 a 3.5 meses (rumen no desarrollado) --
    n_before = len(df)
    edad_base = pd.to_numeric(df["_qa_edad_meses_base"], errors="coerce")
    # aproximacion: la edad base esta fijada a la fecha de inicio del estudio (07/12/2016);
    # en periodos posteriores se suma ~3 meses por periodo transcurrido. Documentado como
    # supuesto explicito (no hay una columna de edad por periodo en el archivo fuente).
    edad_al_periodo = edad_base + (df["periodo"] - 1) * 3
    es_ternero_muy_joven = (df["kenya_category"] == "Calves (<1 year, both sexes)") & (edad_al_periodo < MIN_AGE_MONTHS_NON_CALF)
    df = df[~es_ternero_muy_joven]
    step("terneros_0_a_3.5_meses", n_before, len(df),
         f"excluye {int(es_ternero_muy_joven.sum())} filas de terneros con edad estimada al periodo "
         f"< {MIN_AGE_MONTHS_NON_CALF} meses (rumen no desarrollado); edad_al_periodo = edad_base + "
         f"(periodo-1)*3, supuesto porque el archivo no trae edad por periodo")

    # -- 5) BCS / estado fisiologico: imputar SOLO si el faltante de su categoria es < 10% --
    imputation_log = []
    for col, kind in [("condicion_corporal", "mediana"), ("estado_fisiologico", "moda")]:
        for cat in df["kenya_category"].unique():
            mask_cat = df["kenya_category"] == cat
            miss_rate = df.loc[mask_cat, col].isna().mean()
            if miss_rate == 0:
                continue
            if miss_rate < 0.10:
                if kind == "mediana":
                    fill_value = df.loc[mask_cat, col].median()
                else:
                    mode = df.loc[mask_cat, col].mode(dropna=True)
                    fill_value = mode.iloc[0] if len(mode) else None
                idx = df.loc[mask_cat & df[col].isna()].index
                df.loc[idx, col] = fill_value
                imputation_log.append(f"  {col} / {cat}: {miss_rate:.1%} faltante (<10%) -> "
                                       f"imputado con {kind}={fill_value!r} ({len(idx)} filas)")
            else:
                imputation_log.append(f"  {col} / {cat}: {miss_rate:.1%} faltante (>=10%) -> "
                                       f"NO se imputa, se deja nulo")
    log.append(dict(paso="imputacion_bcs_estado", filas_antes=len(df), filas_despues=len(df),
                     filas_descartadas=0, nota="ver detalle por categoria en imputation_log"))

    # -- 6) deteccion de outliers de peso y DMI (solo se marcan, no se eliminan) --
    outlier_peso = ~df["peso_vivo_kg"].between(*PLAUSIBLE_WEIGHT_KG)
    outlier_dmi_abs = ~df["dmi_kg_dia"].between(*PLAUSIBLE_DMI_KG_DAY)
    dmi_pct_bw = df["dmi_kg_dia"] / df["peso_vivo_kg"] * 100
    outlier_dmi_pct = ~dmi_pct_bw.between(*PLAUSIBLE_DMI_PCT_BW)
    df["_qa_dmi_pct_peso_vivo"] = dmi_pct_bw
    df["_qa_outlier_peso"] = outlier_peso
    df["_qa_outlier_dmi_abs"] = outlier_dmi_abs
    df["_qa_outlier_dmi_pct_bw"] = outlier_dmi_pct
    df["_qa_outlier"] = outlier_peso | outlier_dmi_abs | outlier_dmi_pct
    log.append(dict(paso="deteccion_outliers", filas_antes=len(df), filas_despues=len(df),
                     filas_descartadas=0,
                     nota=f"marcadas (no eliminadas): peso fuera de {PLAUSIBLE_WEIGHT_KG}kg="
                          f"{int(outlier_peso.sum())}, DMI fuera de {PLAUSIBLE_DMI_KG_DAY}kg/dia="
                          f"{int(outlier_dmi_abs.sum())}, DMI%peso fuera de {PLAUSIBLE_DMI_PCT_BW}%="
                          f"{int(outlier_dmi_pct.sum())}"))

    # -- 7) eliminar SOLO los outliers biologicamente imposibles, ya reportados arriba:
    # DMI negativo o DMI > 20 kg/dia (fuera de PLAUSIBLE_DMI_KG_DAY). Las demas filas
    # marcadas (DMI% de peso vivo fuera de rango, p.ej. terneros en crecimiento con intake
    # alto relativo a su peso, que es biologicamente normal) se mantienen en el dataset,
    # solo flaggeadas via _qa_outlier_dmi_pct_bw / _qa_outlier_peso para que quede visible.
    n_before = len(df)
    df = df[~df["_qa_outlier_dmi_abs"]]
    step("eliminacion_outliers_invalidos", n_before, len(df),
         f"elimina {n_before - len(df)} filas con DMI fuera de {PLAUSIBLE_DMI_KG_DAY} kg/dia "
         f"(DMI negativo o >20 kg/dia, biologicamente imposible). Las demas filas marcadas como "
         f"outlier (DMI%peso fuera de rango tipico) se conservan, solo quedan flaggeadas")

    return df, log, imputation_log


def report_cleaning(df_clean: pd.DataFrame, log: list, imputation_log: list) -> None:
    print("=" * 100)
    print("PASO 3 -- LIMPIEZA")
    print("=" * 100)
    for entry in log:
        print(f"[{entry['paso']}] filas: {entry['filas_antes']} -> {entry['filas_despues']} "
              f"(descartadas: {entry['filas_descartadas']})")
        print(f"    {entry['nota']}")
    print()
    print("-- Detalle de imputacion BCS / estado fisiologico por categoria --")
    for line in imputation_log:
        print(line)
    print()
    print(f"Filas finales tras Paso 3: {len(df_clean)}")
    print()
    print("-- Outliers marcados (muestra, hasta 15 filas) --")
    outlier_cols = ["animal_id", "kenya_category", "periodo", "peso_vivo_kg", "dmi_kg_dia",
                     "_qa_dmi_pct_peso_vivo", "_qa_outlier_peso", "_qa_outlier_dmi_abs", "_qa_outlier_dmi_pct_bw"]
    print(df_clean.loc[df_clean["_qa_outlier"], outlier_cols].head(15).to_string())
    print()
    print(f"Total de filas marcadas como outlier (peso y/o DMI fuera de rango plausible): "
          f"{int(df_clean['_qa_outlier'].sum())} de {len(df_clean)} "
          f"({df_clean['_qa_outlier'].mean():.1%}) -- NO se eliminaron, quedan flaggeadas para decidir.")
    print()
    print("-- Filas con identificador ambiguo (animal_id reutilizado, ver Paso 1) --")
    print(f"{int(df_clean['_qa_id_ambiguo'].sum())} filas de {len(df_clean)} "
          f"({df_clean['_qa_id_ambiguo'].mean():.1%})")
    print()
    print("-- Filas por categoria mapeada, tras limpieza --")
    print(df_clean["kenya_category"].value_counts().to_string())


if __name__ == "__main__":
    raw_long = load_raw_activity_long()
    selected = select_columns(raw_long)
    report_column_selection(raw_long, selected)
    print()
    cleaned, clean_log, imput_log = clean_activity_data(selected)
    report_cleaning(cleaned, clean_log, imput_log)
