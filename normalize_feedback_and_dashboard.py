import csv
import json
import re
import unicodedata
from datetime import date, datetime


INPUT_CSV = r"C:\Users\rmatusek\Downloads\messy-feedback.csv"
OUTPUT_CSV = r"C:\Users\rmatusek\Downloads\messy-feedback_normalized.csv"
OUTPUT_HTML = r"C:\Users\rmatusek\Downloads\messy-feedback_dashboard.html"


MONTH_EN = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

# Czech/Slovak month names as they appear in the dataset (diacritics may vary).
MONTH_CS_SK = {
    # Czech
    "leden": 1,
    "ledna": 1,
    "lednu": 1,
    "unor": 2,
    "unora": 2,
    "unoru": 2,
    "brezen": 3,
    "b.rezen": 3,
    "března": 3,
    "březnu": 3,
    "duben": 4,
    "dubna": 4,
    "dubnu": 4,
    "kveten": 5,
    "kvten": 5,
    "kvetna": 5,
    "květen": 5,
    "května": 5,
    "květnu": 5,
    "cerven": 6,
    "cervna": 6,
    "cervnu": 6,
    "cervenec": 7,
    "cervence": 7,
    "cervencu": 7,
    # Slovak (subset)
    "januar": 1,
    "januara": 1,
    "februar": 2,
    "februara": 2,
    "marec": 3,
    "marca": 3,
    "aprıl": 4,
    "april": 4,
    "aprila": 4,
    "maj": 5,
    "maja": 5,
    "jun": 6,
    "juna": 6,
    "jul": 7,
    "jula": 7,
    # With diacritics removed, above should be enough.
}


def _strip_diacritics(s: str) -> str:
    # Normalize to NFKD and remove combining diacritics.
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s


def parse_date_to_iso(s: str) -> str | None:
    """
    Normalizuje pole `datum` na ISO formát YYYY-MM-DD.
    - Pokud je vstup prázdný, vrací None.
    - Pokud se datum nepodaří vyparsovat, vrací None (abychom "neřešili chyby").
    """
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None

    s_low = s.lower().strip()
    s_low = s_low.replace(",", "")

    # ISO: 2026-01-16
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s_low)
    if m:
        y, mo, d = map(int, m.groups())
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None

    # dd.mm.yyyy: 15.01.2026
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s_low)
    if m:
        d, mo, y = map(int, m.groups())
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None

    # d/m/yy or d/m/yyyy: 17/1/26, 14/4/26, 5/4/2026
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", s_low)
    if m:
        d, mo, y_raw = m.groups()
        d = int(d)
        mo = int(mo)
        y = int(y_raw)
        if y_raw and len(y_raw) == 2:
            y = 2000 + y
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None

    # English month name: "January 18 2026", "March 4 2026", ...
    tokens = re.split(r"\s+", s_low.strip())
    tokens_clean = [t.strip(".") for t in tokens if t]
    if len(tokens_clean) >= 3:
        # Month Day Year: MonthName DD YYYY
        if tokens_clean[0].isalpha() and tokens_clean[-1].isdigit() and tokens_clean[1].isdigit():
            mo_name = _strip_diacritics(tokens_clean[0])
            if mo_name in MONTH_EN:
                mo = MONTH_EN[mo_name]
                d = int(tokens_clean[1])
                y = int(tokens_clean[-1])
                try:
                    return date(y, mo, d).isoformat()
                except ValueError:
                    return None

        # Day Month Year: DD MonthName YYYY (often with dot after DD)
        if tokens_clean[0].isdigit() and tokens_clean[-1].isdigit():
            d = int(tokens_clean[0])
            y = int(tokens_clean[-1])
            # Month token is expected at tokens_clean[1]
            mo_token = tokens_clean[1]
            mo_token_norm = _strip_diacritics(mo_token)
            if mo_token_norm in MONTH_CS_SK:
                mo = MONTH_CS_SK[mo_token_norm]
                try:
                    return date(y, mo, d).isoformat()
                except ValueError:
                    return None

    return None


RATING_MAP = {
    # Czech/Slovak
    "spatne": 1,
    "zle": 1,
    "hrozne": 2,
    "ok": 3,
    "prumerne": 5,
    "průměrne": 5,
    "dobre": 7,
    "dobry": 7,
    "vyborne": 9,
    "výborne": 9,
    # English
    "bad": 1,
    "terrible": 1,
    "hrozne": 2,  # (as in the sample data)
    "good": 8,
    "ok": 3,
    "excellent": 10,
    "amazing": 10,
    "great": 9,
    "decent": 4,
    "mostly": 4,
}


def parse_rating_to_1_10(s: str) -> int | None:
    """
    Normalizuje pole `hodnoceni`:
    - Číselné hodnoty ponechá (pokud jsou).
    - Textové mapuje na škálu 1-10.
    - Pokud je vstup prázdný, vrací None.
    - Pokud se nedá mapovat, vrací None (neopravujeme chyby).
    """
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None

    if re.fullmatch(r"\d+", s):
        v = int(s)
        return v

    s_low = s.lower().strip()
    # Small cleanup (optional): remove trailing punctuation
    s_low = s_low.strip("!?.;:,")

    if s_low in RATING_MAP:
        return RATING_MAP[s_low]

    # Try diacritics-insensitive lookup for Czech/Slovak variants.
    s_norm = _strip_diacritics(s_low)
    if s_norm in RATING_MAP:
        return RATING_MAP[s_norm]

    return None


def main() -> None:
    with open(INPUT_CSV, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=",")
        rows = list(reader)

    header = rows[0]
    body = rows[1:]
    idx = {name: i for i, name in enumerate(header)}

    required = ["id", "jmeno", "email", "datum", "kategorie", "hodnoceni", "komentar", "jazyk"]
    for col in required:
        if col not in idx:
            raise RuntimeError(f"Chybí sloupec: {col}")

    out_header = header[:]  # keep same columns

    normalized_rows = []
    data_for_dashboard = []
    for r in body:
        r2 = r[:]

        datum_iso = parse_date_to_iso(r[idx["datum"]])
        r2[idx["datum"]] = datum_iso if datum_iso is not None else r2[idx["datum"]]

        rating = parse_rating_to_1_10(r[idx["hodnoceni"]])
        if rating is None:
            # Keep original (including empty) to avoid changing "missing/error" behavior.
            r2[idx["hodnoceni"]] = r2[idx["hodnoceni"]]
        else:
            r2[idx["hodnoceni"]] = str(rating)

        normalized_rows.append(r2)

        # Build JSON row for dashboard (use separate normalized fields if needed)
        data_for_dashboard.append(
            {
                "id": r2[idx["id"]],
                "jmeno": r2[idx["jmeno"]],
                "email": r2[idx["email"]],
                "datum": r2[idx["datum"]],
                "kategorie": r2[idx["kategorie"]],
                "hodnoceni": r2[idx["hodnoceni"]],
                "hodnoceni_num": int(r2[idx["hodnoceni"]]) if r2[idx["hodnoceni"]].strip().isdigit() else None,
                "komentar": r2[idx["komentar"]],
                "jazyk": r2[idx["jazyk"]],
            }
        )

    # Write normalized CSV
    with open(OUTPUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=",")
        writer.writerow(out_header)
        writer.writerows(normalized_rows)

    # Create interactive HTML dashboard
    distinct_lang = sorted({row["jazyk"] for row in data_for_dashboard if row["jazyk"].strip()})
    distinct_cat = sorted({row["kategorie"] for row in data_for_dashboard if row["kategorie"].strip()})

    html = f"""<!doctype html>
<html lang="cs">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Feedback dashboard (normalizováno)</title>
  <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 16px; }}
    .row {{ display: flex; gap: 16px; flex-wrap: wrap; }}
    .card {{ flex: 1 1 360px; min-width: 320px; border: 1px solid #ddd; border-radius: 8px; padding: 12px; }}
    label {{ display: block; margin-bottom: 6px; font-weight: 600; }}
    select, input {{ padding: 8px; min-width: 220px; }}
    #tableWrap {{ max-height: 340px; overflow: auto; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #eee; padding: 6px 8px; font-size: 12px; text-align: left; }}
    th {{ background: #fafafa; }}
  </style>
</head>
<body>
  <h2>Feedback dashboard (normalizováno: datum + hodnocení)</h2>

  <div class="row" style="align-items:flex-end;">
    <div class="card">
      <label for="langSel">Jazyk</label>
      <select id="langSel">
        <option value="ALL">Vše</option>
        {''.join([f'<option value="{lang}">{lang}</option>' for lang in distinct_lang])}
      </select>
    </div>

    <div class="card">
      <label for="catSel">Kategorie</label>
      <select id="catSel">
        <option value="ALL">Vše</option>
        {''.join([f'<option value="{cat}">{cat}</option>' for cat in distinct_cat])}
      </select>
    </div>

    <div class="card">
      <label for="ratingRange">Hodnocení</label>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <div>
          <div style="font-size:12px; font-weight:600; margin-bottom:4px;">Min</div>
          <input id="ratingMin" type="number" min="1" max="10" value="1" style="min-width:90px;"/>
        </div>
        <div>
          <div style="font-size:12px; font-weight:600; margin-bottom:4px;">Max</div>
          <input id="ratingMax" type="number" min="1" max="10" value="10" style="min-width:90px;"/>
        </div>
      </div>
      <div style="margin-top:10px; font-size:12px; color:#555;">
        Pozn.: řádky bez `hodnoceni` jsou vynechány z grafů.
      </div>
    </div>
  </div>

  <div class="row">
    <div class="card">
      <h3 style="margin-top:0;">Distribuce hodnocení</h3>
      <div id="histChart" style="height:320px;"></div>
    </div>

    <div class="card">
      <h3 style="margin-top:0;">Průměrné hodnocení podle kategorie</h3>
      <div id="avgByCat" style="height:320px;"></div>
    </div>
  </div>

  <div class="row">
    <div class="card">
      <h3 style="margin-top:0;">Trend podle měsíce (průměr)</h3>
      <div id="trendMonth" style="height:340px;"></div>
    </div>

    <div class="card" style="flex: 1 1 480px;">
      <h3 style="margin-top:0;">Ukázka řádků (filtrováno)</h3>
      <div id="tableWrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Datum</th>
              <th>Jazyk</th>
              <th>Kategorie</th>
              <th>Hodnocení</th>
              <th>Komentář</th>
            </tr>
          </thead>
          <tbody id="rowsTbody"></tbody>
        </table>
      </div>
      <div style="margin-top:8px; font-size:12px; color:#555;">
        Zobrazeno prvních 25 řádků.
      </div>
    </div>
  </div>

<script>
  const RAW_DATA = {json.dumps(data_for_dashboard, ensure_ascii=False)};

  const langSel = document.getElementById('langSel');
  const catSel = document.getElementById('catSel');
  const ratingMin = document.getElementById('ratingMin');
  const ratingMax = document.getElementById('ratingMax');
  const tbody = document.getElementById('rowsTbody');

  function normMonth(isoDateStr) {{
    // isoDateStr expected as YYYY-MM-DD
    if (!isoDateStr || isoDateStr.length < 7) return null;
    return isoDateStr.slice(0, 7);
  }}

  function getFiltered() {{
    const lang = langSel.value;
    const cat = catSel.value;
    const minV = Number(ratingMin.value);
    const maxV = Number(ratingMax.value);

    return RAW_DATA.filter(row => {{
      if (lang !== 'ALL' && row.jazyk !== lang) return false;
      if (cat !== 'ALL' && row.kategorie !== cat) return false;
      const r = row.hodnoceni_num;
      if (r === null) return false; // omit missing ratings from charts
      if (r < minV || r > maxV) return false;
      return true;
    }});
  }}

  function render() {{
    const data = getFiltered();

    // Histogram counts 1..10
    const counts = Array.from({{length:10}}, (_,i)=>0);
    for (const row of data) {{
      const r = row.hodnoceni_num;
      if (r >= 1 && r <= 10) counts[r-1] += 1;
    }}

    const xVals = Array.from({{length:10}}, (_,i)=> (i+1).toString());
    Plotly.newPlot('histChart', [
      {{
        x: xVals,
        y: counts,
        type: 'bar'
      }}
    ], {{
      margin: {{l:40,r:10,t:10,b:40}},
      xaxis: {{title: 'Hodnocení (1-10)'}},
      yaxis: {{title: 'Počet'}}
    }}, {{responsive:true}});

    // Average rating by category (from filtered)
    const byCat = {{}};
    for (const row of data) {{
      const k = row.kategorie || '(neuvedeno)';
      if (!byCat[k]) byCat[k] = {{sum:0, n:0}};
      byCat[k].sum += row.hodnoceni_num;
      byCat[k].n += 1;
    }}
    const cats = Object.keys(byCat).sort();
    const avgs = cats.map(c => byCat[c].sum / byCat[c].n);
    Plotly.newPlot('avgByCat', [
      {{
        x: cats,
        y: avgs,
        type: 'bar'
      }}
    ], {{
      margin: {{l:60,r:10,t:10,b:80}},
      xaxis: {{title: 'Kategorie', tickangle: -30}},
      yaxis: {{title: 'Průměrné hodnocení (1-10)'}}
    }}, {{responsive:true}});

    // Trend by month (YYYY-MM)
    const byMonth = {{}};
    for (const row of data) {{
      const m = normMonth(row.datum);
      if (!m) continue;
      if (!byMonth[m]) byMonth[m] = {{sum:0, n:0}};
      byMonth[m].sum += row.hodnoceni_num;
      byMonth[m].n += 1;
    }}
    const months = Object.keys(byMonth).sort();
    const trend = months.map(m => byMonth[m].sum / byMonth[m].n);
    Plotly.newPlot('trendMonth', [
      {{
        x: months,
        y: trend,
        mode: 'lines+markers',
        type: 'scatter'
      }}
    ], {{
      margin: {{l:50,r:10,t:10,b:40}},
      xaxis: {{title: 'Měsíc'}},
      yaxis: {{title: 'Průměrné hodnocení (1-10)'}}
    }}, {{responsive:true}});

    // Table preview
    const preview = data.slice(0, 25);
    tbody.innerHTML = '';
    for (const row of preview) {{
      const tr = document.createElement('tr');
      const komentarShort = (row.komentar || '').length > 90 ? (row.komentar || '').slice(0, 87) + '...' : (row.komentar || '');
      tr.innerHTML = `
        <td>${{row.id}}</td>
        <td>${{row.datum || ''}}</td>
        <td>${{row.jazyk || ''}}</td>
        <td>${{row.kategorie || ''}}</td>
        <td>${{row.hodnoceni_num}}</td>
        <td>${{komentarShort}}</td>
      `;
      tbody.appendChild(tr);
    }}
  }}

  function syncAndRender() {{
    let minV = Number(ratingMin.value);
    let maxV = Number(ratingMax.value);
    if (Number.isNaN(minV)) minV = 1;
    if (Number.isNaN(maxV)) maxV = 10;
    if (minV < 1) minV = 1;
    if (maxV > 10) maxV = 10;
    if (minV > maxV) {{ const tmp = minV; minV = maxV; maxV = tmp; }}
    ratingMin.value = minV;
    ratingMax.value = maxV;
    render();
  }}

  langSel.addEventListener('change', syncAndRender);
  catSel.addEventListener('change', syncAndRender);
  ratingMin.addEventListener('input', syncAndRender);
  ratingMax.addEventListener('input', syncAndRender);
  syncAndRender();
</script>
</body>
</html>
"""

    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    print("OK")
    print(f"Normalized CSV: {OUTPUT_CSV}")
    print(f"Dashboard HTML: {OUTPUT_HTML}")


if __name__ == "__main__":
    main()

