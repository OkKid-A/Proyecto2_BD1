from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from Faltas import (  # noqa: F401
    _excel_load,
    _norm_str,
    _normalize_for_lookup,
    _next_id,
    _resolve_col,
    _to_int,
    load_municipio_aliases,
    parse_departamento_municipio_sql,
    resolve_municipio_id,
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


def _sexo_to_id(v) -> Optional[int]:
    s = _norm_str(v)
    if not s:
        return None
    k = _normalize_for_lookup(s)
    if k in {"mujer", "femenino", "f"}:
        return 2
    if k in {"hombre", "masculino", "m"}:
        return 1
    return None


@dataclass(frozen=True)
class _EvalNecroItem:
    tipo_eval_necro_id: int
    display: str


def build_necropsias_inserts(
    xlsx_path: Path,
    out_dir: Path | None = None,
    sheet_name: str | int = 0,
    id_base: int = 5_000_000,
    tipo_eval_necro_start: int = 40_000,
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
    col_y = _resolve_any("año_ing", "ano_ing", "ao_ing")
    col_m = _resolve_any("mes_ing", "Mes_ing")
    col_d = _resolve_any("día_ing", "dia_ing", "da_ing")

    col_muni = _resolve_any("mupio_ocu", "muni_ocu", "municipio_ocu", "municipio")

    col_edad = _resolve_any("edad_per", "edad")
    col_sexo = _resolve_any("sexo_per", "sexo")

    col_causa = _resolve_any("causa_muerte", "causa")

    base = Path(__file__).resolve().parents[2]
    dicc_dir = base / "ScriptsFinales"
    dept_mun_sql = dicc_dir / "Departamento_Municipio_inserts.sql"

    mun_map = parse_departamento_municipio_sql(dept_mun_sql)
    alias_map = load_municipio_aliases(base / "src" / "Diccionarios" / "municipio_aliases.csv")

    eval_map: dict[str, _EvalNecroItem] = {}
    used_tipo_eval: set[int] = set()

    for raw in df[col_causa].tolist():
        s = _norm_str(raw)
        if not s:
            continue
        k = _normalize_for_lookup(s)
        if not k:
            continue
        if k not in eval_map:
            eval_map[k] = _EvalNecroItem(tipo_eval_necro_id=_next_id(used_tipo_eval, tipo_eval_necro_start), display=s)

    eval_sql: list[str] = []
    for _, it in sorted(eval_map.items(), key=lambda x: x[1].tipo_eval_necro_id):
        eval_sql.append(
            f"INSERT INTO EvalNecropsia (TipoEvalNecroID, Nombre) VALUES ({it.tipo_eval_necro_id}, {sql_escape(it.display)});"
        )

    def _iter_personas() -> Iterable[str]:
        used: set[int] = set()
        for nm_raw, edad_raw, sexo_raw in df[[col_nm, col_edad, col_sexo]].itertuples(index=False, name=None):
            nm = _to_int(nm_raw)
            pid = (id_base + nm) if nm is not None else _next_id(used, id_base)

            edad = _to_int(edad_raw)
            sexo_id = _sexo_to_id(sexo_raw)

            yield (
                "INSERT INTO Persona (PersonaID, Edad, SexoID) VALUES ("
                f"{pid}, {edad if edad is not None else 'NULL'}, {sexo_id if sexo_id is not None else 'NULL'}"
                ");"
            )

    def _iter_necropsias() -> Iterable[str]:
        used: set[int] = set()
        for nm_raw, y_raw, m_raw, d_raw, muni_raw, causa_raw in df[
            [col_nm, col_y, col_m, col_d, col_muni, col_causa]
        ].itertuples(index=False, name=None):
            nm = _to_int(nm_raw)
            nid = (id_base + nm) if nm is not None else _next_id(used, id_base)
            pid = (id_base + nm) if nm is not None else nid

            fecha = _shape_date(y_raw, m_raw, d_raw)
            muni_id = resolve_municipio_id(muni_raw, mun_map, alias_map)

            c = _norm_str(causa_raw)
            tipo_eval_necro_id: Optional[int] = None
            if c:
                tipo_eval_necro_id = (
                    eval_map.get(_normalize_for_lookup(c)) or _EvalNecroItem(0, "")
                ).tipo_eval_necro_id or None

            if tipo_eval_necro_id is None:
                tipo_eval_necro_id = next(iter(eval_map.values())).tipo_eval_necro_id if eval_map else tipo_eval_necro_start

            yield (
                "INSERT INTO Necropsia (NecropsiaID, TipoEvalNecroID, Fecha, PersonaID, MunicipioID) VALUES ("
                f"{nid}, {tipo_eval_necro_id}, {sql_escape(fecha)}, {pid}, {muni_id if muni_id is not None else 'NULL'}"
                ");"
            )

    out_paths: dict[str, Path] = {}

    p0 = out_dir / "Necropsias_EvalNecropsia_inserts.sql"
    write_sql(p0, eval_sql)
    out_paths["eval_necropsia"] = p0

    p1 = out_dir / "Necropsias_Persona_inserts.sql"
    _write_sql_iter(p1, _iter_personas())
    out_paths["personas"] = p1

    p2 = out_dir / "Necropsias_Necropsia_inserts.sql"
    _write_sql_iter(p2, _iter_necropsias())
    out_paths["necropsias"] = p2

    return out_paths


if __name__ == "__main__":
    import argparse

    base = Path(__file__).resolve().parents[2]
    default_xlsx = (
        base
        / "Datos"
        / "Violencia"
        / "Hechos-Delicitivos"
        / "Necropsias"
        / "20240528163210puPW7O9wJalS7I9yToxkpQLgLwNElAny.xlsx"
    )

    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", type=Path, default=default_xlsx)
    ap.add_argument("--limit", type=int, default=None, help="Optional: process only first N rows")
    args = ap.parse_args()

    out = build_necropsias_inserts(args.xlsx, limit_rows=args.limit)
    for k, p in out.items():
        print(f"{k}: {p}")
