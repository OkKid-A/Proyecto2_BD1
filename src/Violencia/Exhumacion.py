from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

from Faltas import (  # noqa: F401
    _excel_load,
    _norm_str,
    _normalize_for_lookup,
    _resolve_col,
    _to_int,
    parse_departamento_sql,
    sql_escape,
    write_sql,
)


def _write_sql_iter(out_path: Path, statements: Iterable[str]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for stmt in statements:
            if not stmt:
                continue
            s = str(stmt)
            f.write(s)
            if not s.endswith("\n"):
                f.write("\n")


def _mes_to_num(mes_raw) -> Optional[int]:
    mes = _norm_str(mes_raw)
    if not mes:
        return None
    if mes.isdigit():
        v = int(mes)
        return v if 1 <= v <= 12 else None
    k = _normalize_for_lookup(mes)
    month_map = {
        "enero": 1,
        "febrero": 2,
        "marzo": 3,
        "abril": 4,
        "mayo": 5,
        "junio": 6,
        "julio": 7,
        "agosto": 8,
        "septiembre": 9,
        "setiembre": 9,
        "octubre": 10,
        "noviembre": 11,
        "diciembre": 12,
    }
    return month_map.get(k)


def _shape_date(y_raw, m_raw, d_raw) -> str:
    y = _to_int(y_raw) or 1900
    m = _mes_to_num(m_raw) or 1
    d = _to_int(d_raw) or 1

    if d < 1 or d > 31:
        d = 1
    if m < 1 or m > 12:
        m = 1

    return f"{y:04d}-{m:02d}-{d:02d}"


def build_exhumaciones_inserts(
    xlsx_path: Path,
    out_dir: Path | None = None,
    sheet_name: str | int = 0,
    id_base: int = 6_000_000,
    limit_rows: int | None = None,
) -> dict[str, Path]:

    xlsx_path = Path(xlsx_path)
    if out_dir is None:
        out_dir = Path(__file__).resolve().parent.parent / "scripts" / "Violencia"
    assert out_dir is not None
    out_dir = Path(out_dir)

    df = _excel_load(xlsx_path, sheet_name=sheet_name)
    if limit_rows is not None:
        df = df.head(int(limit_rows)).copy()

    def _resolve_any(*wants: str) -> str:
        for w in wants:
            try:
                return _resolve_col(df, w)
            except KeyError:
                continue
        return _resolve_col(df, wants[0])

    col_nm = _resolve_any("núm_corre", "num_corre", "nm_corre")
    col_y = _resolve_any("año_ocu", "ano_ocu", "ao_ocu")
    col_m = _resolve_any("mes_ocu", "Mes_ocu")
    col_d = _resolve_any("día_ocu", "dia_ocu", "da_ocu")
    col_depto = _resolve_any("depto_ocu", "depto")

    base = Path(__file__).resolve().parents[2]
    dept_sql = base / "ScriptsFinales" / "Departamento_Municipio_inserts.sql"
    dept_map = parse_departamento_sql(dept_sql)

    def _iter_exhumaciones() -> Iterable[str]:
        used: set[int] = set()
        next_fallback = id_base

        for nm_raw, y_raw, m_raw, d_raw, dept_raw in df[[col_nm, col_y, col_m, col_d, col_depto]].itertuples(
            index=False, name=None
        ):
            nm = _to_int(nm_raw)
            if nm is not None:
                eid = id_base + nm
            else:
                while next_fallback in used:
                    next_fallback += 1
                eid = next_fallback
                used.add(eid)

            fecha = _shape_date(y_raw, m_raw, d_raw)

            dept_id = None
            dep_s = _norm_str(dept_raw)
            if dep_s:
                dept_id = int(dep_s) if dep_s.isdigit() else dept_map.get(_normalize_for_lookup(dep_s))

            yield (
                "INSERT INTO Exhumacion (ExhumacionID, Fecha, DepartamentoID) VALUES ("
                f"{eid}, {sql_escape(fecha)}, {dept_id if dept_id is not None else 'NULL'}"
                ");"
            )

    out_paths: dict[str, Path] = {}

    p0 = out_dir / "Exhumaciones_Exhumacion_inserts.sql"
    _write_sql_iter(p0, _iter_exhumaciones())
    out_paths["exhumaciones"] = p0

    return out_paths


if __name__ == "__main__":
    import argparse

    base = Path(__file__).resolve().parents[2]
    default_xlsx = (
        base
        / "Datos"
        / "Violencia"
        / "Hechos-Delicitivos"
        / "Exhumaciones"
        / "20240528163020xWnoL8XOFWtEdaj6FS3AtmzgpEXyVyB8.xlsx"
    )

    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", type=Path, default=default_xlsx)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    out = build_exhumaciones_inserts(args.xlsx, limit_rows=args.limit)
    for k, p in out.items():
        print(f"{k}: {p}")

