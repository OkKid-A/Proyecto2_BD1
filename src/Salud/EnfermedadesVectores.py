import csv
import re
import unicodedata
from pathlib import Path
from typing import Optional, List

import pandas as pd

ENFERMEDAD_ID = 618
START_CENSO_ID: Optional[int] = 591665

def _norm_str(v):
    if v is None:
        return None
    if isinstance(v, float) and pd.isna(v):
        return None
    s = str(v).strip()
    if s == "" or s.lower() in {"ignorado", "ignorada"}:
        return None
    return s

def _normalize_for_lookup(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s

def _normalize_col_key(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.casefold()
    s = re.sub(r"[^a-z0-9]", "", s)
    if s == "ano":
        return "anio"
    return s

def load_morbilidad(path: Path) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(p, engine="openpyxl")
    sample = p.read_bytes()[: 32 * 1024]
    try:
        sample_text = sample.decode("utf-8")
        enc = "utf-8"
    except Exception:
        sample_text = sample.decode("latin1", errors="ignore")
        enc = "latin1"
    sep = None
    try:
        sniff = csv.Sniffer()
        dialect = sniff.sniff(sample_text, delimiters=[",", ";", "\t", "|"])
        sep = dialect.delimiter
    except Exception:
        sep = ";" if ";" in sample_text else ","
    df = pd.read_csv(p, sep=sep, encoding=enc, engine="python", on_bad_lines="skip")
    df.columns = [str(c).strip() for c in df.columns]
    return df

def sexo_to_id(v) -> Optional[int]:
    if v is None:
        return None
    s = str(v).strip().casefold()
    if s in {"m", "masculino", "masculino"}:
        return 1
    if s in {"f", "femenino", "femenino"}:
        return 2
    if s.isdigit():
        n = int(s)
        return n if n in (1, 2) else None
    return None

def parse_departamento_municipio_sql(sql_path: Path) -> dict:
    if not sql_path.exists():
        return {}
    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+Municipio\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'",
        re.IGNORECASE,
    )
    mapping = {}
    for m in pattern.finditer(text):
        mid = int(m.group(1))
        raw_name = m.group(2).replace("''", "'").strip()
        key = _normalize_for_lookup(raw_name)
        if key:
            mapping[key] = mid
    return mapping

def load_municipio_aliases(path: Path) -> dict:
    if not path.exists():
        return {}
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    cols = {c.strip().casefold(): c for c in df.columns}
    a = cols.get("alias")
    c = cols.get("canonical") or cols.get("canonico") or cols.get("canonical_name")
    if not a or not c:
        return {}
    out = {}
    for _, r in df.iterrows():
        a_val = str(r[a]).strip()
        c_val = str(r[c]).strip()
        if a_val and c_val:
            out[_normalize_for_lookup(a_val)] = _normalize_for_lookup(c_val)
    return out

def parse_grupoetario_inserts(sql_path: Path) -> dict:
    if not sql_path.exists():
        return {}
    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+GrupoEtario\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'",
        re.IGNORECASE,
    )
    m = {}
    for hit in pattern.finditer(text):
        gid = int(hit.group(1))
        nombre = hit.group(2).replace("''", "'").strip()
        if nombre:
            key = _normalize_for_lookup(nombre)
            m[key] = gid
    return m

def parse_grupoetario_inserts_full(sql_path: Path) -> tuple[dict, dict, int]:

    if not sql_path.exists():
        return {}, {}, 0
    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+GrupoEtario\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,\s*([0-9]+)\s*,\s*(NULL|\d+)\s*,\s*(TRUE|FALSE)\s*\)\s*;",
        re.IGNORECASE,
    )
    name_map = {}
    tuple_map = {}
    max_id = 0
    for hit in pattern.finditer(text):
        gid = int(hit.group(1))
        raw_name = hit.group(2).replace("''", "'").strip()
        edad_inicio_raw = int(hit.group(3))
        edad_fin_raw = None if hit.group(4).upper() == "NULL" else int(hit.group(4))
        es_meses = True if hit.group(5).upper() == "TRUE" else False

        if es_meses:
            start_months = edad_inicio_raw
            end_months = edad_fin_raw
        else:
            start_months = edad_inicio_raw * 12
            end_months = None if edad_fin_raw is None else edad_fin_raw * 12

        key = _normalize_for_lookup(raw_name)
        if key:
            name_map[key] = gid
        tuple_map[(start_months, end_months)] = gid

        if gid > max_id:
            max_id = gid

    return name_map, tuple_map, max_id

def parse_grupo_etario(label: str):
    s = _norm_str(label)
    if not s:
        return None
    low = s.lower()

    if re.search(r"<\s*1\s*mes", low):
        return 0, 1, True

    tokens = re.findall(r"(\d{1,3})\s*(m|mes|a|años|ano|años?)", low)
    plus = "+" in low

    def to_months(num_str: str, unit: str) -> int:
        unit = unit.lower()
        if unit.startswith("m"):
            return int(num_str)
        return int(num_str) * 12

    if len(tokens) >= 2:
        start = to_months(tokens[0][0], tokens[0][1])
        end = to_months(tokens[1][0], tokens[1][1])
        es_meses = any(t[1].lower().startswith("m") for t in tokens[:2])
        return start, end, es_meses

    if len(tokens) == 1:
        start = to_months(tokens[0][0], tokens[0][1])
        es_meses = tokens[0][1].lower().startswith("m")
        if plus:
            return start, None, es_meses
        return start, None, es_meses

    m = re.search(r"(\d{1,3})\s*a\s*\+", low.replace(" ", ""))
    if m:
        start = int(m.group(1)) * 12
        return start, None, False

    m = re.search(r"(\d{1,3})", low)
    if m:
        start = int(m.group(1)) * 12
        return start, None, False

    return None

def build_grupoetario_incremental(
    df: pd.DataFrame,
    existing_by_nombre: dict[str, int],
    existing_by_tuple: dict[tuple, int],
    start_after_id: int,
) -> tuple[list[str], dict[str, int], dict[tuple, int]]:

    candidates = {_normalize_col_key(c): c for c in df.columns}
    ge_col = candidates.get("grupoetario") or candidates.get("grupo_etario") or next((c for k, c in candidates.items() if k.startswith("grupo")), None)
    if ge_col is None:
        return [], dict(existing_by_nombre), dict(existing_by_tuple)

    labels = df[ge_col].map(_norm_str).dropna().drop_duplicates().tolist()
    name_map = dict(existing_by_nombre)
    tuple_map = dict(existing_by_tuple)
    next_id = start_after_id + 1

    sql_new = []
    for name in labels:
        if not name:
            continue
        key_name = _normalize_for_lookup(name)
        if key_name in name_map:
            continue  # already known by name

        parsed = parse_grupo_etario(name)
        if parsed is None:
            start_m, end_m, es_meses = 0, None, False
        else:
            start_m, end_m, es_meses = parsed

        tuple_key = (int(start_m), None if end_m is None else int(end_m))

        if tuple_key in tuple_map:
            gid = tuple_map[tuple_key]
            name_map[key_name] = gid
            continue

        gid = next_id
        next_id += 1


        if es_meses:
            edad_inicio_sql = int(start_m)
            edad_fin_sql = ("NULL" if end_m is None else int(end_m))
            es_meses_sql = "TRUE"
        else:
            edad_inicio_sql = int(start_m // 12)
            edad_fin_sql = "NULL" if end_m is None else int(end_m // 12)
            es_meses_sql = "FALSE"

        tuple_map[tuple_key] = gid
        name_map[key_name] = gid

        sql_new.append(
            "INSERT INTO GrupoEtario (GrupoEtarioID, Nombre, EdadInicio, EdadFin, EsMeses) VALUES "
            f"({int(gid)}, {sql_escape(name)}, {int(edad_inicio_sql)}, {edad_fin_sql if edad_fin_sql == 'NULL' else int(edad_fin_sql)}, {es_meses_sql});"
        )

    return sql_new, name_map, tuple_map

def sql_escape(v) -> str:
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"

def _resolve_col(df: pd.DataFrame, want_norm_key: str) -> str:
    norm_to_actual = {_normalize_col_key(c): c for c in df.columns}
    want = _normalize_col_key(want_norm_key)
    col = norm_to_actual.get(want)
    if col is None:
        raise KeyError(f"Missing required column '{want_norm_key}'. Found: {list(df.columns)}")
    return col

def build_censo_inserts(
    df: pd.DataFrame,
    municipio_map: dict,
    alias_map: dict,
    grupo_map: dict,
    enfermedad_id: int,
    start_after_id: int = 0,
) -> list[str]:
    anio_col = _resolve_col(df, "anio")
    mun_col = _resolve_col(df, "municipio")
    ge_col = None
    try:
        ge_col = _resolve_col(df, "grupoetario")
    except KeyError:
        ge_col = next((c for c in df.columns if _normalize_col_key(c).startswith("grupo")), None)
    sexo_col = next((c for c in df.columns if _normalize_col_key(c) in ("sexo",)), None)
    casos_col = next((c for c in df.columns if _normalize_col_key(c) in ("casos","cantidad")), None)
    if not sexo_col or not casos_col:
        raise KeyError("No tiene las columnas necesarias")

    stmts = []
    next_id = start_after_id + 1
    for _, row in df.iterrows():
        year = row.get(anio_col)
        mun_raw = row.get(mun_col)
        ge_raw = _norm_str(row.get(ge_col)) if ge_col else None
        sexo_raw = row.get(sexo_col)
        casos = row.get(casos_col)

        try:
            year_int = int(str(year).strip())
            casos_int = int(str(casos).strip())
        except Exception:
            continue

        mun_id = None
        if mun_raw is not None:
            mstr = str(mun_raw).strip()
            if mstr.isdigit():
                mun_id = int(mstr)
            else:
                key = _normalize_for_lookup(mstr)
                mun_id = municipio_map.get(key)
                if mun_id is None:
                    canon = alias_map.get(key)
                    if canon:
                        mun_id = municipio_map.get(canon)
        if mun_id is None:
            continue

        sexo_id = sexo_to_id(sexo_raw) or 2

        ge_id = None
        if ge_raw:
            key = _normalize_for_lookup(ge_raw)
            ge_id = grupo_map.get(key)
        if ge_id is None:
            continue

        stmt = (
            "INSERT INTO Censo (CensoID, \"Año\", CantidadCasos, SexoID, MunicipioID, TipoCensoID, EnfermedadID, GrupoEtarioID) VALUES "
            f"({next_id}, {year_int}, {casos_int}, {int(sexo_id)}, {int(mun_id)}, 4, {int(enfermedad_id)}, {int(ge_id)});"
        )
        stmts.append(stmt)
        next_id += 1

    return stmts

def write_sql(out_path: Path, statements: List[str]) -> None:

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(statements) + ("\n" if statements else ""), encoding="utf-8")

project_root = Path(__file__).resolve().parents[2]
csv_path = project_root / "Datos" / "Salud" / "Enfermedades transmitidas por vectores" / "enfermedades-transmitidas-por-vectores-2012-al-2024-zika.csv"
out_path = Path(__file__).resolve().parent.parent / "scripts" / "Salud"
out_path.mkdir(parents=True, exist_ok=True)

scripts_final_mun = project_root / "ScriptsFinales" / "Departamento_Municipio_inserts.sql"
municipio_map = parse_departamento_municipio_sql(scripts_final_mun)
aliases_file = project_root / "src" / "Diccionarios" / "municipio_aliases.csv"
alias_map = load_municipio_aliases(aliases_file)

scripts_final_ge = project_root / "ScriptsFinales" / "GrupoEtario_inserts.sql"
grupo_map_existing, grupo_tuple_existing, ge_max = parse_grupoetario_inserts_full(scripts_final_ge)

start_after_ge = ge_max

df = load_morbilidad(csv_path)
df.columns = [str(c).strip() for c in df.columns]

sql_ge_new, grupo_map_updated, grupo_tuple_updated = build_grupoetario_incremental(df, grupo_map_existing, grupo_tuple_existing, start_after_ge)
if sql_ge_new:
    write_sql(out_path / "GrupoEtario_inserts_new.sql", sql_ge_new)

grupo_map = grupo_map_updated

scripts_final_censo = project_root / "ScriptsFinales" / "Censo_inserts.sql"
start_after = 0
if scripts_final_censo.exists():
    text = scripts_final_censo.read_text(encoding="utf-8", errors="ignore")
    m = re.findall(r"INSERT\s+INTO\s+Censo\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,", text, re.IGNORECASE)
    if m:
        start_after = max(int(x) for x in m)

if START_CENSO_ID is not None:
    start_after = int(START_CENSO_ID) - 1

sql_stmts = build_censo_inserts(df, municipio_map, alias_map, grupo_map, enfermedad_id=ENFERMEDAD_ID, start_after_id=start_after)
outfile = out_path / "Censo_VectorZika_inserts.sql"
outfile.write_text("\n".join(sql_stmts) + ("\n" if sql_stmts else ""), encoding="utf-8")

print(outfile, "->", len(sql_stmts), "generados")
