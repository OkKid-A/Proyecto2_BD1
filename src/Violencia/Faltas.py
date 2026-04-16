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
    return s


def _resolve_col(df: pd.DataFrame, want: str) -> str:
    norm_to_actual = {_normalize_col_key(c): c for c in df.columns}
    k = _normalize_col_key(want)
    col = norm_to_actual.get(k)
    if col is None:
        raise KeyError(f"No existe la columna '{want}'. Existe: {list(df.columns)}")
    return str(col)


def _to_int(v) -> Optional[int]:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    if s == "":
        return None
    m = re.search(r"-?\d+", s)
    if not m:
        return None
    try:
        return int(m.group(0))
    except Exception:
        return None


def _parse_bool(v) -> Optional[bool]:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    if s == "":
        return None
    k = _normalize_for_lookup(s)
    if k in {"si", "sí", "s", "1", "true", "verdadero", "v", "y", "yes"}:
        return True
    if k in {"no", "0", "false", "falso", "n"}:
        return False
    # Some datasets use explicit categories.
    if "ebrio" in k or "alcohol" in k:
        return True
    return None


def parse_departamento_sql(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+Departamento\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*\)\s*;",
        re.IGNORECASE,
    )
    mapping: dict[str, int] = {}
    for m in pattern.finditer(text):
        did = int(m.group(1))
        raw_name = m.group(2).replace("''", "'")
        key = _normalize_for_lookup(raw_name)
        if key:
            mapping[key] = did
    return mapping


def parse_nacionalidad_sql(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+Nacionalidad\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )
    mapping: dict[str, int] = {}
    for m in pattern.finditer(text):
        nid = int(m.group(1))
        raw_name = m.group(2).replace("''", "'")
        key = _normalize_for_lookup(raw_name)
        if key:
            mapping[key] = nid
    return mapping


def parse_departamento_municipio_sql(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        raise FileNotFoundError(f"Departamento/Municipio SQL not found: {sql_path}")

    text = sql_path.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(
        r"INSERT\s+INTO\s+Municipio\s*\([^\)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )

    mapping: dict[str, int] = {}
    for m in pattern.finditer(text):
        mid = int(m.group(1))
        raw_name = m.group(2).replace("''", "'")
        key = _normalize_for_lookup(raw_name)
        if key:
            mapping[key] = mid
    return mapping


def load_municipio_aliases(path: Path) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    if not path.exists():
        return alias_map

    try:
        df_alias = pd.read_csv(path, dtype=str, keep_default_na=False)
    except Exception:
        return alias_map

    cols = {c.strip().casefold(): c for c in df_alias.columns}
    a_col = cols.get("alias")
    c_col = cols.get("canonical") or cols.get("canonico") or cols.get("canonical_name")
    if not a_col or not c_col:
        return alias_map

    for _, r in df_alias.iterrows():
        a = str(r[a_col]).strip()
        c = str(r[c_col]).strip()
        if not a or not c:
            continue
        alias_map[_normalize_for_lookup(a)] = _normalize_for_lookup(c)

    return alias_map


def find_unresolved_municipios(
    df: pd.DataFrame,
    municipio_map: dict[str, int],
    mun_col: str,
    alias_map: dict[str, str],
) -> list[str]:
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


def resolve_municipio_id(
    municipio_raw,
    municipio_map: dict[str, int],
    alias_map: dict[str, str],
) -> Optional[int]:
    if municipio_raw is None or (isinstance(municipio_raw, float) and pd.isna(municipio_raw)):
        return None
    s = str(municipio_raw).strip()
    if s == "":
        return None
    if s.isdigit():
        return int(s)

    key = _normalize_for_lookup(s)
    mid = municipio_map.get(key)
    if mid is not None:
        return mid

    canon_key = alias_map.get(key)
    if canon_key:
        mid = municipio_map.get(canon_key)
        if mid is not None:
            return mid

    alt = re.sub(r"\s*\(.*\)\s*$", "", s).strip()
    if alt and alt != s:
        alt_key = _normalize_for_lookup(alt)
        mid = municipio_map.get(alt_key)
        if mid is not None:
            return mid
        canon_key = alias_map.get(alt_key)
        if canon_key:
            return municipio_map.get(canon_key)

    return None


def _excel_load(path: Path, sheet_name: str | int = 0) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {p}")
    df = pd.read_excel(p, sheet_name=sheet_name, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _next_id(existing: set[int], start: int) -> int:
    i = start
    while i in existing:
        i += 1
    existing.add(i)
    return i


def build_faltas_inserts(
    xlsx_path: Path,
    out_dir: Path | None = None,
    sheet_name: str | int = 0,
    grupo_delito_id: int = 1000,
) -> dict[str, Path]:


    xlsx_path = Path(xlsx_path)
    if out_dir is None:
        out_dir = Path(__file__).resolve().parent.parent / "scripts" / "Violencia"
    assert out_dir is not None
    out_dir = Path(out_dir)

    df = _excel_load(xlsx_path, sheet_name=sheet_name)

    # --- Required columns (infractor/persona)
    col_falta = _resolve_col(df, "Falta_inf")
    col_g_prim = _resolve_col(df, "G_primarios")

    col_ocup = None
    for want in ("Subg_principales", "Subg_principales ", "Ocupacion_inf", "Ocupación_inf"):
        try:
            col_ocup = _resolve_col(df, want)
            break
        except KeyError:
            continue
    if col_ocup is None:
        col_ocup = col_g_prim

    col_edad = _resolve_col(df, "Edad_inf")
    col_alf = _resolve_col(df, "Cond_alfabetismo_inf")
    col_niv_esc = _resolve_col(df, "Niv_escolaridad_inf")
    col_sexo = _resolve_col(df, "Sexo_inf")

    col_etnia = None
    for c in df.columns:
        nk = _normalize_col_key(c)
        if nk in {"grupotnicoinf", "grupoetnicoinf"}:
            col_etnia = c
            break
    if col_etnia is None:
        col_etnia = _resolve_col(df, "Grupo_tnico_inf")

    col_cony = _resolve_col(df, "Est_conyugal_inf")
    try:
        col_area = _resolve_col(df, "rea_geo_inf")
    except KeyError:
        col_area = _resolve_col(df, "Área_geo_inf")

    col_nacimiento = None
    try:
        col_nacimiento = _resolve_col(df, "Nacimiento_inf")
    except KeyError:
        col_nacimiento = None

    try:
        col_depto_nac = _resolve_col(df, "Depto_nacimiento_inf")
    except KeyError:
        col_depto_nac = _resolve_col(df, "Nacimiento_inf")

    col_nacionalidad = _resolve_col(df, "Nacionalidad_inf")
    col_ebrio = _resolve_col(df, "Est_ebriedad_inf")

    # --- Columns for HechoDelictivo
    col_depto_boleta = _resolve_col(df, "Depto_boleta")
    col_muni_boleta = _resolve_col(df, "Muni_boleta")
    col_mes_boleta = _resolve_col(df, "Mes_boleta")
    try:
        col_ano_boleta = _resolve_col(df, "Ao_boleta")
    except KeyError:
        col_ano_boleta = _resolve_col(df, "Ano_boleta")

    col_nm_corre = None
    for want in ("Nm_corre", "No_corre", "N_corre", "Correlativo"):
        try:
            col_nm_corre = _resolve_col(df, want)
            break
        except KeyError:
            continue

    col_zona = None
    for want in ("Zona", "Zona_boleta", "Zona_hecho"):
        try:
            col_zona = _resolve_col(df, want)
            break
        except KeyError:
            continue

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

    def _boleta_fecha(row) -> str:
        """HechoDelictivo.Fecha is NOT NULL; default to first of month."""
        y = _to_int(row[col_ano_boleta])
        m = _mes_to_num(row[col_mes_boleta])
        if y is None:
            # Hard fallback to avoid NULL dates (should not happen with this dataset).
            y = 1900
        if m is None:
            m = 1
        return f"{y:04d}-{m:02d}-01"

    base = Path(__file__).resolve().parents[2]
    dicc_dir = base / "ScriptsFinales"
    dept_sql = dicc_dir / "Departamento_Municipio_inserts.sql"
    nac_sql = dicc_dir / "Nacionalidad_inserts.sql"

    dept_map = parse_departamento_sql(dept_sql)
    mun_map = parse_departamento_municipio_sql(dept_sql)
    alias_map = load_municipio_aliases(base / "src" / "Diccionarios" / "municipio_aliases.csv")

    nac_map = parse_nacionalidad_sql(nac_sql)

    used_nacionalidad_ids: set[int] = set(nac_map.values())
    next_nacionalidad_id = (max(used_nacionalidad_ids) + 1) if used_nacionalidad_ids else 1

    new_nac_sql: list[str] = []

    def _ensure_nacionalidad_id(nombre_raw: Optional[str]) -> Optional[int]:
        nonlocal next_nacionalidad_id
        s = _norm_str(nombre_raw)
        if not s:
            return None
        if s.isdigit():
            return int(s)
        k = _normalize_for_lookup(s)
        if not k:
            return None
        existing = nac_map.get(k)
        if existing is not None:
            return existing
        nid = next_nacionalidad_id
        next_nacionalidad_id += 1
        nac_map[k] = nid
        used_nacionalidad_ids.add(nid)
        new_nac_sql.append(f"INSERT INTO Nacionalidad (NacionalidadID, Nombre, RegionID) VALUES ({nid}, {sql_escape(s)}, 1);")
        return nid

    for raw in df[col_nacionalidad].dropna().astype(str).map(str.strip):
        _ensure_nacionalidad_id(raw)

    if col_nacimiento is not None:
        for _, r in df[[col_depto_nac, col_nacimiento]].iterrows():
            dep_k = _normalize_for_lookup(_norm_str(r[col_depto_nac]) or "")
            if dep_k == "extranjero":
                _ensure_nacionalidad_id(r[col_nacimiento])

    default_nacionalidad_id = _ensure_nacionalidad_id("Guatemalteco (a)") or 1

    sexo_map: dict[str, tuple[int, str]] = {}
    etnia_map: dict[str, tuple[int, str]] = {}
    area_map: dict[str, tuple[int, str]] = {}
    cony_map: dict[str, tuple[int, str]] = {}
    nivesc_map: dict[str, tuple[int, str]] = {}

    used_sexo: set[int] = set()
    used_etnia: set[int] = set()
    used_area: set[int] = set()
    used_cony: set[int] = set()
    used_nivesc: set[int] = set()

    sexo_start = 9000
    etnia_start = 9100
    area_start = 9200
    cony_start = 9300
    nivesc_start = 9400

    def _ensure_dict_id(m: dict[str, tuple[int, str]], used: set[int], start: int, raw_val) -> Optional[int]:
        s = _norm_str(raw_val)
        if not s:
            return None
        k = _normalize_for_lookup(s)
        if not k:
            return None
        if k not in m:
            m[k] = (_next_id(used, start), s)
        return m[k][0]

    for _, r in df[[col_sexo, col_etnia, col_area, col_cony, col_niv_esc]].iterrows():
        _ensure_dict_id(sexo_map, used_sexo, sexo_start, r[col_sexo])
        _ensure_dict_id(etnia_map, used_etnia, etnia_start, r[col_etnia])
        _ensure_dict_id(area_map, used_area, area_start, r[col_area])
        _ensure_dict_id(cony_map, used_cony, cony_start, r[col_cony])
        _ensure_dict_id(nivesc_map, used_nivesc, nivesc_start, r[col_niv_esc])

    dicc_sql: list[str] = []
    for _, (sid, name) in sorted(sexo_map.items(), key=lambda x: x[1][0]):
        dicc_sql.append(f"INSERT INTO Sexo (SexoID, Nombre) VALUES ({sid}, {sql_escape(name)});")
    for _, (eid, name) in sorted(etnia_map.items(), key=lambda x: x[1][0]):
        dicc_sql.append(f"INSERT INTO GrupoEtnico (GrupoEtnicoID, Nombre) VALUES ({eid}, {sql_escape(name)});")
    for _, (aid, name) in sorted(area_map.items(), key=lambda x: x[1][0]):
        dicc_sql.append(
            f"INSERT INTO TipoAreaGeografica (TipoAreaGeograficaID, Nombre) VALUES ({aid}, {sql_escape(name)});"
        )
    for _, (cid, name) in sorted(cony_map.items(), key=lambda x: x[1][0]):
        dicc_sql.append(f"INSERT INTO EstadoConyugal (EstadoConyugalID, Nombre) VALUES ({cid}, {sql_escape(name)});")
    for _, (nid, name) in sorted(nivesc_map.items(), key=lambda x: x[1][0]):
        dicc_sql.append(f"INSERT INTO NivelEscolaridad (NivelEscolaridadID, Nombre) VALUES ({nid}, {sql_escape(name)});")

    # --- GrupoDelito + TipoDelito (from Falta_inf)
    tipo_delito_map: dict[str, tuple[int, str]] = {}
    used_tipo_delito: set[int] = set()
    tipo_delito_start = 110000

    grupo_delito_sql = [
        f"INSERT INTO GrupoDelito (GrupoDelitoID, Nombre) VALUES ({grupo_delito_id}, 'Faltas');"
    ]
    for raw in df[col_falta].dropna().astype(str).map(str.strip):
        s = _norm_str(raw)
        if not s:
            continue
        k = _normalize_for_lookup(s)
        if k in tipo_delito_map:
            continue
        tid = _next_id(used_tipo_delito, tipo_delito_start)
        tipo_delito_map[k] = (tid, s)
        grupo_delito_sql.append(
            "INSERT INTO TipoDelito (TipoDelitoID, Nombre, GrupoDelitoID) "
            f"VALUES ({tid}, {sql_escape(s)}, {grupo_delito_id});"
        )

    # --- GrupoOcupacion + TipoOcupacion
    grupo_ocu_map: dict[str, tuple[int, str]] = {}
    tipo_ocu_map: dict[tuple[str, str], tuple[int, str]] = {}
    used_grupo_ocu: set[int] = set()
    used_tipo_ocu: set[int] = set()
    grupo_ocu_start = 2000
    tipo_ocu_start = 120000

    for _, r in df[[col_g_prim, col_ocup]].iterrows():
        g = _norm_str(r[col_g_prim])
        o = _norm_str(r[col_ocup])
        gk = _normalize_for_lookup(g) if g else ""
        ok = _normalize_for_lookup(o) if o else ""
        if gk and gk not in grupo_ocu_map:
            grupo_ocu_map[gk] = (_next_id(used_grupo_ocu, grupo_ocu_start), g or "")
        if ok:
            key = (gk, ok)
            if key not in tipo_ocu_map:
                tipo_ocu_map[key] = (_next_id(used_tipo_ocu, tipo_ocu_start), o or "")

    grupo_ocu_sql: list[str] = []
    for _, (gid, name) in sorted(grupo_ocu_map.items(), key=lambda x: x[1][0]):
        grupo_ocu_sql.append(
            f"INSERT INTO GrupoOcupacion (GrupoOcupacionID, Nombre) VALUES ({gid}, {sql_escape(name)});"
        )

    tipo_ocu_sql: list[str] = []
    for (gk, _), (oid, oname) in sorted(tipo_ocu_map.items(), key=lambda x: x[1][0]):
        gid = grupo_ocu_map.get(gk, (None, ""))[0]
        tipo_ocu_sql.append(
            "INSERT INTO TipoOcupacion (TipoOcupacionID, Nombre, GrupoOcupacionID) "
            f"VALUES ({oid}, {sql_escape(oname)}, {gid if gid is not None else 'NULL'});"
        )

    persona_sql: list[str] = []
    infractor_sql: list[str] = []
    hecho_sql: list[str] = []

    used_persona: set[int] = set()
    used_infractor: set[int] = set()
    used_hecho: set[int] = set()
    persona_start = 1
    infractor_start = 1
    hecho_start = 1

    for _, row in df.iterrows():
        edad = _to_int(row[col_edad])

        es_alf = None
        alf_raw = _norm_str(row[col_alf])
        if alf_raw:
            k = _normalize_for_lookup(alf_raw)
            if k == "alfabeta":
                es_alf = True
            elif k == "analfabeta":
                es_alf = False

        sexo_id = (sexo_map.get(_normalize_for_lookup(_norm_str(row[col_sexo]) or "")) or (None, ""))[0]
        etnia_id = (etnia_map.get(_normalize_for_lookup(_norm_str(row[col_etnia]) or "")) or (None, ""))[0]
        cony_id = (cony_map.get(_normalize_for_lookup(_norm_str(row[col_cony]) or "")) or (None, ""))[0]
        area_id = (area_map.get(_normalize_for_lookup(_norm_str(row[col_area]) or "")) or (None, ""))[0]
        niv_esc_id = (nivesc_map.get(_normalize_for_lookup(_norm_str(row[col_niv_esc]) or "")) or (None, ""))[0]

        dep_raw = _norm_str(row[col_depto_nac])
        dep_id: Optional[int] = None
        dep_k = _normalize_for_lookup(dep_raw) if dep_raw else ""
        if dep_raw:
            if dep_raw.isdigit():
                dep_id = int(dep_raw)
            else:
                if dep_k not in {"extranjero", "ignorado", "ignorada"}:
                    dep_id = dept_map.get(dep_k)

        nac_id: Optional[int] = _ensure_nacionalidad_id(row[col_nacionalidad])

        if dep_k == "extranjero" and col_nacimiento is not None:
            nac_id = _ensure_nacionalidad_id(row[col_nacimiento]) or nac_id
        elif nac_id is None and dep_id is None and col_nacimiento is not None:
            nac_id = _ensure_nacionalidad_id(row[col_nacimiento])

        if nac_id is None:
            nac_id = default_nacionalidad_id

        pid = _next_id(used_persona, persona_start)
        persona_sql.append(
            "INSERT INTO Persona (PersonaID, Edad, EsAlfabeta, SexoID, GrupoEtnicoID, EstadoConyugalID, "
            "TipoAreaGeoID, DepNacimientoID, NivelEscolaridadID, NacionalidadID) VALUES ("
            f"{pid}, {edad if edad is not None else 'NULL'}, "
            f"{bool_sql(es_alf) if es_alf is not None else 'NULL'}, "
            f"{sexo_id if sexo_id is not None else 'NULL'}, "
            f"{etnia_id if etnia_id is not None else 'NULL'}, "
            f"{cony_id if cony_id is not None else 'NULL'}, "
            f"{area_id if area_id is not None else 'NULL'}, "
            f"{dep_id if dep_id is not None else 'NULL'}, "
            f"{niv_esc_id if niv_esc_id is not None else 'NULL'}, "
            f"{nac_id if nac_id is not None else 'NULL'}"
            ");"
        )

        es_ebrio = _parse_bool(row[col_ebrio])
        g = _norm_str(row[col_g_prim])
        o = _norm_str(row[col_ocup])
        gk = _normalize_for_lookup(g) if g else ""
        ok = _normalize_for_lookup(o) if o else ""
        ocup_id = (tipo_ocu_map.get((gk, ok)) or (None, ""))[0] if ok else None
        grupo_ocu_id = (grupo_ocu_map.get(gk) or (None, ""))[0] if gk else None

        iid = _next_id(used_infractor, infractor_start)
        infractor_sql.append(
            "INSERT INTO Infractor (InfractorID, EsEbrio, PersonaID, OcupacionID, GrupoOcuID, SubGrupoOcuID) VALUES ("
            f"{iid}, {bool_sql(es_ebrio) if es_ebrio is not None else 'FALSE'}, {pid}, "
            f"{ocup_id if ocup_id is not None else 'NULL'}, "
            f"{grupo_ocu_id if grupo_ocu_id is not None else 'NULL'}, NULL);"
        )

        # --- HechoDelictivo linking this Infractor to the TipoDelito
        raw_falta = _norm_str(row[col_falta])
        falta_key = _normalize_for_lookup(raw_falta) if raw_falta else ""
        tipo_delito_id = (tipo_delito_map.get(falta_key) or (None, ""))[0]

        dept_boleta_raw = _norm_str(row[col_depto_boleta])
        dept_boleta_id: Optional[int] = None
        if dept_boleta_raw:
            dept_boleta_id = int(dept_boleta_raw) if dept_boleta_raw.isdigit() else dept_map.get(
                _normalize_for_lookup(dept_boleta_raw)
            )

        muni_id = resolve_municipio_id(row[col_muni_boleta], mun_map, alias_map)

        fecha = _boleta_fecha(row)
        zona = _to_int(row[col_zona]) if col_zona else None

        hecho_id: Optional[int] = None
        if col_nm_corre is not None:
            nr = _to_int(row[col_nm_corre])
            if nr is not None and nr not in used_hecho:
                hecho_id = nr
                used_hecho.add(nr)
        if hecho_id is None:
            hecho_id = _next_id(used_hecho, hecho_start)

        hecho_sql.append(
            "INSERT INTO HechoDelictivo (HechoDelictivoID, Zona, Fecha, InfractorID, DepartamentoID, TipoDelitoID, MunicipioID) VALUES ("
            f"{hecho_id}, {zona if zona is not None else 'NULL'}, {sql_escape(fecha)}, {iid}, "
            f"{dept_boleta_id if dept_boleta_id is not None else 'NULL'}, "
            f"{tipo_delito_id if tipo_delito_id is not None else 'NULL'}, "
            f"{muni_id if muni_id is not None else 'NULL'}"
            ");"
        )

    out_paths: dict[str, Path] = {}

    p_nac = out_dir / "Faltas_Nacionalidad_inserts.sql"
    write_sql(p_nac, new_nac_sql)
    out_paths["nacionalidades"] = p_nac

    p1 = out_dir / "Faltas_GrupoDelito_TipoDelito_inserts.sql"
    write_sql(p1, grupo_delito_sql)
    out_paths["delitos"] = p1

    p2 = out_dir / "Faltas_GrupoOcupacion_TipoOcupacion_inserts.sql"
    write_sql(p2, grupo_ocu_sql + [""] + tipo_ocu_sql)
    out_paths["ocupaciones"] = p2

    p0 = out_dir / "Faltas_Diccionarios_inserts.sql"
    write_sql(p0, dicc_sql)
    out_paths["diccionarios"] = p0

    p3 = out_dir / "Faltas_Persona_inserts.sql"
    write_sql(p3, persona_sql)
    out_paths["personas"] = p3

    p4 = out_dir / "Faltas_Infractor_inserts.sql"
    write_sql(p4, infractor_sql)
    out_paths["infractores"] = p4

    p5 = out_dir / "Faltas_HechoDelictivo_inserts.sql"
    write_sql(p5, hecho_sql)
    out_paths["hechos"] = p5

    return out_paths


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[2]
    xlsx = base / "Datos" / "Violencia" / "Faltas judiciales" / "20240524231759eHmz6DmFKboNQ5Y3OlqNkbi9izmXULaP.xlsx"
    out = build_faltas_inserts(xlsx)
    for k, p in out.items():
        print(f"{k}: {p}")
