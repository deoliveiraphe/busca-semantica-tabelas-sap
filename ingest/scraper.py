"""
scraper.py — Extrai campos de tabelas SAP do site leanx.eu.

URL base: https://leanx.eu/sap/table/{TABELA}/

HTML estrutura esperada:
  <table>
    <thead>
      <tr>
        <th>Field</th>
        <th>Data Element</th>
        <th>Domain</th>
        <th>Datatype</th>
        <th>Length</th>
        <th>Description</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>QMNUM</td>
        <td>QMNUM</td>
        <td>QMNUM</td>
        <td>CHAR</td>
        <td>12</td>
        <td>Notification No</td>
      </tr>
      ...
    </tbody>
  </table>
"""
from __future__ import annotations

import logging
import time
from typing import Iterator

import requests
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

BASE_URL = "https://leanx.eu/sap/table/{table}/"
REQUEST_TIMEOUT = 15  # seconds
RATE_LIMIT_DELAY = 0.5  # seconds between requests

_SESSION: requests.Session | None = None


def _get_session() -> requests.Session:
    global _SESSION
    if _SESSION is None:
        _SESSION = requests.Session()
        _SESSION.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })
    return _SESSION


# ── Column detection ──────────────────────────────────────────────────────────

_COL_ALIASES = {
    "field":       {"field", "campo", "fieldname", "field name"},
    "datatype":    {"datatype", "data type", "type", "tipo"},
    "length":      {"length", "len", "comprimento", "tamanho"},
    "description": {"description", "short text", "beschreibung", "descricao", "descrição"},
}


def _detect_columns(header_row: Tag) -> dict[str, int]:
    """Map semantic column names to their index from the <thead> <tr>."""
    headers = [th.get_text(strip=True).lower() for th in header_row.find_all(["th", "td"])]
    mapping: dict[str, int] = {}
    for col_name, aliases in _COL_ALIASES.items():
        for i, h in enumerate(headers):
            if h in aliases:
                mapping[col_name] = i
                break
    return mapping


# ── Main scrape function ──────────────────────────────────────────────────────

def scrape_table(table_name: str) -> list[dict]:
    """Scrape all fields of a SAP table from leanx.eu.

    Returns a list of field dicts:
        {
          "table_name": str,
          "field_name": str,
          "datatype":   str,
          "length":     int | None,
          "description": str,
          "document":   str,   ← text to embed
        }

    Raises requests.HTTPError on HTTP errors.
    """
    table_name = table_name.strip().upper()
    url = BASE_URL.format(table=table_name)
    logger.info("Scraping %s", url)

    session = _get_session()
    resp = session.get(url, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    fields = _parse_fields(soup, table_name)

    logger.info("  → %d fields found in %s", len(fields), table_name)
    return fields


def _parse_fields(soup: BeautifulSoup, table_name: str) -> list[dict]:
    """Find the fields table in the page and extract rows."""
    # leanx.eu has a single main <table> with field data;
    # we look for the one that has a "Field" column header
    for html_table in soup.find_all("table"):
        thead = html_table.find("thead")
        tbody = html_table.find("tbody")

        if not thead or not tbody:
            continue

        header_row = thead.find("tr")
        if not header_row:
            continue

        col = _detect_columns(header_row)
        if "field" not in col:
            continue  # not the right table

        fields = []
        for row in tbody.find_all("tr"):
            cells = row.find_all(["td", "th"])
            if not cells:
                continue

            def cell(key: str) -> str:
                idx = col.get(key)
                if idx is None or idx >= len(cells):
                    return ""
                return cells[idx].get_text(strip=True)

            field_name  = cell("field")
            datatype    = cell("datatype")
            description = cell("description")
            length_raw  = cell("length")

            if not field_name or not datatype:
                continue

            try:
                length: int | None = int(length_raw) if length_raw else None
            except ValueError:
                length = None

            # ── Build embeddable document ──────────────────────────────────
            doc_parts = [f"Tabela {table_name}", f"campo {field_name}"]
            if description:
                doc_parts.append(description)
            if datatype:
                doc_parts.append(f"tipo {datatype}")
            if length:
                doc_parts.append(f"tamanho {length}")
            document = " | ".join(doc_parts)

            fields.append({
                "table_name":  table_name,
                "field_name":  field_name,
                "datatype":    datatype,
                "length":      length,
                "description": description,
                "document":    document,
            })

        if fields:
            return fields

    logger.warning("No field table found for %s", table_name)
    return []


def scrape_tables(
    table_names: list[str],
    *,
    delay: float = RATE_LIMIT_DELAY,
) -> Iterator[tuple[str, list[dict] | Exception]]:
    """Yield (table_name, fields_or_exception) for each table.

    Adds a small delay between requests to be polite to the server.
    """
    for i, name in enumerate(table_names):
        if i > 0:
            time.sleep(delay)
        try:
            fields = scrape_table(name)
            yield name, fields
        except Exception as exc:
            logger.error("Failed to scrape %s: %s", name, exc)
            yield name, exc
