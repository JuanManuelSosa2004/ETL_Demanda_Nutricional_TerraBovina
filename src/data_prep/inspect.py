"""PASO 1 -- Inspeccion del archivo crudo. No transforma, no limpia, no imputa.

Reporta, sobre el archivo tal cual fue descargado en data/raw/:
  - nombres exactos de columnas (tal como aparecen en cada hoja fuente) y tipos de dato
  - cantidad total de filas
  - valores unicos de la categoria de edad/sexo
  - faltantes por columna relevante (peso, condicion corporal, estado fisiologico, DMI)
  - rango (min/max) de peso vivo y DMI

El archivo fuente es un unico .xlsx con 19 hojas en formato ancho (una hoja de
peso vivo/BCS/estado por categoria + una hoja "EF <categoria>" con el DMI,
con un bloque de columnas repetido por cada periodo de monitoreo de ~3 meses).
Para poder reportar filas/rangos/faltantes de forma coherente hace falta
reacomodar ese formato ancho a una tabla larga (una fila por animal por
periodo); ese reacomodo (des-pivot + join) vive en `_raw_loader.py` y NO
elimina, imputa, ni renombra ningun valor de negocio -- unicamente reubica
celdas. Se documenta explicitamente aqui para que quede claro que este paso
sigue siendo "inspeccion", no "limpieza".
"""
import openpyxl
import pandas as pd

from ._raw_loader import CATEGORY_SHEETS, RAW_XLSX, load_raw_activity_long

pd.set_option("display.width", 160)


def report_raw_sheet_headers():
    print("=" * 100)
    print("1) HOJAS DEL ARCHIVO CRUDO Y ENCABEZADOS EXACTOS")
    print("=" * 100)
    wb = openpyxl.load_workbook(RAW_XLSX, read_only=True, data_only=True)
    print(f"Archivo: {RAW_XLSX.name}")
    print(f"Hojas totales en el workbook: {len(wb.sheetnames)} -> {wb.sheetnames}")
    print()
    print("De estas, las 10 relevantes para 'Activity data' (peso vivo/BCS/estado + DMI) son:")
    for lw_sheet, ef_sheet, label in CATEGORY_SHEETS:
        ws_lw, ws_ef = wb[lw_sheet], wb[ef_sheet]
        header_lw = next(ws_lw.iter_rows(min_row=1, max_row=1, values_only=True))
        print(f"\n  -- Hoja '{lw_sheet}' (categoria cruda: {label}) --")
        print(f"     filas totales (incl. encabezado): {ws_lw.max_row}, columnas: {ws_lw.max_column}")
        print(f"     encabezado exacto (fila 1): {list(header_lw)}")

        # locate EF header row (it's not row 1 in these sheets)
        for i, row in enumerate(ws_ef.iter_rows(min_row=1, max_row=15, values_only=True), start=1):
            if any(isinstance(c, str) and c.strip().upper().startswith("ANIMAL ID") for c in row):
                print(f"\n  -- Hoja '{ef_sheet}' (DMI para: {label}) --")
                print(f"     filas totales (incl. encabezados): {ws_ef.max_row}, columnas: {ws_ef.max_column}")
                print(f"     encabezado real esta en la fila {i} (las filas previas son metadata de zona agroecologica)")
                print(f"     encabezado exacto (fila {i}): {list(row)}")
                break
    print()
    print("NOTA sobre 'tipos de dato': el archivo es .xlsx, por lo que el tipo lo fija cada celda")
    print("individualmente (no hay un dtype de columna como en un .csv). Se observan mezclas dentro")
    print("de una misma columna, por ejemplo en LW_end/LW_average: numeros (float) junto con el texto")
    print("'-' y '#VALUE!' (error de formula de Excel) cuando el periodo no tiene segunda pesada.")
    print("Las columnas de fecha (DATE start/DATE_start) mezclan datetime real con texto tipo '21/3/2017'.")


def report_long_table():
    print()
    print("=" * 100)
    print("2) TABLA REACOMODADA A FORMATO LARGO (1 fila = 1 animal x 1 periodo de ~3 meses)")
    print("=" * 100)
    df = load_raw_activity_long()

    print(f"Filas totales: {len(df)}")
    print(f"Columnas resultantes y su dtype (post-reacomodo, sin limpiar valores):")
    print(df.dtypes.to_string())

    print()
    print("-- Resultado del cruce peso/BCS/estado (hoja categoria) x DMI (hoja EF) por (HH, ANIMAL_ID, periodo) --")
    print(df["_merge"].value_counts().rename("filas").to_string())
    print(" 'left_only'  = tiene peso/BCS/estado pero no se encontro DMI para esa combinacion")
    print(" 'right_only' = tiene DMI pero no se encontro peso/BCS/estado para esa combinacion")

    print()
    print("-- Valores unicos de la categoria de edad/sexo (kenya_category), con cantidad de filas --")
    print(df["kenya_category"].value_counts().to_string())

    print()
    print("-- Faltantes por columna relevante --")
    relevant = ["lw_average", "bcs", "status_raw", "dmi_kg_day"]
    labels = {
        "lw_average": "peso vivo (lw_average, kg)",
        "bcs": "condicion corporal (bcs)",
        "status_raw": "estado fisiologico (status_raw)",
        "dmi_kg_day": "DMI (dmi_kg_day, kg/dia)",
    }
    n = len(df)
    for col in relevant:
        miss = df[col].isna().sum()
        print(f"  {labels[col]:38s}: {miss:5d} faltantes de {n} ({miss/n:.1%})")

    print()
    print("-- Rango (min/max) de peso vivo y DMI, sin descartar nada --")
    lw_numeric = pd.to_numeric(df["lw_average"], errors="coerce")
    dmi_numeric = pd.to_numeric(df["dmi_kg_day"], errors="coerce")
    print(f"  peso vivo (lw_average, kg): min={lw_numeric.min():.2f}  max={lw_numeric.max():.2f}  "
          f"media={lw_numeric.mean():.2f}")
    print(f"  DMI (dmi_kg_day, kg/dia):   min={dmi_numeric.min():.3f}  max={dmi_numeric.max():.3f}  "
          f"media={dmi_numeric.mean():.3f}")
    n_non_numeric_lw = df["lw_average"].notna().sum() - lw_numeric.notna().sum()
    n_non_numeric_dmi = df["dmi_kg_day"].notna().sum() - dmi_numeric.notna().sum()
    if n_non_numeric_lw or n_non_numeric_dmi:
        print(f"  (de las cuales no-numericas / '#VALUE!' / '-': lw={n_non_numeric_lw}, dmi={n_non_numeric_dmi})")

    print()
    print("-- Codigos crudos de 'estado fisiologico' (status_raw), tal cual aparecen (incluye ruido de formato) --")
    print(sorted(df["status_raw"].dropna().unique().tolist(), key=str))
    print("   (se observan variantes con espacios y combinaciones como 'B/L', 'N/P', 'P/L' -- no se ha")
    print("    normalizado ni interpretado su significado en este paso, solo se listan tal cual)")

    print()
    print("-- Codigos crudos de 'CLASS' (columna numerica de la hoja fuente, distinta de kenya_category) --")
    print(sorted(df["class_raw"].dropna().unique().tolist()))
    print("   El archivo no trae un diccionario/leyenda para estos codigos numericos; no se usan para el")
    print("   mapeo de categorias (Paso 4), que se basa en la hoja de origen (kenya_category).")

    print()
    print("=" * 100)
    print("3) HALLAZGO DE CALIDAD: DUPLICACION MASIVA DE FILAS EN LAS HOJAS FUENTE")
    print("=" * 100)
    print("Comparando (HH, ANIMAL_ID, periodo) dentro de cada hoja de peso/BCS/estado, la gran mayoria")
    print("de las filas comparten clave con al menos otra fila de la misma hoja. Dentro de cada grupo")
    print("duplicado, una parte tiene EXACTAMENTE los mismos valores (BCS/estado/peso) -- probable copia")
    print("y pegado accidental del bloque completo de datos (se confirmo ademas una fila de encabezado")
    print("repetida a la mitad de cada una de las 5 hojas, ej. fila 513 de 'FEMALES >2yrs') -- pero otra")
    print("parte de esos grupos tiene VALORES DISTINTOS para la misma clave, lo que sugiere que el numero")
    print("de caravana/ANIMAL_ID se reutiliza dentro de un mismo hogar cuando un animal se vende, muere o")
    print("es reemplazado. Esto no se puede resolver con las columnas disponibles.")
    print()
    for cat in df["kenya_category"].unique():
        sub = df[df["kenya_category"] == cat]
        grp = sub.groupby(["hh", "animal_id", "period"])
        sizes = grp.size()
        n_dup_groups = (sizes > 1).sum()
        conflicting = sum(
            1 for _, g in grp
            if len(g) > 1 and g[["bcs", "status_raw", "lw_average"]].drop_duplicates().shape[0] > 1
        )
        print(f"  {cat:32s} filas={len(sub):5d}  grupos_con_clave_repetida={n_dup_groups:5d}  "
              f"de_los_cuales_con_valores_en_conflicto={conflicting:4d}")
    print()
    print("Este hallazgo se trata en clean.py (Paso 3): duplicados exactos se eliminan; los grupos con")
    print("clave repetida y valores en conflicto se reportan explicitamente antes de decidir que hacer,")
    print("tal como fue pedido -- no se eliminan/resuelven de forma automatica y silenciosa.")


if __name__ == "__main__":
    report_raw_sheet_headers()
    report_long_table()
