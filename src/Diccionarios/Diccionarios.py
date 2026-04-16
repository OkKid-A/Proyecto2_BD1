from pathlib import Path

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

def write_inserts(path: Path, statements: list[str]) -> None:
    path.write_text(("\n".join(statements) + ("\n" if statements else "")), encoding="utf-8")

def _normalize_ignorado(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    if s.lower() in {"ignorado", "ignorada", ""}:
        return None
    return s

def read_formated1_dictionary(path: Path) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"No se encontró el diccionario: {p}")

    usecols = [1, 2, 3]
    names = ["valor", "codigo", "etiqueta"]

    if p.suffix.lower() in {".xls", ".xlsx"}:
        df = pd.read_excel(p, header=None, usecols=usecols, names=names, engine="openpyxl")
    else:
        df = pd.read_csv(
            p,
            header=None,
            usecols=usecols,
            names=names,
            dtype={"valor": "string", "codigo": "string", "etiqueta": "string"},
            keep_default_na=False,
        )

    df["codigo"] = pd.to_numeric(df["codigo"], errors="coerce").astype("Int64")
    df["etiqueta"] = df["etiqueta"].map(_normalize_ignorado)
    return df

def find_latest_dictionary_file(dict_dir: Path) -> Path:
    dict_dir = Path(dict_dir)
    if not dict_dir.exists():
        raise FileNotFoundError(f"No se encontró el directorio: {dict_dir}")

    candidates = list(dict_dir.glob("*.csv")) + list(dict_dir.glob("*.xlsx")) + list(dict_dir.glob("*.xls"))
    if not candidates:
        raise FileNotFoundError(f"No se encontraron archivos .csv/.xlsx/.xls en: {dict_dir}")

    return max(candidates, key=lambda p: p.stat().st_mtime)

def build_departamentos(df: pd.DataFrame) -> pd.DataFrame:
    dep = df.iloc[50:75].copy()
    dep = dep.dropna(subset=["codigo"]).drop_duplicates(subset=["codigo"], keep="first")
    dep = dep.rename(columns={"codigo": "DepartamentoID", "etiqueta": "Nombre"})
    return dep[["DepartamentoID", "Nombre"]]

def build_municipios(df: pd.DataFrame) -> pd.DataFrame:
    mun = df.iloc[75:414].copy()
    mun = mun.dropna(subset=["codigo"]).drop_duplicates(subset=["codigo"], keep="first")
    mun = mun.rename(columns={"codigo": "MunicipioID", "etiqueta": "Nombre"})
    mun["DepartamentoID"] = (mun["MunicipioID"] // 100).astype("Int64")
    return mun[["MunicipioID", "Nombre", "DepartamentoID"]]

def departamento_municipio_inserts(df_dep: pd.DataFrame, df_mun: pd.DataFrame) -> list[str]:
    stmts: list[str] = []

    for r in df_dep.itertuples(index=False):
        stmts.append(
            "INSERT INTO Departamento (DepartamentoID, Nombre) VALUES "
            f"({int(r.DepartamentoID)}, {sql_escape(r.Nombre)});"
        )

    for r in df_mun.itertuples(index=False):
        stmts.append(
            "INSERT INTO Municipio (MunicipioID, Nombre, DepartamentoID) VALUES "
            f"({int(r.MunicipioID)}, {sql_escape(r.Nombre)}, {int(r.DepartamentoID)});"
        )

    return stmts

project_root = Path(__file__).resolve().parents[2]
dict_dir = project_root / "Datos/Violencia/Hechos-Delicitivos/Diccionarios"
dict_file = find_latest_dictionary_file(dict_dir)

out_dir = project_root / "src/scripts/Diccionarios"
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "Departamento_Municipio_inserts.sql"

df = read_formated1_dictionary(dict_file)
dep = build_departamentos(df)
mun = build_municipios(df)

statements = departamento_municipio_inserts(dep, mun)
write_inserts(out_path, statements)

print(f"Diccionario: {dict_file}")
print(f"Departamentos: {len(dep)} | Municipios: {len(mun)}")
print(f"Script guardado en: {out_path}")
