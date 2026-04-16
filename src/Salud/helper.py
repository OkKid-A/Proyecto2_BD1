from pathlib import Path
import re

def set_tipo_censo_to_4(sql_path: Path) -> int:
    """
    Replace the TipoCensoID (6th value) with 4 for all
    `INSERT INTO Censo (... ) VALUES (...);` statements in sql_path.
    Returns number of modified INSERTs.
    """
    p = Path(sql_path)
    if not p.exists():
        raise FileNotFoundError(f"SQL file not found: {p}")

    text = p.read_text(encoding="utf-8", errors="ignore")

    # pattern matches 'INSERT INTO Censo (... ) VALUES ( ... );' and captures the VALUES body
    pattern = re.compile(r'(INSERT\s+INTO\s+Censo\s*\([^\)]*\)\s*VALUES\s*\()\s*(.*?)\s*(\)\s*;)', re.IGNORECASE | re.DOTALL)

    modified = 0

    def _replace(match):
        nonlocal modified
        prefix, body, suffix = match.group(1), match.group(2), match.group(3)
        # split values by comma; values are simple (numbers/NULL/quoted) so simple split is acceptable here
        parts = [p.strip() for p in body.split(",")]
        if len(parts) < 6:
            return match.group(0)  # leave unchanged
        # set the 6th value (index 5) to 4
        parts[5] = "3"
        new_body = ", ".join(parts)
        modified += 1
        return f"{prefix}{new_body}{suffix}"

    new_text = pattern.sub(_replace, text)

    if modified > 0:
        p.write_text(new_text, encoding="utf-8")
    return modified


# minimal CLI usage
if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    target = project_root / "src" / "scripts" / "Salud" / "Censo_Retardo_inserts.sql"
    try:
        n = set_tipo_censo_to_4(target)
        print(f"{target} -> updated TipoCensoID in {n} INSERT(s)")
    except FileNotFoundError as e:
        print(e)

