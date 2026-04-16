from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from Faltas import (  # noqa: F401
    _excel_load,
    _norm_str,
    _normalize_for_lookup,
    _next_id,
    _resolve_col,
    _to_int,
    parse_departamento_municipio_sql,
    parse_departamento_sql,
    load_municipio_aliases,
    resolve_municipio_id,
    sql_escape,
    write_sql,
)


def _write_sql_iter(out_path: Path, statements: Iterable[str]) -> None:

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        wrote_any = False
        for stmt in statements:
            if stmt is None:
                continue
            s = str(stmt)
            if not s:
                continue
            f.write(s)
            if not s.endswith("\n"):
                f.write("\n")
            wrote_any = True
        if wrote_any:
            f.flush()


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

    y = _to_int(y_raw)
    m = _mes_to_num(m_raw)
    d = _to_int(d_raw)

    if y is None:
        y = 1900
    if m is None:
        m = 1
    if d is None or d < 1 or d > 31:
        d = 1

    return f"{y:04d}-{m:02d}-{d:02d}"


@dataclass(frozen=True)
class _DictItem:
    id: int
    display: str


def build_agraviados_inserts(
    xlsx_path: Path,
    out_dir: Path | None = None,
    sheet_name: str | int = 0,
    id_base: int = 1_000_000,
    tipo_denuncia_id: int = 8_000,
    limit_rows: int | None = None,
) -> dict[str, Path]:

    xlsx_path = Path(xlsx_path)
    if out_dir is None:
        out_dir = Path(__file__).resolve().parent.parent / "scripts" / "Violencia"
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

    col_nm_corre = _resolve_any("núm_corre", "num_corre", "nm_corre", "Nm_corre", "No_corre")

    col_ao_den = _resolve_any("año_denuncia", "ano_denuncia", "ao_denuncia")
    col_mes_den = _resolve_any("Reg_mes", "reg_mes", "mes_denuncia")
    col_dia_den = _resolve_any("día_denuncia", "dia_denuncia", "da_denuncia")
    col_hora_den = _resolve_any("hora_denuncia", "Hora_denuncia")

    col_ao_hecho = _resolve_any("año_hecho", "ano_hecho", "ao_hecho")
    col_mes_hecho = _resolve_any("mes_hecho", "Mes_hecho")
    col_dia_hecho = _resolve_any("día_hecho", "dia_hecho", "da_hecho")

    col_depto_hecho = _resolve_any("depto_ocu_hecho", "depto_hecho")
    col_muni_hecho = _resolve_any("mupio_ocu_hecho", "muni_ocu_hecho", "mupio_hecho", "municipio_hecho")
    col_zona_hecho = _resolve_any("zona_ocu_hecho", "zona_hecho")

    col_edad = _resolve_any("edad_agrav", "edad_agraviado", "edad")
    col_sexo = _resolve_any("sexo_agraviados", "sexo_agraviado", "sexo")
    col_cony = _resolve_any("est_conyugal", "estado_conyugal")

    col_delito = _resolve_any("delito_com", "delito")
    col_grupo_delito = _resolve_any("principales_delitos", "principal_delito", "grupo_delito")

    base = Path(__file__).resolve().parents[2]
    dicc_dir = base / "ScriptsFinales"
    dept_sql = dicc_dir / "Departamento_Municipio_inserts.sql"

    dept_map = parse_departamento_sql(dept_sql)
    muni_map = parse_departamento_municipio_sql(dept_sql)
    alias_map = load_municipio_aliases(base / "src" / "Diccionarios" / "municipio_aliases.csv")

    sexo_map: dict[str, _DictItem] = {}
    cony_map: dict[str, _DictItem] = {}
    used_sexo: set[int] = set()
    used_cony: set[int] = set()
    sexo_start = 15_000
    cony_start = 15_100

    def _ensure_dict(m: dict[str, _DictItem], used: set[int], start: int, raw_val) -> Optional[int]:
        s = _norm_str(raw_val)
        if not s:
            return None
        k = _normalize_for_lookup(s)
        if not k:
            return None
        if k not in m:
            m[k] = _DictItem(_next_id(used, start), s)
        return m[k].id

    for v in df[col_sexo].tolist():
        _ensure_dict(sexo_map, used_sexo, sexo_start, v)
    for v in df[col_cony].tolist():
        _ensure_dict(cony_map, used_cony, cony_start, v)

    dicc_sql: list[str] = []
    for _, it in sorted(sexo_map.items(), key=lambda x: x[1].id):
        dicc_sql.append(f"INSERT INTO Sexo (SexoID, Nombre) VALUES ({it.id}, {sql_escape(it.display)});")
    for _, it in sorted(cony_map.items(), key=lambda x: x[1].id):
        dicc_sql.append(
            f"INSERT INTO EstadoConyugal (EstadoConyugalID, Nombre) VALUES ({it.id}, {sql_escape(it.display)});"
        )

    grupo_delito_map: dict[str, tuple[int, str]] = {}
    tipo_delito_map: dict[tuple[str, str], tuple[int, str]] = {}
    used_grupo_delito: set[int] = set()
    used_tipo_delito: set[int] = set()
    grupo_delito_start = 20_000
    tipo_delito_start = 220_000

    for g_raw, d_raw in df[[col_grupo_delito, col_delito]].itertuples(index=False, name=None):
        g = _norm_str(g_raw)
        d = _norm_str(d_raw)
        if not g or not d:
            continue
        gk = _normalize_for_lookup(g)
        dk = _normalize_for_lookup(d)
        if not gk or not dk:
            continue

        if gk not in grupo_delito_map:
            gid = _next_id(used_grupo_delito, grupo_delito_start)
            grupo_delito_map[gk] = (gid, g)

        key = (gk, dk)
        if key not in tipo_delito_map:
            tid = _next_id(used_tipo_delito, tipo_delito_start)
            tipo_delito_map[key] = (tid, d)

    delitos_sql: list[str] = []
    for _, (gid, gname) in sorted(grupo_delito_map.items(), key=lambda x: x[1][0]):
        delitos_sql.append(f"INSERT INTO GrupoDelito (GrupoDelitoID, Nombre) VALUES ({gid}, {sql_escape(gname)});")

    for (gk, _), (tid, dname) in sorted(tipo_delito_map.items(), key=lambda x: x[1][0]):
        gid = grupo_delito_map[gk][0]
        delitos_sql.append(
            "INSERT INTO TipoDelito (TipoDelitoID, Nombre, GrupoDelitoID) "
            f"VALUES ({tid}, {sql_escape(dname)}, {gid});"
        )

    tipo_denuncia_sql = [
        "INSERT INTO TipoDenuncia (TipoDenunciaID, Nombre) "
        f"VALUES ({tipo_denuncia_id}, 'Hechos delictivos - Agraviados');"
    ]

    def _iter_personas() -> Iterable[str]:
        used: set[int] = set()
        next_fallback = id_base
        for row in df.itertuples(index=False):
            as_dict = row._asdict() if hasattr(row, "_asdict") else None  # not used
            break

        for nm, edad_raw, sexo_raw, cony_raw in df[[col_nm_corre, col_edad, col_sexo, col_cony]].itertuples(
            index=False, name=None
        ):
            nm_i = _to_int(nm)
            if nm_i is not None:
                pid = id_base + nm_i
            else:
                pid = _next_id(used, next_fallback)

            edad = _to_int(edad_raw)
            sexo_id = (sexo_map.get(_normalize_for_lookup(_norm_str(sexo_raw) or "")) or _DictItem(0, "")).id or None
            cony_id = (cony_map.get(_normalize_for_lookup(_norm_str(cony_raw) or "")) or _DictItem(0, "")).id or None

            yield (
                "INSERT INTO Persona (PersonaID, Edad, SexoID, EstadoConyugalID) VALUES ("
                f"{pid}, {edad if edad is not None else 'NULL'}, "
                f"{sexo_id if sexo_id is not None else 'NULL'}, "
                f"{cony_id if cony_id is not None else 'NULL'}"
                ");"
            )

    def _iter_hechos() -> Iterable[str]:
        used: set[int] = set()
        next_fallback = id_base

        for (
            nm,
            y_h,
            m_h,
            d_h,
            dept_raw,
            muni_raw,
            zona_raw,
            grupo_raw,
            delito_raw,
        ) in df[
            [
                col_nm_corre,
                col_ao_hecho,
                col_mes_hecho,
                col_dia_hecho,
                col_depto_hecho,
                col_muni_hecho,
                col_zona_hecho,
                col_grupo_delito,
                col_delito,
            ]
        ].itertuples(index=False, name=None):
            nm_i = _to_int(nm)
            if nm_i is not None:
                hid = id_base + nm_i
            else:
                hid = _next_id(used, next_fallback)

            fecha = _shape_date(y_h, m_h, d_h)

            dept_id: Optional[int] = None
            dep_s = _norm_str(dept_raw)
            if dep_s:
                dept_id = int(dep_s) if dep_s.isdigit() else dept_map.get(_normalize_for_lookup(dep_s))

            muni_id = resolve_municipio_id(muni_raw, muni_map, alias_map)
            zona = _to_int(zona_raw)

            g = _norm_str(grupo_raw)
            d = _norm_str(delito_raw)
            tipo_delito_id: Optional[int] = None
            if g and d:
                gk = _normalize_for_lookup(g)
                dk = _normalize_for_lookup(d)
                tipo_delito_id = (tipo_delito_map.get((gk, dk)) or (None, ""))[0]

            yield (
                "INSERT INTO HechoDelictivo (HechoDelictivoID, Zona, Fecha, InfractorID, DepartamentoID, TipoDelitoID, MunicipioID) VALUES ("
                f"{hid}, {zona if zona is not None else 'NULL'}, {sql_escape(fecha)}, NULL, "
                f"{dept_id if dept_id is not None else 'NULL'}, "
                f"{tipo_delito_id if tipo_delito_id is not None else 'NULL'}, "
                f"{muni_id if muni_id is not None else 'NULL'}"
                ");"
            )

    def _iter_denuncias() -> Iterable[str]:
        used: set[int] = set()
        next_fallback = id_base

        for (
            nm,
            y_d,
            m_d,
            d_d,
            hora_raw,
            muni_raw,
        ) in df[[col_nm_corre, col_ao_den, col_mes_den, col_dia_den, col_hora_den, col_muni_hecho]].itertuples(
            index=False, name=None
        ):
            nm_i = _to_int(nm)
            if nm_i is not None:
                did = id_base + nm_i
                pid = id_base + nm_i
                hid = id_base + nm_i
            else:
                did = _next_id(used, next_fallback)
                pid = did
                hid = did

            fecha = _shape_date(y_d, m_d, d_d)
            hora = _to_int(hora_raw)
            muni_id = resolve_municipio_id(muni_raw, muni_map, alias_map)

            yield (
                "INSERT INTO Denuncia (DenunciaID, Fecha, Hora, DenuncianteID, HechoDelictivoID, TipoDenunciaID, MunicipioID) VALUES ("
                f"{did}, {sql_escape(fecha)}, {hora if hora is not None else 'NULL'}, {pid}, {hid}, {tipo_denuncia_id}, "
                f"{muni_id if muni_id is not None else 'NULL'}"
                ");"
            )

    out_paths: dict[str, Path] = {}

    p0 = out_dir / "Agraviados_Diccionarios_inserts.sql"
    write_sql(p0, dicc_sql)
    out_paths["diccionarios"] = p0

    p1 = out_dir / "Agraviados_GrupoDelito_TipoDelito_inserts.sql"
    write_sql(p1, delitos_sql)
    out_paths["delitos"] = p1

    p2 = out_dir / "Agraviados_TipoDenuncia_inserts.sql"
    write_sql(p2, tipo_denuncia_sql)
    out_paths["tipo_denuncia"] = p2


    p4 = out_dir / "Agraviados_Persona_inserts.sql"
    _write_sql_iter(p4, _iter_personas())
    out_paths["personas"] = p4

    p5 = out_dir / "Agraviados_HechoDelictivo_inserts.sql"
    _write_sql_iter(p5, _iter_hechos())
    out_paths["hechos"] = p5

    p6 = out_dir / "Agraviados_Denuncia_inserts.sql"
    _write_sql_iter(p6, _iter_denuncias())
    out_paths["denuncias"] = p6

    return out_paths


if __name__ == "__main__":
    import argparse

    base = Path(__file__).resolve().parents[2]
    default_xlsx = (
        base
        / "Datos"
        / "Violencia"
        / "Hechos-Delicitivos"
        / "Agraviados"
        / "20240528163342pWf6BcBWj8taVS3Q3mRKxgDsvwPejgH8.xlsx"
    )

    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", type=Path, default=default_xlsx)
    ap.add_argument("--limit", type=int, default=None, help="Optional: process only first N rows (for testing)")
    args = ap.parse_args()

    out = build_agraviados_inserts(args.xlsx, limit_rows=args.limit)
    for k, p in out.items():
        print(f"{k}: {p}")
