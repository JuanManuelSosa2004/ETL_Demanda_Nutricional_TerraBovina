"""Particionado train/test para entrenamiento (NO entrena ni evalua ningun modelo).

Agrupa por hogar (`hh`) para que ningun hogar aparezca a la vez en train y en
test -- ver la discusion sobre "hogar ya visto": sin esto, la validacion
queda optimista/poco confiable porque el modelo podria aprender patrones
especificos de un hogar en vez de la relacion peso/categoria -> DMI.
Ademas estratifica aproximadamente por categoria_terrabovina, para que
ningun fold se quede sin representacion de las categorias minoritarias
(Toro, Novillo).

Usa sklearn.model_selection.StratifiedGroupKFold (confirmado con el usuario).
"""
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from .features import GROUP_COLUMN, STRATIFY_COLUMN

DEFAULT_N_SPLITS = 5
DEFAULT_RANDOM_STATE = 42


def make_cv_folds(meta, n_splits: int = DEFAULT_N_SPLITS, random_state: int = DEFAULT_RANDOM_STATE):
    """Devuelve una lista de (train_idx, test_idx), uno por fold.

    `meta` es el dataframe de metadata devuelto por features.build_feature_matrix
    (necesita las columnas GROUP_COLUMN='hh' y STRATIFY_COLUMN='categoria_terrabovina').
    """
    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
    groups = meta[GROUP_COLUMN]
    y_strat = meta[STRATIFY_COLUMN]
    return list(sgkf.split(meta, y_strat, groups=groups))


def make_holdout_split(meta, n_splits: int = DEFAULT_N_SPLITS, random_state: int = DEFAULT_RANDOM_STATE):
    """Usa el primer fold de un StratifiedGroupKFold como test set (holdout);
    el resto de folds combinados como train. Devuelve (train_idx, test_idx)."""
    folds = make_cv_folds(meta, n_splits=n_splits, random_state=random_state)
    train_idx, test_idx = folds[0]
    return train_idx, test_idx


def assert_no_household_leakage(meta, train_idx, test_idx) -> None:
    """Chequeo de integridad: ningun hogar deberia aparecer en train Y test."""
    hh_train = set(meta.iloc[train_idx][GROUP_COLUMN])
    hh_test = set(meta.iloc[test_idx][GROUP_COLUMN])
    overlap = hh_train & hh_test
    if overlap:
        raise AssertionError(f"Hogares presentes en train y test a la vez (leakage): {overlap}")


def report_split(meta, train_idx, test_idx) -> None:
    print("=" * 100)
    print("SPLIT HOLDOUT AGRUPADO POR HOGAR (hh), ESTRATIFICADO POR CATEGORIA")
    print("=" * 100)
    assert_no_household_leakage(meta, train_idx, test_idx)
    print("Chequeo de integridad OK: ningun hogar aparece en train y test a la vez.\n")

    print(f"Filas train: {len(train_idx)}  |  Filas test: {len(test_idx)}")
    print(f"Hogares train: {meta.iloc[train_idx]['hh'].nunique()}  |  "
          f"Hogares test: {meta.iloc[test_idx]['hh'].nunique()}\n")

    print("-- Distribucion de categoria_terrabovina: train vs test --")
    train_dist = meta.iloc[train_idx][STRATIFY_COLUMN].value_counts(normalize=True).rename("train_%")
    test_dist = meta.iloc[test_idx][STRATIFY_COLUMN].value_counts(normalize=True).rename("test_%")
    comparison = pd.concat([train_dist, test_dist], axis=1) * 100
    print(comparison.round(1).to_string())


def report_cv_folds(meta, folds) -> None:
    print("=" * 100)
    print(f"VALIDACION CRUZADA: {len(folds)} FOLDS AGRUPADOS POR HOGAR (hh)")
    print("=" * 100)
    for i, (train_idx, test_idx) in enumerate(folds, start=1):
        assert_no_household_leakage(meta, train_idx, test_idx)
        print(f"  fold {i}: train={len(train_idx):4d} filas / {meta.iloc[train_idx]['hh'].nunique():3d} hogares "
              f"| test={len(test_idx):4d} filas / {meta.iloc[test_idx]['hh'].nunique():3d} hogares")
    print("\nChequeo de integridad OK en los", len(folds), "folds: ningun hogar se repite entre train y test.")


if __name__ == "__main__":
    from .features import build_feature_matrix, load_processed_dataset

    raw = load_processed_dataset()
    X, y, meta, _ = build_feature_matrix(raw)

    folds = make_cv_folds(meta)
    report_cv_folds(meta, folds)
    print()

    train_idx, test_idx = make_holdout_split(meta)
    report_split(meta, train_idx, test_idx)
