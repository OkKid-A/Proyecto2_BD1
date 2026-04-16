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

    raw = s
    low = s.lower()

    m = re.search(r"(\d+)\s*(?:-|a)\s*(\d+)\s*mes", low)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return (raw, a, b, True)

    m = re.search(r"(\d+)\s*mes", low)
    if "menor" in low and m:
        b = int(m.group(1))
        return (raw, 0, b, True)

    if "menor" in low and ("año" in low or "anos" in low or "años" in low):
        m = re.search(r"menor\s*de\s*(\d+)", low)
        if m:
            b = int(m.group(1)) - 1
            return (raw, 0, max(b, 0), False)

    m = re.search(r"(\d+)\s*y\s*m[aá]s", low)
    if m:
        a = int(m.group(1))
        return (raw, a, None, False)

    m = re.search(r"(\d+)\s*(?:-|a)\s*(\d+)", low)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return (raw, a, b, False)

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
    COL_CANTIDAD = pick("Casos")

    COL_SEXO = None

def load_morbilidad(path: Path) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"No se encontró el archivo de morbilidad: {p}")

    if p.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(p, engine="openpyxl")

    sample = p.read_bytes()[: 32 * 1024]
    sample_text = None
    try:
        sample_text = sample.decode("utf-8")
        bytes_encoding = "utf-8"
    except Exception:
        try:
            sample_text = sample.decode("latin1")
            bytes_encoding = "latin1"
        except Exception:
            sample_text = None
            bytes_encoding = "utf-8"

    detected_sep: Optional[str] = None
    if sample_text:
        try:
            sniff = csv.Sniffer()
            dialect = sniff.sniff(sample_text, delimiters=[",", ";", "\t", "|"])
            detected_sep = dialect.delimiter
        except Exception:
            detected_sep = None

    candidates = [detected_sep] if detected_sep else []
    candidates += [",", ";", "\t", "|"]

    last_err = None
    for sep in [c for c in candidates if c]:
        try:
            read_kwargs = {
                "sep": sep,
                "encoding": bytes_encoding,
                "engine": "python",
                "on_bad_lines": "skip",
            }
            df = pd.read_csv(p, **read_kwargs)
            df.columns = [str(c).strip() for c in df.columns]
            return df
        except Exception as e:
            last_err = e

    try:
        df = pd.read_csv(p, encoding=bytes_encoding, engine="python", on_bad_lines="skip")
        df.columns = [str(c).strip() for c in df.columns]
        return df
    except Exception as e:
        last_err = e

    raise RuntimeError(f"Could not parse CSV {p!s}. Last error: {last_err}")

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
    existing_by_nombre: dict[str, int],
    start_after_id: int,
) -> tuple[pd.DataFrame, dict[str, int], list[str]]:
    ge_col = COL_GRUPO_ETARIO

    labels = df[[ge_col]].copy().rename(columns={ge_col: "Nombre"})
    labels["Nombre"] = labels["Nombre"].map(_norm_str)
    labels = labels.dropna().drop_duplicates()

    parsed = []
    for name in labels["Nombre"].tolist():
        key = _normalize_for_lookup(name)
        if key in existing_by_nombre:
            continue
        p = parse_grupo_etario(name)
        if p is None:
            continue
        parsed.append(p)

    ge = pd.DataFrame(parsed, columns=["Nombre", "EdadInicio", "EdadFin", "EsMeses"]).drop_duplicates()
    ge = ge.sort_values(["EsMeses", "EdadInicio", "EdadFin", "Nombre"], kind="mergesort").reset_index(drop=True)

    nombre_to_id = dict(existing_by_nombre)
    next_id = start_after_id + 1
    new_rows = []
    for r in ge.itertuples(index=False):
        key = _normalize_for_lookup(r.Nombre)
        nombre_to_id[key] = next_id
        new_rows.append((next_id, r.Nombre, int(r.EdadInicio), r.EdadFin, bool(r.EsMeses)))
        next_id += 1

    df_new = pd.DataFrame(new_rows, columns=["GrupoEtarioID", "Nombre", "EdadInicio", "EdadFin", "EsMeses"])
    sql_new = []
    for rr in df_new.itertuples(index=False):
        edad_fin = "NULL" if rr.EdadFin is None or (isinstance(rr.EdadFin, float) and pd.isna(rr.EdadFin)) else int(rr.EdadFin)
        sql_new.append(
            "INSERT INTO GrupoEtario (GrupoEtarioID, Nombre, EdadInicio, EdadFin, EsMeses) VALUES "
            f"({int(rr.GrupoEtarioID)}, {sql_escape(rr.Nombre)}, {int(rr.EdadInicio)}, {edad_fin}, {bool_sql(rr.EsMeses)});"
        )

    return df_new, nombre_to_id, sql_new

def load_municipio_aliases(path: Path) -> dict:
    alias_map = {}

    try:
        df_alias = pd.read_csv(path, dtype=str, keep_default_na=False)
        cols = {c.strip().casefold(): c for c in df_alias.columns}
        a_col = cols.get("alias")
        c_col = cols.get("canonico")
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

def build_censo_inserts(
    df: pd.DataFrame,
    enfermedad_codigo_map: dict[str, int],
    grupo_etario_map: dict[str, int],
    municipio_map: dict,
    alias_map: dict,
) -> list[str]:
    year_col = COL_ANIO
    cant_col = COL_CANTIDAD
    cie_col = COL_CIE10
    ge_col = COL_GRUPO_ETARIO
    mun_col = COL_MUNI
    dx_col = COL_DX

    stmts = []
    next_id = 1

    for _, row in df.iterrows():
        year = row.get(year_col)
        cant = row.get(cant_col)
        cie = _norm_str(row.get(cie_col))
        dx = _norm_str(row.get(dx_col))   # keep value for output but not required
        ge_name = _norm_str(row.get(ge_col))

        # allow missing Diagnóstico: require Año, Casos, CIE-10 and Grupo Etario only
        if pd.isna(year) or pd.isna(cant) or not cie or not ge_name:
            continue

        try:
            year_int = int(year)
            cant_int = int(cant)
        except Exception:
            continue

        # lookup by CIE-10 only
        enf_id = enfermedad_codigo_map.get(cie)
        ge_key = _normalize_for_lookup(ge_name)
        ge_id = grupo_etario_map.get(ge_key)

        if enf_id is None:
            continue

        if ge_id is None:
            ge_id = 10

        # municipio resolution (alias-aware) - ...existing code...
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
            f"({next_id}, {year_int}, {cant_int}, {int(sexo_id)}, {int(mun_id)}, 1, {int(enf_id)}, {int(ge_id)});"
        )
        next_id += 1

    return stmts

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

project_root = Path(__file__).resolve().parents[2]
data_dir = project_root / "Datos" / "Salud" / " Morbilidad Grupo Materno Infantil"
scripts_dir = project_root / "src" / "scripts" / "Salud"
scripts_dir.mkdir(parents=True, exist_ok=True)

morbilidad_file = data_dir / "morbilidad-materna-2012-al-2024.csv"

scripts_final_mun = project_root / "ScriptsFinales" / "Departamento_Municipio_inserts.sql"
municipio_map = parse_departamento_municipio_sql(scripts_final_mun)

aliases_file = project_root / "src" / "Diccionarios" / "municipio_aliases.csv"
municipio_alias_map = load_municipio_aliases(aliases_file)

scripts_final_enf = project_root / "ScriptsFinales" / "EnfermedadID_inserts.sql"
scripts_final_ge = project_root / "ScriptsFinales" / "GrupoEtario_inserts.sql"
enf_existing, enf_max = parse_enfermedad_inserts(scripts_final_enf)

scripts_grupoetario_src = project_root / "ScriptsFinales" / "GrupoEtario_inserts.sql"
ge_existing, ge_max = parse_grupoetario_inserts(scripts_grupoetario_src)

df_morb = load_morbilidad(morbilidad_file)
_resolve_required_columns(df_morb)

df_enf_new, enf_codigo_map, sql_enf_new = build_enfermedades_incremental(df_morb, enf_existing, enf_max)
df_ge_new, ge_nombre_map, sql_ge_new = build_grupoetario_incremental(df_morb, ge_existing, ge_max)

unresolved = find_unresolved_municipios(df_morb, municipio_map, COL_MUNI, municipio_alias_map)
if unresolved:
    out_file = scripts_dir / "municipios_not_found.txt"
    out_file.write_text("\n".join(unresolved), encoding="utf-8")
    print(f"Wrote {len(unresolved)} unresolved municipio names to {out_file}")

sql_censo = build_censo_inserts(df_morb, enf_codigo_map, ge_nombre_map, municipio_map, municipio_alias_map)

write_sql(scripts_dir / "EnfermedadID_inserts_new.sql", sql_enf_new)
write_sql(scripts_dir / "GrupoEtario_inserts_new.sql", sql_ge_new)
write_sql(scripts_dir / "Censo_inserts.sql", sql_censo)

print(f"Morbilidad: {morbilidad_file}")
print(f"Nuevas Enfermedades: {len(df_enf_new)} | Nuevos GruposEtarios: {len(df_ge_new)} | Censo: {len(sql_censo)}")
print(f"Scripts en: {scripts_dir}")
