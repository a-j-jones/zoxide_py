import datetime as dt
import logging
import os
import sqlite3
import sys
from pathlib import Path
from typing import List, Tuple, Union

script_dir = Path(__file__).absolute().parent
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(script_dir / "zoxide.log", mode="a"),
    ],
)

logger = logging.getLogger("zoxide")

DB_PATH = Path("zoxide.db")

"""
If you have network locations which you can't `cd` into because of windows terminal limitations
but they are mapped to a letter drive, you can map them here and the code will convert the paths.
"""
ALIAS = {
    "//server/path/to/drive": "D:/",
}


def apply_alias(path: str) -> str:
    """
    If the alias key is found in the dictionary, swap with the non-server address.
    Args:
        path (str): Original path
    Returns:
        str: Adapted path
    """
    for substr, alias in ALIAS.items():
        if substr in path:
            path = path.replace(substr, alias)
            logger.info("Applied alias and navigating to '%s'", path)
            return path
    return path


def create_db() -> None:
    script = """
    CREATE TABLE entries (
        time datetime PRIMARY KEY,
        entry varchar,
        path varchar
    )
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute(script)
    conn.close()


def create_entry(entry: str, path_str: str) -> None:
    time = dt.datetime.now()
    query = """
    INSERT INTO entries (time, entry, path)
    VALUES (?, ?, ?)
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(query, (time, entry, path_str))
    conn.commit()
    conn.close()


def delete_entries(path_str: str) -> None:
    query = """
    DELETE FROM entries
    WHERE path = ?
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(query, (path_str,))
    conn.commit()
    conn.close()


def get_option(entry: str, current_dir: Path) -> Union[str, None]:
    results = get_all_options(entry, current_dir)
    path = None
    for result in results:
        logger.info(result)
        _result = Path(result[0])
        if entry in _result.name.lower():
            path = _result
            break

    if path is None:
        return None

    if not path.is_dir():
        delete_entries(path.absolute().as_posix())
        return get_option(entry, current_dir)
    else:
        return path.absolute().as_posix()


def get_all_options(entry: str, current_dir: Path) -> List[Tuple[str, float]]:
    query = """
    WITH frecency AS (
        SELECT
            path,
            sum(
                CASE
                    WHEN ((julianday('now') - julianday(time)) * 24) < 1 THEN 4.0
                    WHEN ((julianday('now') - julianday(time)) * 24) < 24 THEN 2.0
                    WHEN ((julianday('now') - julianday(time)) * 24) < (24 * 7) THEN 0.5
                    ELSE 0.1
                END
            ) as score
        FROM entries
        GROUP BY path
        ORDER BY score desc
    )
    SELECT
        path
    FROM frecency
    WHERE path LIKE '%' || ? || '%' AND path <> ?
    ORDER BY
        score desc
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(query, (entry, current_dir.as_posix()))
    results = list(c.fetchall())
    c.close()
    return results


def get_last_dir(current_dir: Path) -> Union[str, None]:
    query = """
    SELECT
        path
    FROM entries
    WHERE path <> ?
    ORDER BY
        time desc
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(query, (current_dir.as_posix(),))
    result = c.fetchone()
    if result:
        return Path(result[0]).absolute().as_posix()
    return None


def _zoxide(query: str) -> Union[str, None]:
    current_dir = Path(os.getcwd())
    if query == "-":
        return get_last_dir(current_dir)
    elif query == "..":
        return current_dir.parent.absolute().as_posix()
    elif query == ".":
        return current_dir.absolute().as_posix()
    elif query == "~":
        return Path.home().as_posix()

    path = Path(query)
    if path.exists():
        return path.resolve().absolute().as_posix()

    return get_option(query, current_dir)


def zoxide(query: str) -> None:
    result = _zoxide(query)
    if result is None:
        logger.error("No match found for %s", query)
        sys.stderr.write("zoxide: No match found")
        return

    result = apply_alias(result)
    create_entry(query, result)
    logger.info("cd -> %s", result)
    sys.stdout.write(result)


if __name__ == "__main__":
    if not DB_PATH.exists():
        create_db()

    import argparse

    parser = argparse.ArgumentParser(prog="zoxide-py", description="Basic implementation of zoxide using Python")
    parser.add_argument("query")
    args = parser.parse_args()
    zoxide(args.query)
