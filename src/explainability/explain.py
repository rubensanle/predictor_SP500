"""Explicabilidad de las predicciones.

- Importancia GLOBAL: media de |SHAP| (GBM, TreeExplainer) o |coeficiente estandarizado × desviación|
  (modelos lineales) sobre una muestra reciente del entrenamiento.
- Explicación LOCAL: contribuciones SHAP (GBM) o coef·(x−media)/desv (lineales) de una predicción.

Las contribuciones describen cómo usa el MODELO cada variable; no son relaciones causales.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from src.features.catalog import label
from src.models.factory import GBM, LINEAR, ModelAdapter


def _linear_parts(adapter: ModelAdapter):
    pipe = adapter.model
    imputer, scaler, model = pipe.named_steps["impute"], pipe.named_steps["scale"], pipe.named_steps["model"]
    coef = model.coef_.ravel()
    return imputer, scaler, coef


def local_contributions(adapter: ModelAdapter, X: pd.DataFrame) -> pd.DataFrame:
    """Contribuciones por variable para cada fila de X (en unidades del margen del modelo)."""
    X = X[adapter.feature_names]
    if adapter.name in GBM:
        import shap

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            explainer = shap.TreeExplainer(adapter.model)
            vals = explainer.shap_values(X)
        if isinstance(vals, list):  # clasificadores antiguos devuelven [clase0, clase1]
            vals = vals[1]
        vals = np.asarray(vals)
        if vals.ndim == 3:
            vals = vals[:, :, 1]
        return pd.DataFrame(vals, index=X.index, columns=adapter.feature_names)
    if adapter.name in LINEAR:
        imputer, scaler, coef = _linear_parts(adapter)
        z = scaler.transform(imputer.transform(X))
        return pd.DataFrame(z * coef, index=X.index, columns=adapter.feature_names)
    return pd.DataFrame(index=X.index)


def global_importance(adapter: ModelAdapter, X_sample: pd.DataFrame, top: int = 20) -> list[dict]:
    contrib = local_contributions(adapter, X_sample)
    if contrib.empty:
        return []
    imp = contrib.abs().mean().sort_values(ascending=False)
    total = imp.sum() or 1.0
    return [{"feature": f, "label": label(f), "importance": float(v), "share": float(v / total)}
            for f, v in imp.head(top).items()]


def save_importance_figure(panels: list[tuple[str, list[dict]]], title: str, out, top: int = 10) -> None:
    """Figura de importancia global (una columna por modelo) para la documentación."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    panels = [(t, gi) for t, gi in panels if gi]
    if not panels:
        return
    fig, axes = plt.subplots(1, len(panels), figsize=(6.5 * len(panels), 4.2), squeeze=False)
    for ax, (t, gi) in zip(axes[0], panels):
        d = pd.DataFrame(gi).head(top).iloc[::-1]
        ax.barh(d["label"], d["share"], color="#2a6f97")
        ax.set_title(t, fontsize=10)
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.tick_params(axis="y", labelsize=8)
        ax.grid(axis="x", alpha=0.3)
    fig.suptitle(title + " (uso de variables por el modelo; no implica causalidad)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def top_factors(adapter: ModelAdapter, x_row: pd.DataFrame, k: int = 5) -> list[dict]:
    """Principales factores de UNA predicción, con dirección del efecto en lenguaje sencillo."""
    contrib = local_contributions(adapter, x_row)
    if contrib.empty:
        return []
    c = contrib.iloc[0]
    order = c.abs().sort_values(ascending=False).index[:k]
    out = []
    for f in order:
        v = float(c[f])
        if abs(v) < 1e-12:
            continue
        out.append({"feature": f, "label": label(f), "value": float(x_row.iloc[0][f]) if pd.notna(
            x_row.iloc[0][f]) else None, "contribution": v,
                    "direction": "al alza" if v > 0 else "a la baja"})
    return out
