import csv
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
            a = str(r[a_col]).strip()
            c = str(r[c_col]).strip()
            if not a or not c:
                continue
            alias_map[_normalize_for_lookup(a)] = _normalize_for_lookup(c)
    except Exception:
        return {}
    return alias_map

def parse_grupoetario_inserts(sql_path: Path) -> tuple[dict[str, int], int]:
    if not sql_path.exists():
        return {}, 0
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
    s = str(v).strip().casefold()
    if s == "m":
        return 1
    if s == "f":
        return 2
    if s.isdigit():
        n = int(s)
        return n if n in (1, 2) else None
    return None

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

def find_input_csv(data_dir: Path) -> Path:
    p = data_dir / "morbilidad-retardo-desarrollo-departamento-municipio-2012-2024.csv"
    if p.exists():
        return p
    raise FileNotFoundError(f"No se encontró el archivo: {p}")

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

def analyze_skipped_rows(df: pd.DataFrame, municipio_map: dict, alias_map: dict, col_map: dict, grupo_map: dict, start_after_id:int, out_path: Path):
    details = []
    reason_counts = {}
    mun_col = col_map["municipio"]
    year_col = col_map["anio"]
    cant_col = col_map["cantidad"]
    ge_col = col_map["grupoetario"]
    sexo_col = col_map["sexo"]

    for idx, row in df.iterrows():
        reason = []
        year = row.get(year_col)
        cant = row.get(cant_col)
        mun_raw = row.get(mun_col)
        ge_raw = _norm_str(row.get(ge_col))
        sexo_raw = row.get(sexo_col)

        if pd.isna(year):
            reason.append("anio_faltante")
        if pd.isna(cant):
            reason.append("cantidad_faltante")
        if not ge_raw:
            reason.append("grupo_etario_faltante")
        mun_ok = False
        if mun_raw is None or (isinstance(mun_raw, float) and pd.isna(mun_raw)):
            reason.append("municipio_faltante")
        else:
            mstr = str(mun_raw).strip()
            if mstr.isdigit():
                mun_ok = True
            else:
                key = _normalize_for_lookup(mstr)
                if key in municipio_map:
                    mun_ok = True
                else:
                    canon = alias_map.get(key)
                    if canon and canon in municipio_map:
                        mun_ok = True
        if not mun_ok:
            reason.append("municipio_no_encontrado")

        sexo_id = sexo_to_id(sexo_raw)
        if sexo_id is None:
            reason.append("sexo_desconocido")

        will_insert = ("municipio_no_encontrado" not in reason) and (sexo_id is not None) and (not pd.isna(year)) and (not pd.isna(cant)) and ge_raw is not None

        details.append({"index": int(idx), "municipio": str(mun_raw), "grupo_etario": ge_raw, "sexo": str(sexo_raw), "cantidad": str(cant), "year": str(year), "reasons": reason, "will_insert": will_insert})
        for r in reason:
            reason_counts[r] = reason_counts.get(r, 0) + 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in details), encoding="utf-8")
    print(f"Análisis de filas omitidas guardado: {out_path}")
    print("Conteo de razones:", reason_counts)

def _resolve_col(df: pd.DataFrame, want_norm_key: str) -> str:
    norm_to_actual = {_normalize_col_key(c): c for c in df.columns}
    want = _normalize_col_key(want_norm_key)
    col = norm_to_actual.get(want)
    if col is None:
        raise KeyError(f"Falta columna requerida '{want_norm_key}'. Columnas: {list(df.columns)}")
    return col

def build_censo_inserts(
    df: pd.DataFrame,
    grupo_etario_map: dict[str, int],
    municipio_map: dict,
    alias_map: dict,
    start_after_id: int = 0,
    default_enfermedad_id: int = 3386,
) -> list[str]:
    anio_col = _resolve_col(df, "anio")
    mun_col = _resolve_col(df, "municipio")
    sexo_col = _resolve_col(df, "sexo")
    cant_col = _resolve_col(df, "cantidad")
    ge_col = _resolve_col(df, "grupoetario")
    stmts: list[str] = []
    next_id = start_after_id + 1

    for _, row in df.iterrows():
        year = row[anio_col]
        cant = row[cant_col]
        mun_raw = row[mun_col]
        sexo_raw = row[sexo_col]
        ge_raw = _norm_str(row[ge_col])

        try:
            year_int = int(str(year).strip())
            cant_int = int(str(cant).strip())
        except Exception:
            continue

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
            continue

        sexo_id = sexo_to_id(sexo_raw) or 2
        enf_id = default_enfermedad_id

        if ge_raw and _is_less_than_one_month(ge_raw):
            ge_id = 10
        else:
            ge_id = grupo_etario_map.get(_normalize_for_lookup(ge_raw)) if ge_raw else None
            if ge_id is None:
                ge_id = 10  # fallback mínimo

        stmts.append(
            "INSERT INTO Censo (CensoID, \"Año\", CantidadCasos, SexoID, MunicipioID, TipoCensoID, EnfermedadID, GrupoEtarioID) VALUES "
            f"({next_id}, {year_int}, {cant_int}, {int(sexo_id)}, {int(mun_id)}, 1, {int(enf_id)}, {int(ge_id)});"
        )
        next_id += 1

    return stmts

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

    m = re.search(r"^<?\s*(\d+)\s*mes", low)
    if m:
        a = int(m.group(1))
        return (raw, a, None, True)

    m = re.search(r"(\d+)\s*(?:-|a)\s*(\d+)", low)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return (raw, a, b, False)

    m = re.search(r"^<?\s*(\d+)\s*(?:año|ano|años|anos)\b", low)
    if m:
        a = int(m.group(1))
        return (raw, a, None, False)

    m = re.search(r"(\d+)", low)
    if m:
        a = int(m.group(1))
        return (raw, a, None, False)

    return None

def _is_less_than_one_month(label: str) -> bool:
    if not label:
        return False
    low = label.lower().replace(" ", "")
    if "<1m" in low or "<1mes" in low:
        return True
    if "menor" in low and "mes" in low:
        if re.search(r"menor.*1.*mes", low):
            return True
    if re.match(r"^<?\s*1\s*m$", low) or re.match(r"^<?\s*1\s*mes", low):
        return True
    return False

def build_grupoetario_incremental(
    df: pd.DataFrame,
    existing_by_nombre: dict[str, int],
    start_after_id: int,
) -> tuple[pd.DataFrame, dict[str, int], list[str]]:

    ge_col_candidates = { _normalize_col_key(c): c for c in df.columns }
    col = ge_col_candidates.get("grupoetario") or ge_col_candidates.get("grupo_etario") or ge_col_candidates.get("grupoetario")
    if col is None:
        return pd.DataFrame([], columns=["GrupoEtarioID","Nombre","EdadInicio","EdadFin","EsMeses"]), dict(existing_by_nombre), []

    labels = df[[col]].copy().rename(columns={col: "Nombre"})
    labels["Nombre"] = labels["Nombre"].map(_norm_str)
    labels = labels.dropna().drop_duplicates()

    nombre_to_id = dict(existing_by_nombre)
    next_id = start_after_id + 1

    key_for_10 = None
    for k, v in existing_by_nombre.items():
        if v == 10:
            key_for_10 = k
            break

    new_rows = []
    for name in labels["Nombre"].tolist():
        if not name:
            continue
        key = _normalize_for_lookup(name)
        if key in nombre_to_id:
            continue

        if _is_less_than_one_month(name):
            nombre_to_id[_normalize_for_lookup(name)] = 10
            continue

        parsed = parse_grupo_etario(name)
        if parsed is None:
            edad_inicio = 0
            edad_fin = None
            es_meses = False
        else:
            _, edad_inicio, edad_fin, es_meses = parsed

        gid = next_id
        nombre_to_id[key] = gid
        new_rows.append((gid, name, int(edad_inicio), (int(edad_fin) if edad_fin is not None else None), bool(es_meses)))
        next_id += 1

    df_new = pd.DataFrame(new_rows, columns=["GrupoEtarioID", "Nombre", "EdadInicio", "EdadFin", "EsMeses"])
    sql_new = []
    for rr in df_new.itertuples(index=False):
        edad_fin = "NULL" if rr.EdadFin is None or (isinstance(rr.EdadFin, float) and pd.isna(rr.EdadFin)) else int(rr.EdadFin)
        sql_new.append(
            "INSERT INTO GrupoEtario (GrupoEtarioID, Nombre, EdadInicio, EdadFin, EsMeses) VALUES "
            f"({int(rr.GrupoEtarioID)}, {sql_escape(rr.Nombre)}, {int(rr.EdadInicio)}, {edad_fin}, { 'TRUE' if rr.EsMeses else 'FALSE' });"
        )

    return df_new, nombre_to_id, sql_new

def run_morbilidad_censo(
    *,
    project_root: Path,
    input_csv: Path,
    output_sql: Path,
    default_enfermedad_id: int,
    start_next_id: Optional[int] = None,
) -> int:
    scripts_dir = output_sql.parent
    scripts_dir.mkdir(parents=True, exist_ok=True)

    scripts_final_mun = project_root / "ScriptsFinales" / "Departamento_Municipio_inserts.sql"
    municipio_map = parse_departamento_municipio_sql(scripts_final_mun)

    aliases_file = project_root / "src" / "Diccionarios" / "municipio_aliases.csv"
    municipio_alias_map = load_municipio_aliases(aliases_file)

    scripts_final_ge = project_root / "ScriptsFinales" / "GrupoEtario_inserts.sql"
    grupo_map, _ = parse_grupoetario_inserts(scripts_final_ge)

    scripts_final_censo_neonatal = project_root / "ScriptsFinales" / "Censo_Neonatal_inserts.sql"
    start_after = parse_censo_max_id(scripts_final_censo_neonatal)
    if start_next_id is not None:
        start_after = int(start_next_id) - 1

    df = load_morbilidad(input_csv)
    df.columns = [str(c).strip() for c in df.columns]

    sql_censo = build_censo_inserts(
        df,
        grupo_map,
        municipio_map,
        municipio_alias_map,
        start_after_id=start_after,
        default_enfermedad_id=default_enfermedad_id,
    )

    write_sql(output_sql, sql_censo)
    return len(sql_censo)

project_root = Path(__file__).resolve().parents[2]
data_dir = project_root / "Datos" / "Salud" / "Desnutricion"
scripts_dir = project_root / "src" / "scripts" / "Salud"

retardo_file = data_dir / "morbilidad-retardo-desarrollo-departamento-municipio-2012-2024.csv"
n_retardo = run_morbilidad_censo(
    project_root=project_root,
    input_csv=retardo_file,
    output_sql=scripts_dir / "Censo_Retardo_inserts.sql",
    default_enfermedad_id=3386,
)
print(f"Entrada retardo: {retardo_file}")
print(f"Inserts generados (retardo): {n_retardo}")
print(f"Archivo: {scripts_dir / 'Censo_Retardo_inserts.sql'}")

desnut_aguda_file = data_dir / "morbilidad-desnutricion-aguda-departamento-municipio-2012-a-2024.csv"
n_desnut = run_morbilidad_censo(
    project_root=project_root,
    input_csv=desnut_aguda_file,
    output_sql=scripts_dir / "Censo_DesnutricionAguda_inserts.sql",
    default_enfermedad_id=996,
    start_next_id=524523,
)
print(f"Entrada desnutrición aguda: {desnut_aguda_file}")
print(f"Inserts generados (desnutrición aguda): {n_desnut}")
print(f"Archivo: {scripts_dir / 'Censo_DesnutricionAguda_inserts.sql'}")
