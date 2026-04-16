import csv
import json
import re
import unicodedata
from pathlib import Path
from typing import Optional

import pandas as pd

def sql_escape(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float) and pd.isna(v):
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"

def bool_sql(v) -> str:
    return "TRUE" if bool(v) else "FALSE"

def date_sql(v) -> str:
    return "NULL" if v is None or (isinstance(v, float) and pd.isna(v)) else f"DATE {sql_escape(v)}"

def time_sql(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "NULL"
    s = str(v)
    if "." in s:
        s = s.split(".", 1)[0]
    return f"CAST({sql_escape(s)} AS TIME)"

def write_sql(out_path: Path, statements: list[str]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(statements) + ("\n" if statements else ""), encoding="utf-8")

def _norm_str(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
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

def parse_departamento_municipio_sql(sql_path: Path) -> dict:
    if not sql_path.exists():
        raise FileNotFoundError(f"Departamento/Municipio SQL not found: {sql_path}")

    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+Municipio\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )

    mapping: dict = {}
    for m in pattern.finditer(text):
        mid = int(m.group(1))
        raw_name = m.group(2).replace("''", "'")
        key = _normalize_for_lookup(raw_name)
        if key:
            mapping[key] = mid
    return mapping

def parse_enfermedad_inserts(sql_path: Path) -> tuple[dict[str, int], int]:
    text = Path(sql_path).read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+EnfermedadID\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,\s*'((?:[^']|'')*)'\s*,",
        re.IGNORECASE,
    )
    m: dict[str, int] = {}
    max_id = 0
    for hit in pattern.finditer(text):
        eid = int(hit.group(1))
        codigo = hit.group(3).replace("''", "'").strip()
        if codigo:
            m[codigo] = eid
            if eid > max_id:
                max_id = eid
    return m, max_id

def parse_grupoetario_inserts(sql_path: Path) -> tuple[dict[str, int], int]:
    text = Path(sql_path).read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+GrupoEtario\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,",
        re.IGNORECASE,
    )
    m: dict[str, int] = {}
    max_id = 0
    for hit in pattern.finditer(text):
        gid = int(hit.group(1))
        nombre = hit.group(2).replace("''", "'").strip()
        if nombre:
            key = _normalize_for_lookup(nombre)
            m[key] = gid
            if gid > max_id:
                max_id = gid
    return m, max_id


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

        key_name = _normalize_for_lookup(raw_name)
        if key_name:
            name_map[key_name] = gid
        tuple_map[(start_months, end_months)] = gid

        if gid > max_id:
            max_id = gid

    return name_map, tuple_map, max_id

def sexo_to_id(v) -> Optional[int]:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, (int, float)) and not pd.isna(v):
        try:
            n = int(v)
            return n if n in (1, 2) else None
        except Exception:
            return None
    s = str(v).strip().casefold()
    if s in {"m", "masculino"}:
        return 1
    if s in {"f", "femenino"}:
        return 2
    if s.isdigit():
        n = int(s)
        return n if n in (1, 2) else None
    return None


def parse_grupo_etario(label: str):
    s = _norm_str(label)
    if not s:
        return None
    low = s.lower()

    def to_months(num_str: str, unit: str) -> int:
        unit = unit.lower()
        if unit.startswith("m"):
            return int(num_str)
        return int(num_str) * 12

    if re.search(r"<\s*1\s*mes", low) or re.match(r"^<\s*1\s*mes", low):
        return 0, 1, True

    tokens = re.findall(r"(\d{1,3})\s*(m|mes|meses|a|ano|años|años?)", low)
    plus = "+" in low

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

    m = re.search(r"(\d{1,3})\s*a\s*\+", low)
    if m:
        start = int(m.group(1)) * 12
        return start, None, False

    m = re.search(r"(\d{1,3})", low)
    if m:
        start = int(m.group(1)) * 12
        return start, None, False

    return None

COL_ANIO: Optional[str] = None
COL_DEPTO: Optional[str] = None
COL_MUNI: Optional[str] = None
COL_CIE10: Optional[str] = None
COL_DX: Optional[str] = None
COL_GRUPO_ETARIO: Optional[str] = None
COL_SEXO: Optional[str] = None
COL_CANTIDAD: Optional[str] = None

def _normalize_col_key(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.casefold()
    s = re.sub(r"[^a-z0-9]", "", s)
    return s

def _resolve_required_columns(df: pd.DataFrame) -> None:
    global COL_ANIO, COL_DEPTO, COL_MUNI, COL_CIE10, COL_DX, COL_GRUPO_ETARIO, COL_SEXO, COL_CANTIDAD

    norm_to_actual = {}
    for c in df.columns:
        norm_to_actual[_normalize_col_key(c)] = c

    def pick(want: str) -> str:
        k = _normalize_col_key(want)
        col = norm_to_actual.get(k)
        if col is None:
            raise KeyError(f"No existe la columna '{want}'. Existe: {list(df.columns)}")
        return col

    COL_ANIO = pick("Año")
    COL_DEPTO = pick("Departamento")
    COL_MUNI = pick("Municipio")
    COL_CIE10 = pick("CIE-10")
    COL_DX = pick("Diagnóstico")
    COL_GRUPO_ETARIO = pick("Grupo Etario")
    COL_SEXO = pick("Sexo")
    COL_CANTIDAD = pick("Casos")

def load_morbilidad(path: Path) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"No se encontró el archivo de morbilidad: {p}")

    if p.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(p, engine="openpyxl")

    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
        enc = "utf-8-sig"
    except Exception:
        text = raw.decode("latin1", errors="ignore")
        enc = "latin1"

    header = text.splitlines()[0] if text else ""
    preferred_sep = ";" if header.count(";") >= header.count(",") else ","

    try:
        df = pd.read_csv(
            p,
            sep=preferred_sep,
            encoding=enc,
            engine="c",
            dtype=str,
        )
        df.columns = [str(c).strip() for c in df.columns]
        return df
    except Exception:
        pass

    # 2) fallback tolerante: engine python pero sin interpretar comillas (maneja comillas rotas)
    try:
        df = pd.read_csv(
            p,
            sep=preferred_sep,
            encoding=enc,
            engine="python",
            on_bad_lines="skip",
            dtype=str,
            quoting=csv.QUOTE_NONE,
            escapechar="\\",
        )
        df.columns = [str(c).strip() for c in df.columns]
        return df
    except Exception as e:
        raise RuntimeError(f"Could not parse CSV {p!s}. Last error: {e}")

def build_enfermedades(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[tuple[str, str], int]]:
    cie_col = "CIE-10"
    dx_col = "Diagnóstico"

    tmp = df[[cie_col, dx_col]].copy()
    tmp["Codigo"] = tmp[cie_col].map(_norm_str)
    tmp["Nombre"] = tmp[dx_col].map(_norm_str)
    tmp = tmp.dropna(subset=["Codigo", "Nombre"]).drop_duplicates()

    tmp = tmp.sort_values(["Codigo", "Nombre"], kind="mergesort").reset_index(drop=True)
    tmp["EnfermedadID"] = (tmp.index + 1).astype("int64")

    key_to_id = {(r.Codigo, r.Nombre): int(r.EnfermedadID) for r in tmp.itertuples(index=False)}
    out = tmp[["EnfermedadID", "Nombre", "Codigo"]]
    return out, key_to_id

def build_grupos_etarios(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    ge_col = "Grupo Etario"

    labels = df[[ge_col]].copy().rename(columns={ge_col: "Nombre"})
    labels["Nombre"] = labels["Nombre"].map(_norm_str)
    labels = labels.dropna().drop_duplicates()

    parsed = []
    for name in labels["Nombre"].tolist():
        p = parse_grupo_etario(name)
        if p is None:
            continue
        parsed.append(p)

    ge = pd.DataFrame(parsed, columns=["Nombre", "EdadInicio", "EdadFin", "EsMeses"]).drop_duplicates()
    ge = ge.sort_values(["EsMeses", "EdadInicio", "EdadFin", "Nombre"], kind="mergesort").reset_index(drop=True)
    ge["GrupoEtarioID"] = (ge.index + 1).astype("int64")

    name_to_id = {r.Nombre: int(r.GrupoEtarioID) for r in ge.itertuples(index=False)}
    out = ge[["GrupoEtarioID", "Nombre", "EdadInicio", "EdadFin", "EsMeses"]]
    return out, name_to_id

def build_enfermedades_incremental(
    df: pd.DataFrame,
    existing_by_codigo: dict[str, int],
    start_after_id: int,
) -> tuple[pd.DataFrame, dict[str, int], list[str]]:
    cie_col = COL_CIE10
    dx_col = COL_DX

    tmp = df[[cie_col, dx_col]].copy()
    tmp["Codigo"] = tmp[cie_col].map(_norm_str)
    tmp["Nombre"] = tmp[dx_col].map(_norm_str)
    tmp = tmp.dropna(subset=["Codigo", "Nombre"]).drop_duplicates()

    tmp = tmp.sort_values(["Codigo", "Nombre"], kind="mergesort").reset_index(drop=True)

    codigo_to_id = dict(existing_by_codigo)
    new_rows = []
    next_id = start_after_id + 1

    for r in tmp.itertuples(index=False):
        codigo = r.Codigo
        nombre = r.Nombre
        if codigo in codigo_to_id:
            continue
        codigo_to_id[codigo] = next_id
        new_rows.append((next_id, nombre, codigo))
        next_id += 1

    df_new = pd.DataFrame(new_rows, columns=["EnfermedadID", "Nombre", "Codigo"])
    sql_new = []
    for rr in df_new.itertuples(index=False):
        sql_new.append(
            "INSERT INTO EnfermedadID (EnfermedadID, Nombre, Codigo, VectorID) VALUES "
            f"({int(rr.EnfermedadID)}, {sql_escape(rr.Nombre)}, {sql_escape(rr.Codigo)}, NULL);"
        )

    return df_new, codigo_to_id, sql_new

def build_grupoetario_incremental(
    df: pd.DataFrame,
    existing_by_nombre: dict,
    existing_by_tuple: dict,
    start_after_id: int,
) -> tuple[pd.DataFrame, dict, list[str]]:
    if "Grupo Etario" in df.columns:
        ge_col = "Grupo Etario"
    else:
        candidates = {_normalize_col_key(c): c for c in df.columns}
        ge_col = candidates.get("grupo etario") or candidates.get("grupo_etario") or candidates.get("grupoetario") or next((c for k, c in candidates.items() if k.startswith("grupo")), None)
    if ge_col is None:
        return pd.DataFrame([], columns=["GrupoEtarioID", "Nombre", "EdadInicio", "EdadFin", "EsMeses"]), dict(existing_by_nombre), []

    labels = df[ge_col].map(_norm_str).dropna().drop_duplicates().tolist()
    name_map = dict(existing_by_nombre)
    tuple_map = dict(existing_by_tuple)
    next_id = start_after_id + 1

    new_rows = []
    sql_new = []
    for name in labels:
        if not name:
            continue
        key_name = _normalize_for_lookup(name)
        if key_name in name_map:
            continue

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
            edad_fin_sql = "NULL" if end_m is None else int(end_m)
            es_meses_sql = "TRUE"
        else:
            edad_inicio_sql = int(start_m // 12)
            edad_fin_sql = "NULL" if end_m is None else int(end_m // 12)
            es_meses_sql = "FALSE"

        tuple_map[tuple_key] = gid
        name_map[key_name] = gid
        new_rows.append((gid, name, int(edad_inicio_sql), (None if edad_fin_sql == "NULL" else int(edad_fin_sql)), es_meses_sql == "TRUE"))

        sql_new.append(
            "INSERT INTO GrupoEtario (GrupoEtarioID, Nombre, EdadInicio, EdadFin, EsMeses) VALUES "
            f"({int(gid)}, {sql_escape(name)}, {int(edad_inicio_sql)}, {edad_fin_sql if edad_fin_sql == 'NULL' else int(edad_fin_sql)}, {es_meses_sql});"
        )

    df_new = pd.DataFrame(new_rows, columns=["GrupoEtarioID", "Nombre", "EdadInicio", "EdadFin", "EsMeses"])
    return df_new, name_map, sql_new

def load_municipio_aliases(path: Path) -> dict:
    alias_map = {}
    try:
        if not path.exists():
            return {}
        df_alias = pd.read_csv(path, dtype=str, keep_default_na=False)
        cols = {c.strip().casefold(): c for c in df_alias.columns}
        a_col = cols.get("alias")
        c_col = cols.get("canonical") or cols.get("canonico") or cols.get("canonical_name")
        if not a_col or not c_col:
            return {}
        for _, r in df_alias.iterrows():
            a = r[a_col].strip()
            c = r[c_col].strip()
            if not a or not c:
                continue
            alias_map[_normalize_for_lookup(a)] = _normalize_for_lookup(c)
    except Exception:
        return {}
    return alias_map

def find_unresolved_municipios(df: pd.DataFrame, municipio_map: dict, mun_col: str, alias_map: dict) -> list[str]:
    unresolved = set()
    if mun_col not in df.columns:
        return []
    for raw in df[mun_col].dropna().astype(str).map(str.strip):
        if raw == "":
            continue
        if raw.isdigit():
            continue
        key = _normalize_for_lookup(raw)
        if key in municipio_map:
            continue
        canon_key = alias_map.get(key)
        if canon_key and canon_key in municipio_map:
            continue
        unresolved.add(raw)
    return sorted(unresolved)

def build_censo_inserts(
    df: pd.DataFrame,
    enfermedad_codigo_map: dict[str, int],
    grupo_etario_map: dict[str, int],
    municipio_map: dict,
    alias_map: dict,
    start_after_id: int = 0,
) -> list[str]:
    year_col = COL_ANIO
    cant_col = COL_CANTIDAD
    cie_col = COL_CIE10
    ge_col = None

    if "Grupo Etario" in df.columns:
        ge_col = "Grupo Etario"
    else:
        try:
            ge_col = _resolve_col(df, "grupoetario")
        except KeyError:
            ge_col = next((c for c in df.columns if _normalize_col_key(c).startswith("grupo")), None)

    ge_col = ge_col
    mun_col = COL_MUNI
    dx_col = COL_DX

    stmts = []
    next_id = start_after_id + 1

    for _, row in df.iterrows():
        year = row.get(year_col)
        cant = row.get(cant_col)
        cie = _norm_str(row.get(cie_col))
        dx = _norm_str(row.get(dx_col))
        ge_name = _norm_str(row.get(ge_col)) if ge_col else None

        if pd.isna(year) or pd.isna(cant) or not cie or not ge_name:
            continue

        try:
            year_int = int(year)
            cant_int = int(cant)
        except Exception:
            continue

        enf_id = enfermedad_codigo_map.get(cie)
        ge_key = _normalize_for_lookup(ge_name)
        ge_id = grupo_etario_map.get(ge_key)

        if enf_id is None:
            continue

        if ge_id is None:
            ge_id = 10

        mun_raw = row.get(mun_col)
        mun_id = None
        if mun_raw is not None and not (isinstance(mun_raw, float) and pd.isna(mun_raw)):
            mstr = str(mun_raw).strip()
            if mstr.isdigit():
                mun_id = int(mstr)
            else:
                key = _normalize_for_lookup(mstr)
                mun_id = municipio_map.get(key)
                if mun_id is None:
                    canon_key = alias_map.get(key)
                    if canon_key:
                        mun_id = municipio_map.get(canon_key)
                    if mun_id is None:
                        alt = re.sub(r"\s*\(.*\)\s*$", "", mstr).strip()
                        if alt != mstr:
                            alt_key = _normalize_for_lookup(alt)
                            mun_id = municipio_map.get(alt_key) or municipio_map.get(alias_map.get(alt_key, ""))

        if mun_id is None:
            continue

        sexo_id = 2

        stmts.append(
            "INSERT INTO Censo (CensoID, \"Año\", CantidadCasos, SexoID, MunicipioID, TipoCensoID, EnfermedadID, GrupoEtarioID) VALUES "
            f"({next_id}, {year_int}, {cant_int}, {int(sexo_id)}, {int(mun_id)}, 5, {int(enf_id)}, {int(ge_id)});"
        )
        next_id += 1

    return stmts

def parse_censo_max_id(sql_path: Path) -> int:

    p = Path(sql_path)
    if not p.exists():
        return 0
    text = p.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+Censo\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,",
        re.IGNORECASE,
    )
    max_id = 0
    for m in pattern.finditer(text):
        try:
            cid = int(m.group(1))
            if cid > max_id:
                max_id = cid
        except Exception:
            continue
    return max_id

project_root = Path(__file__).resolve().parents[2]
data_dir = project_root / "Datos" / "Salud" / "Enfermedades_Cronicas_2020-2024"
scripts_dir = project_root / "src" / "scripts" / "Salud"
scripts_dir.mkdir(parents=True, exist_ok=True)

morbilidad_file = data_dir / "mec-2024-departamento-municipio.csv"

scripts_final_mun = project_root / "ScriptsFinales" / "Departamento_Municipio_inserts.sql"
municipio_map = parse_departamento_municipio_sql(scripts_final_mun)

aliases_file = project_root / "src" / "Diccionarios" / "municipio_aliases.csv"
municipio_alias_map = load_municipio_aliases(aliases_file)

scripts_final_enf = project_root / "ScriptsFinales" / "EnfermedadID_inserts.sql"
scripts_final_ge = project_root / "ScriptsFinales" / "GrupoEtario_inserts.sql"
enf_existing, enf_max = parse_enfermedad_inserts(scripts_final_enf)
ge_existing_by_nombre, ge_existing_by_tuple, ge_max = parse_grupoetario_inserts_full(scripts_final_ge)

df_morb = load_morbilidad(morbilidad_file)
_resolve_required_columns(df_morb)

df_enf_new, enf_codigo_map, sql_enf_new = build_enfermedades_incremental(df_morb, enf_existing, enf_max)
df_ge_new, ge_nombre_map, sql_ge_new = build_grupoetario_incremental(
    df_morb,
    ge_existing_by_nombre,
    ge_existing_by_tuple,
    ge_max,
)

START_CENSO_ID: Optional[int] = 769481

existing_censo_sql = scripts_dir / "Censo_inserts.sql"
censo_max = parse_censo_max_id(existing_censo_sql)

if START_CENSO_ID is not None:
    censo_max = int(START_CENSO_ID) - 1

sql_censo = build_censo_inserts(
    df_morb,
    enf_codigo_map,
    ge_nombre_map,
    municipio_map,
    municipio_alias_map,
    start_after_id=censo_max,
)

write_sql(scripts_dir / "EnfermedadID_inserts_new.sql", sql_enf_new)
write_sql(scripts_dir / "GrupoEtario_inserts_new.sql", sql_ge_new)
write_sql(scripts_dir / "Censo_Cronico_2024_inserts.sql", sql_censo)

print(f"Morbilidad neonatal: {morbilidad_file}")
print(f"Nuevas Enfermedades: {len(df_enf_new)} | Nuevos GruposEtarios: {len(df_ge_new)} | Censo: {len(sql_censo)}")
print(f"Scripts en: {scripts_dir}")
