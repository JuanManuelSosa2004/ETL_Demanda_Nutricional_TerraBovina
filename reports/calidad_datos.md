# Reporte de calidad de datos -- TerraBovina / DMI (fuente Bomet, Kenya)

Dataset fuente: "Animal performance and feed characteristics data used to estimate the IPCC Tier 2 enteric methane emissions for smallholder livestock systems in Bomet, Kenya" (Mendeley). Se usa unicamente el archivo/hojas de Activity data (peso vivo, condicion corporal, estado fisiologico, categoria edad/sexo, DMI); no se usa la informacion de Feedbasket.

## 1. Filas: original vs. final

- Filas en la tabla larga cruda (post reacomodo del Paso 1, antes de cualquier limpieza): **9496**
- Filas en el dataset final exportado: **3840**
- Proporcion descartada: **59.6%**

## 2. Motivo y cantidad de filas descartadas en cada paso

| Paso | Filas antes | Filas despues | Descartadas | Motivo |
|---|---|---|---|---|
| coercion_numerica | 9496 | 9496 | 0 | no elimina filas; convierte a NaN 1670 valores de texto invalido en peso_vivo_kg y 0 en dmi_kg_dia |
| duplicados_exactos | 9496 | 5584 | 3912 | filas identicas en hh+animal_id+periodo+peso+BCS+estado+DMI (copia/pegado en la hoja fuente) |
| claves_en_conflicto_desambiguadas | 5584 | 5584 | 0 | 2118 filas comparten (animal_id, periodo) con valores distintos; no se eliminan, se desambigua el id y se marcan en _qa_id_ambiguo |
| sin_peso_o_dmi | 5584 | 3927 | 1657 | se eliminan filas con peso_vivo_kg y/o dmi_kg_dia faltante (no se imputan). faltaban: peso=1157, dmi=1498 |
| terneros_0_a_3.5_meses | 3927 | 3844 | 83 | excluye 83 filas de terneros con edad estimada al periodo < 3.5 meses (rumen no desarrollado); edad_al_periodo = edad_base + (periodo-1)*3, supuesto porque el archivo no trae edad por periodo |
| imputacion_bcs_estado | 3844 | 3844 | 0 | ver detalle por categoria en imputation_log |
| deteccion_outliers | 3844 | 3844 | 0 | marcadas (no eliminadas): peso fuera de (15, 900)kg=0, DMI fuera de (0.2, 20)kg/dia=4, DMI%peso fuera de (0.5, 6.0)%=9 |
| eliminacion_outliers_invalidos | 3844 | 3840 | 4 | elimina 4 filas con DMI fuera de (0.2, 20) kg/dia (DMI negativo o >20 kg/dia, biologicamente imposible). Las demas filas marcadas como outlier (DMI%peso fuera de rango tipico) se conservan, solo quedan flaggeadas |

## 3. Imputacion de condicion corporal / estado fisiologico

Regla aplicada: se imputa (mediana para condicion corporal, moda para estado fisiologico) SOLO si el faltante de esa columna dentro de su categoria es menor a 10%; si es mayor o igual, se deja nula.

- condicion_corporal / Adult females (>2 years): 6.6% faltante (<10%) -> imputado con mediana=np.float64(2.5) (114 filas)
- condicion_corporal / Heifers (1-2 years): 53.4% faltante (>=10%) -> NO se imputa, se deja nulo
- condicion_corporal / Young Males (1-2 years): 56.7% faltante (>=10%) -> NO se imputa, se deja nulo
- condicion_corporal / Adult males (>2 years): 45.2% faltante (>=10%) -> NO se imputa, se deja nulo
- condicion_corporal / Calves (<1 year, both sexes): 77.1% faltante (>=10%) -> NO se imputa, se deja nulo
- estado_fisiologico / Adult females (>2 years): 6.6% faltante (<10%) -> imputado con moda='L' (114 filas)
- estado_fisiologico / Heifers (1-2 years): 56.0% faltante (>=10%) -> NO se imputa, se deja nulo
- estado_fisiologico / Young Males (1-2 years): 58.5% faltante (>=10%) -> NO se imputa, se deja nulo
- estado_fisiologico / Adult males (>2 years): 45.2% faltante (>=10%) -> NO se imputa, se deja nulo
- estado_fisiologico / Calves (<1 year, both sexes): 80.1% faltante (>=10%) -> NO se imputa, se deja nulo

## 4. Distribucion de filas por categoria mapeada (TerraBovina)

| Categoria TerraBovina | Categoria Kenia (origen) | Filas |
|---|---|---|
| Vaca | Adult females (>2 years) | 1724 |
| Vaquilla | Heifers (1-2 years) | 777 |
| Novillo | Young Males (1-2 years) | 282 |
| Toro | Adult males (>2 years) | 241 |
| Ternero/Ternera | Calves (<1 year, both sexes) | 816 |
| **Total** | | **3840** |

## 5. Estadisticas descriptivas

### General

- Peso vivo (kg): n=3840, media=203.32, desvio=102.96, min=19.60, max=595.50
- Condicion corporal (BCS): n=2527, media=2.60, desvio=0.41, min=1.50, max=4.50
- DMI (kg/dia): n=3840, media=4.83, desvio=2.72, min=0.59, max=19.51

### Por categoria TerraBovina

| Categoria | Peso vivo (kg) | Condicion corporal | DMI (kg/dia) |
|---|---|---|---|
| Vaca | n=1724, media=280.20, desvio=66.28, min=79.10, max=525.20 | n=1724, media=2.63, desvio=0.42, min=1.50, max=4.50 | n=1724, media=6.61, desvio=2.69, min=1.04, max=19.51 |
| Vaquilla | n=777, media=175.36, desvio=64.07, min=54.60, max=412.80 | n=362, media=2.64, desvio=0.42, min=2.00, max=4.50 | n=777, media=3.94, desvio=1.50, min=1.17, max=9.78 |
| Novillo | n=282, media=140.25, desvio=40.71, min=59.50, max=278.90 | n=122, media=2.52, desvio=0.33, min=1.50, max=3.50 | n=282, media=3.62, desvio=1.05, min=1.68, max=6.44 |
| Toro | n=241, media=261.56, desvio=85.14, min=97.00, max=595.50 | n=132, media=2.62, desvio=0.36, min=2.00, max=3.50 | n=241, media=5.10, desvio=1.95, min=1.98, max=12.64 |
| Ternero/Ternera | n=816, media=72.09, desvio=34.04, min=19.60, max=235.90 | n=187, media=2.34, desvio=0.29, min=2.00, max=3.00 | n=816, media=2.24, desvio=1.13, min=0.59, max=10.35 |

## 6. Outliers detectados y tratamiento

Rangos plausibles usados para deteccion (no se eliminan filas automaticamente por esto, salvo el caso explicitado abajo): peso vivo (15, 900) kg, DMI absoluto (0.2, 20) kg/dia, DMI como % del peso vivo (0.5, 6.0)%.

- **Eliminadas (4 filas, ya reflejado en el paso `eliminacion_outliers_invalidos` de la tabla anterior)**: DMI negativo o mayor a 20 kg/dia -- biologicamente imposible, confirmado y decidido explicitamente antes de eliminar.
- **Conservadas pero marcadas** (columna `outlier_dmi_pct_bw`=7, `outlier_peso`=0 en el dataset final): DMI fuera del 0.5-6.0% del peso vivo. La mayoria son terneros con intake alto relativo a su peso (5 de 7 filas), lo cual es biologicamente esperable en animales en crecimiento y no se considera un error -- se dejan en el dataset, solo flaggeadas para que quien entrene el modelo pueda filtrarlas si lo prefiere.

## 7. Limitaciones

- **Sistema productivo distinto**: el dataset proviene de ganaderia de pequena escala (smallholder) en Bomet, Kenya, con manejo, genetica (razas cebuinas/cruzas) y alimentacion muy distintos de la ganaderia extensiva de pastizales de Argentina que TerraBovina busca modelar. Los rangos de peso vivo y DMI observados pueden no ser representativos de razas o sistemas de cria argentinos.
- **Sin variables climaticas**: el dataset no incluye temperatura, precipitacion, humedad ni indices de estres calorico, factores que inciden en el consumo de materia seca.
- **Sin variables de calidad de forraje**: se excluyo deliberadamente el archivo Feedbasket Information (calidad/disponibilidad de pastura); las unicas variables de forraje presentes en el archivo de activity data (DMD, GE) son constantes por zona agroecologica y periodo, no por animal, y no se incorporaron al dataset.
- **Identificador de animal parcialmente ambiguo**: un 37% de las filas finales (columna `id_ambiguo=True`) comparten (HH, ANIMAL_ID, periodo) con otra fila de valores distintos en la hoja fuente, lo que sugiere reuso del numero de caravana dentro del hogar tras venta/muerte/reemplazo de un animal. Cada fila sigue siendo una observacion valida de peso/condicion/DMI, pero la trazabilidad longitudinal por animal individual no es confiable para estas filas.
- **'Vaca Vieja/Descarte/CUT' sin distincion**: se mapea todo a 'Vaca' por falta de marcador fisiologico en la fuente (ver Paso 4).
- **Sexo de terneros sin distinguir**: no hay columna de sexo en el archivo fuente; 'Ternero/Ternera' queda unificado.
- **Edad de terneros al periodo, aproximada**: la exclusion de terneros <3.5 meses usa una edad estimada (edad base + 3 meses por periodo transcurrido) porque el archivo no trae edad medida en cada periodo, solo una edad base al inicio del estudio.
- **Duplicacion masiva en la fuente**: casi la mitad de las filas crudas eran copias exactas (ver Paso 1 y paso `duplicados_exactos`), lo que redujo el volumen final de forma significativa; no se pudo confirmar con el equipo que genero el dataset si esto fue un error de carga o si refleja dos lotes de medicion distintos.

## 8. Revision de limitaciones de cara a la preparacion para el entrenamiento

Esta seccion se agrega despues de una discusion puntual sobre como el dataset debe
particionarse y featurizarse para entrenar (ver `src/model_prep/`), sin haber entrenado
todavia ningun modelo. Amplia/actualiza la seccion 7 con lo que se decidio en esa etapa.

- **Independencia de observaciones (clustering por hogar y por animal)**: las 3840 filas
  finales corresponden a solo **1639 animales unicos** (68% de los animales aparecen en 2 a
  4 filas, una por periodo) y a solo **131 hogares** (mediana 24 filas por hogar, hasta 100
  filas de un mismo hogar). Un split aleatorio por fila filtraria el mismo animal/hogar a
  train y test, inflando artificialmente cualquier metrica de validacion. Se decidio
  particionar de forma agrupada por `hh` (household), no por fila ni solo por animal —
  implementado y verificado sin fugas en `src/model_prep/split.py` (`StratifiedGroupKFold`,
  5 folds, estratificacion aproximada por `categoria_terrabovina`). Este es un problema de
  *validez de la medicion*, distinto de la limitacion de dominio (Kenia vs. Argentina): aun
  evaluando "correctamente" dentro del dataset keniano, esa metrica sigue sin informar la
  generalizacion a un establecimiento argentino nunca visto.
- **Cobertura real de BCS / estado fisiologico**: solo la categoria "Vaca" tiene faltante
  bajo (6.6%, imputado en el Paso 3). El resto de categorias tiene entre 45% y 80% de
  faltante. Se decidio usar estas dos variables **unicamente para la categoria Vaca**
  (`src/model_prep/features.py::restrict_bcs_estado_to_categoria`), forzando a nulo su valor
  en las demas categorias (2116 de 3840 filas) aunque el dato crudo existiera, para no
  introducirle al modelo una senial parcial y desigualmente disponible entre categorias.
- **Ruido de formato en estado_fisiologico**: los codigos crudos (N, L, P, B y combinaciones
  como B/L, N/P, P/L) tenian variantes de espacios/mayusculas. Se normalizo el texto
  (`normalize_estado_fisiologico`) sin reinterpretar su significado ni resolver las
  combinaciones. Este paso encontro ademas un caso no detectado en el Paso 3: una fila con
  `estado_fisiologico = ' '` (un espacio), que no contaba como nulo para pandas y por lo
  tanto no habia entrado en el calculo de faltantes ni en la regla de imputacion del Paso 3;
  tras normalizar, correctamente pasa a ser nula.
- **Identificadores excluidos de las features**: `animal_id`, `hh` y `kenya_category` se
  usan solo para trazabilidad/agrupamiento (nunca como input del modelo), y
  `dmi_pct_peso_vivo` se excluye explicitamente por ser fuga de target (se calcula a partir
  del propio DMI). `periodo`/fechas tambien quedan fuera de las features por ser especificos
  del calendario de recoleccion en Kenia, sin mapeo confiable a estaciones en Argentina.
- **Conclusion pendiente para la proxima etapa**: ni el split agrupado ni la restriccion de
  features resuelven la limitacion de fondo (sistema productivo distinto, sin variables
  climaticas ni de forraje, sin datos argentinos). Lo que si garantizan es que, cuando se
  entrene y evalue un modelo sobre este dataset, la metrica reportada va a ser una medicion
  honesta de que tan bien generaliza dentro del contexto keniano — que es la base minima
  necesaria antes de discutir si esa performance es suficiente o si hace falta sumar una
  fuente de datos local.
