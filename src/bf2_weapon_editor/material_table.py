"""材质伤害表可视化。

Reads BF2's material damage table from ``Common_server.zip``:

* ``Material/materialManagerDefine.con``  — material id → name
* ``Material/materialManagerSettings.con`` — ``createCell A B`` + ``damageMod v``

Semantics (verified against the data — e.g. small-arms bullet (38) → head (25) =
3.0): ``createCell A B`` means **material A (attacker/projectile) hitting material
B (defender/target)**, and ``damageMod`` multiplies the damage.  ``> 1`` amplifies
(增伤), ``< 1`` reduces (减伤), a cell with no ``damageMod`` defaults to ``1.0``.

The module renders a self-contained interactive HTML heatmap: rows are attacking
materials, columns defending materials, cells coloured green (amplify) → red
(reduce) on a log scale, axis ticks show the material *codes*, and hovering a
cell shows both materials' code + name and the multiplier.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import webbrowser
import zipfile

DEFINE_ENTRY = "material/materialmanagerdefine.con"
SETTINGS_ENTRY = "material/materialmanagersettings.con"

_CANDIDATE_GAME_DIRS = [
    r"D:\games\Battlefield 2",
    r"C:\Program Files (x86)\EA GAMES\Battlefield 2",
    r"C:\Program Files (x86)\Electronic Arts\Battlefield 2",
    r"C:\Program Files (x86)\Steam\steamapps\common\Battlefield 2",
    r"D:\Steam\steamapps\common\Battlefield 2",
]

_ACTIVE_RE = re.compile(r"^\s*Material\.active\s+(\d+)", re.IGNORECASE)
_NAME_RE = re.compile(r'^\s*Material\.name\s+"?([^"]*?)"?\s*$', re.IGNORECASE)
_CELL_RE = re.compile(r"^\s*MaterialManager\.createCell\s+(\d+)\s+(\d+)", re.IGNORECASE)
_MOD_RE = re.compile(r"^\s*MaterialManager\.damageMod\s+([-\d.]+)", re.IGNORECASE)


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------
def parse_material_names(text: str) -> dict[int, str]:
    names: dict[int, str] = {}
    cur: int | None = None
    for line in text.splitlines():
        m = _ACTIVE_RE.match(line)
        if m:
            cur = int(m.group(1))
            names.setdefault(cur, "")
            continue
        m = _NAME_RE.match(line)
        if m and cur is not None:
            names[cur] = m.group(1)
    return names


def parse_damage_table(text: str) -> dict[tuple[int, int], float]:
    """Return ``{(attacker_id, defender_id): damageMod}`` (default 1.0)."""
    table: dict[tuple[int, int], float] = {}
    cur: tuple[int, int] | None = None
    for line in text.splitlines():
        m = _CELL_RE.match(line)
        if m:
            cur = (int(m.group(1)), int(m.group(2)))
            table[cur] = 1.0
            continue
        m = _MOD_RE.match(line)
        if m and cur is not None:
            try:
                table[cur] = float(m.group(1))
            except ValueError:
                pass
    return table


def _find_entry(zf: zipfile.ZipFile, wanted_lower: str) -> str | None:
    for n in zf.namelist():
        if n.lower() == wanted_lower or n.lower().endswith("/" + wanted_lower):
            return n
    # also match by basename
    base = wanted_lower.rsplit("/", 1)[-1]
    for n in zf.namelist():
        if n.lower().endswith(base):
            return n
    return None


def load_from_common_server(zip_path: str) -> tuple[dict[int, str], dict[tuple[int, int], float]]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        de = _find_entry(zf, DEFINE_ENTRY)
        se = _find_entry(zf, SETTINGS_ENTRY)
        if not de or not se:
            raise FileNotFoundError(
                f"压缩包内未找到材质定义/伤害表:\n  define={de}\n  settings={se}\n"
                f"（应位于 Common_server.zip 的 Material/ 目录）")
        names = parse_material_names(zf.read(de).decode("latin-1"))
        table = parse_damage_table(zf.read(se).decode("latin-1"))
    return names, table


# --------------------------------------------------------------------------
# locating Common_server.zip
# --------------------------------------------------------------------------
def find_common_server(game_dir: str | None = None, archive: str | None = None) -> str | None:
    if archive:
        return archive if os.path.isfile(archive) else None
    roots = [game_dir] if game_dir else []
    roots += _CANDIDATE_GAME_DIRS
    for root in roots:
        if not root:
            continue
        for mod in ("bf2", "xpack"):
            cand = os.path.join(root, "mods", mod, "Common_server.zip")
            if os.path.isfile(cand):
                return cand
        # also allow passing the mods dir or a dir directly containing the zip
        for cand in (os.path.join(root, "Common_server.zip"),):
            if os.path.isfile(cand):
                return cand
    return None


# --------------------------------------------------------------------------
# HTML generation
# --------------------------------------------------------------------------
def build_payload(names: dict[int, str], table: dict[tuple[int, int], float],
                  source: str = "") -> dict:
    """Assemble the JSON payload the HTML page consumes.

    Rows are the distinct **attacking** materials, columns the distinct
    **defending** materials, both sorted by id; ``cells`` are ``[row, col, mod]``.
    """
    attackers = sorted({a for a, _ in table})
    defenders = sorted({b for _, b in table})
    ri = {a: i for i, a in enumerate(attackers)}
    ci = {b: i for i, b in enumerate(defenders)}
    rows = [{"id": a, "name": names.get(a, "?") or "?"} for a in attackers]
    cols = [{"id": b, "name": names.get(b, "?") or "?"} for b in defenders]
    cells = [[ri[a], ci[b], round(v, 6)] for (a, b), v in table.items()]
    return {
        "rows": rows, "cols": cols, "cells": cells,
        "meta": {
            "source": source,
            "nRows": len(rows), "nCols": len(cols), "nCells": len(cells),
            "amp": sum(1 for v in table.values() if v > 1),
            "red": sum(1 for v in table.values() if v < 1),
            "neu": sum(1 for v in table.values() if v == 1),
        },
    }


def _color_for(v: float) -> tuple[int, int, int]:
    """Log-scaled colour: green (amplify) → grey (×1) → red (reduce)."""
    nb = (42, 47, 58)
    if abs(v - 1.0) < 1e-9:
        return nb
    if v > 1:
        t = min(1.0, math.log2(v) / 5.0)
        tgt = (60, 205, 110)          # green
    else:
        t = 1.0 if v <= 0 else min(1.0, -math.log2(v) / 5.0)
        tgt = (232, 72, 80)           # red
    f = 0.32 + 0.68 * t
    return tuple(round(nb[i] + (tgt[i] - nb[i]) * f) for i in range(3))


def _hex(c: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % c


def _table_html(rows: list[dict], cols: list[dict],
                table: dict[tuple[int, int], float]) -> str:
    ri = {r["id"]: i for i, r in enumerate(rows)}
    ci = {c["id"]: j for j, c in enumerate(cols)}
    grid: dict[tuple[int, int], float] = {}
    for (a, b), v in table.items():
        grid[(ri[a], ci[b])] = v

    out = ['<table id="mx"><thead><tr><th class="corner"><div>攻&#9660;<br>防&#9654;</div></th>']
    for c in cols:
        out.append(f'<th class="col"><span>{c["id"]}</span></th>')
    out.append("</tr></thead><tbody>")
    for i, r in enumerate(rows):
        out.append(f'<tr><th class="row">{r["id"]}</th>')
        for j in range(len(cols)):
            v = grid.get((i, j))
            if v is None:
                out.append("<td></td>")
            else:
                out.append(f'<td style="background:{_hex(_color_for(v))}"></td>')
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def _legend_html() -> str:
    stops = [(0, "0"), (0.25, "¼"), (0.5, "½"), (1, "1"), (2, "2"),
             (4, "4"), (10, "10"), (32, "32+")]
    parts = ['<span class="lab">减伤</span>']
    for v, lab in stops:
        parts.append(f'<span class="sw" style="background:{_hex(_color_for(v))}" '
                     f'title="×{v}"></span><span class="lab">{lab}</span>')
    parts.append('<span class="lab">增伤</span>')
    return "".join(parts)


def build_html(names: dict[int, str], table: dict[tuple[int, int], float],
               source: str = "") -> str:
    payload = build_payload(names, table, source)
    html = _HTML_TEMPLATE
    html = html.replace("<!--TABLE-->", _table_html(payload["rows"], payload["cols"], table))
    html = html.replace("<!--LEGEND-->", _legend_html())
    html = html.replace("/*__DATA__*/null", json.dumps(payload, ensure_ascii=False))
    return html


def generate(zip_path: str, output: str | None = None, open_browser: bool = True) -> str:
    names, table = load_from_common_server(zip_path)
    html = build_html(names, table, source=zip_path)
    if output is None:
        output = os.path.join(tempfile.gettempdir(), "bf2_material_damage_table.html")
    with open(output, "w", encoding="utf-8") as f:
        f.write(html)
    if open_browser:
        webbrowser.open("file:///" + os.path.abspath(output).replace("\\", "/"))
    return output


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="战地2 材质伤害表可视化（生成交互式 HTML 热力图）")
    ap.add_argument("--archive", help="直接指定 Common_server.zip 路径")
    ap.add_argument("--game-dir", help="BF2 游戏根目录（自动定位 Common_server.zip）")
    ap.add_argument("--output", "-o", help="输出 HTML 路径（默认写入临时目录并打开）")
    ap.add_argument("--no-open", action="store_true", help="只生成，不自动打开浏览器")
    args = ap.parse_args(argv)

    zip_path = find_common_server(args.game_dir, args.archive)
    if not zip_path:
        print("未找到 Common_server.zip。请用 --archive 指定，或 --game-dir 指向游戏目录。")
        return 2
    out = generate(zip_path, args.output, open_browser=not args.no_open)
    print(f"来源: {zip_path}")
    print(f"已生成: {out}")
    return 0


# --------------------------------------------------------------------------
_HTML_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>战地2 材质伤害表</title>
<style>
  :root{ --bg:#12151b; --panel:#1b1f27; --line:#2b313b; --text:#d7dae0; --muted:#8b93a1;
         --cs:16px; --hair:#0f131a; --empty:#161b24; }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
       font-family:"Segoe UI","Microsoft YaHei UI","Microsoft YaHei",sans-serif;font-size:13px}
  header{padding:14px 18px;border-bottom:1px solid var(--line);background:var(--panel);
         position:sticky;top:0;z-index:20}
  h1{font-size:17px;margin:0 0 4px}
  .sub{color:var(--muted);font-size:12px}
  .toolbar{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:10px}
  input[type=search]{background:#12151b;border:1px solid var(--line);border-radius:7px;
       padding:6px 10px;color:var(--text);width:300px;outline:none}
  input[type=search]:focus{border-color:#5b8cff}
  .legend{display:flex;gap:2px;align-items:center;margin-left:auto}
  .legend .sw{width:26px;height:14px;display:inline-block;border:1px solid #0006}
  .legend .lab{color:var(--muted);font-size:11px;margin:0 4px}
  .hint{color:var(--muted);font-size:12px;margin-top:6px}
  b.axis{color:#e6e9ef}
  .wrap{padding:12px 18px 60px}
  .scroll{overflow:auto;max-width:100%;max-height:calc(100vh - 150px);
          border:1px solid var(--line);border-radius:8px;background:#0e1116}

  table{border-collapse:separate;border-spacing:0;table-layout:fixed}
  th,td{margin:0;padding:0}
  td{width:var(--cs);height:var(--cs);border-right:1px solid var(--hair);
     border-bottom:1px solid var(--hair);background:var(--empty)}
  th.col{position:sticky;top:0;z-index:5;height:56px;width:var(--cs);
     vertical-align:bottom;background:var(--panel);border-bottom:1px solid var(--line)}
  th.col span{writing-mode:vertical-rl;text-orientation:upright;letter-spacing:-2px;
     font:10px/1 Consolas,monospace;color:var(--muted);display:inline-block;padding-bottom:3px}
  th.row{position:sticky;left:0;z-index:5;background:var(--panel);text-align:right;
     padding:0 6px;min-width:48px;font:10px/1 Consolas,monospace;color:var(--muted);
     white-space:nowrap;border-right:1px solid var(--line)}
  th.corner{position:sticky;top:0;left:0;z-index:6;background:var(--panel);
     border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
  th.corner div{font:9px/1.25 sans-serif;color:#5b6472;padding:3px 5px;text-align:left}

  td.hl{outline:2px solid #fff;outline-offset:-2px;position:relative;z-index:1}
  th.hl{color:#ffd166 !important;background:#242c3a}
  tbody tr:hover td{filter:brightness(1.22)}
  th.match{color:#111 !important;background:#ffd166 !important}

  #tip{position:fixed;pointer-events:none;z-index:30;background:#0e1116f2;border:1px solid #5b8cff;
       border-radius:8px;padding:8px 11px;max-width:360px;box-shadow:0 8px 26px #000a;display:none}
  #tip .code{font-family:Consolas,monospace;color:#6f93d6;background:#1b2230;
       border-radius:4px;padding:0 5px;margin:0 3px}
  #tip .r{margin:2px 0}
  #tip .verdict{margin-top:6px;font-weight:700;font-size:15px}
  #tip .amp{color:#4ad07f}
  #tip .red{color:#ff6b6f}
</style></head>
<body>
<header>
  <h1>战地2 材质伤害表 · Material Damage Table</h1>
  <div class="sub" id="sub"></div>
  <div class="toolbar">
    <input type="search" id="q" placeholder="🔍 搜索材质代码或名称，高亮所在行/列…">
    <div class="legend"><!--LEGEND--></div>
  </div>
  <div class="hint">纵轴（行）= <b class="axis">攻击材质</b>（子弹/爆炸等） · 横轴（列）= <b class="axis">防御材质</b>（人体/装甲/表面等）。
     <span style="color:#4ad07f">绿=增伤</span> · <span style="color:#ff6b6f">红=减伤</span> · 灰=无变化(×1) · 深色空格=未定义。仅显示存在伤害交互的材质；移到格子上查看攻击/防御材质代码与名称。</div>
</header>
<div class="wrap"><div class="scroll" id="scroll"><!--TABLE--></div></div>
<div id="tip"></div>
<script>
const DATA = /*__DATA__*/null;
const ROWS = DATA.rows, COLS = DATA.cols, META = DATA.meta;
const NR = ROWS.length, NC = COLS.length;
const val = new Map();
for (const [r,c,v] of DATA.cells) val.set(r*NC+c, v);

document.getElementById('sub').textContent =
  `来源 ${META.source} · 攻击材质 ${META.nRows} 种 × 防御材质 ${META.nCols} 种 · `
  + `已定义 ${META.nCells} 格（增伤 ${META.amp} · 减伤 ${META.red} · 无变化 ${META.neu}）`;

const table = document.getElementById('mx');
const theadRow = table.tHead.rows[0];
const tbody = table.tBodies[0];
const tip = document.getElementById('tip');
let hCell=null, hRow=null, hCol=null;
function clearHL(){ if(hCell)hCell.classList.remove('hl'); if(hRow)hRow.classList.remove('hl');
  if(hCol)hCol.classList.remove('hl'); hCell=hRow=hCol=null; }
function fmt(v){ return (Math.round(v*1000)/1000).toString(); }

tbody.addEventListener('mousemove', e=>{
  const td = e.target.closest('td');
  if(!td){ clearHL(); tip.style.display='none'; return; }
  const i = td.parentNode.rowIndex - 1;   // thead occupies rowIndex 0
  const j = td.cellIndex - 1;             // first cell is the row header
  if(i<0||i>=NR||j<0||j>=NC){ clearHL(); tip.style.display='none'; return; }
  if(td!==hCell){
    clearHL();
    hCell=td; hCell.classList.add('hl');
    hRow=td.parentNode.cells[0]; hRow.classList.add('hl');
    hCol=theadRow.cells[j+1]; hCol.classList.add('hl');
  }
  showTip(e,i,j);
});
tbody.addEventListener('mouseleave', ()=>{ clearHL(); tip.style.display='none'; });

function showTip(e,i,j){
  const a=ROWS[i], d=COLS[j], v=val.get(i*NC+j);
  let verdict, cls='';
  if(v===undefined){ verdict='未定义（游戏内默认约 ×1.0）'; }
  else if(Math.abs(v-1)<1e-9){ verdict='无变化 ×1.0'; }
  else if(v>1){ verdict=`增伤 ×${fmt(v)}  (+${Math.round((v-1)*100)}%)`; cls='amp'; }
  else{ verdict=`减伤 ×${fmt(v)}  (${Math.round((v-1)*100)}%)`; cls='red'; }
  tip.innerHTML =
    `<div class="r"><b class="axis">攻击材质 (行)</b>：<span class="code">${a.id}</span> ${a.name}</div>`+
    `<div class="r"><b class="axis">防御材质 (列)</b>：<span class="code">${d.id}</span> ${d.name}</div>`+
    `<div class="verdict ${cls}">${verdict}</div>`;
  tip.style.display='block';
  let x=e.clientX+16, y=e.clientY+16;
  const w=tip.offsetWidth, h=tip.offsetHeight;
  if(x+w>innerWidth-8) x=e.clientX-w-16;
  if(y+h>innerHeight-8) y=e.clientY-h-16;
  tip.style.left=x+'px'; tip.style.top=y+'px';
}

document.getElementById('q').addEventListener('input', e=>{
  const s=e.target.value.trim().toLowerCase();
  theadRow.querySelectorAll('th.match').forEach(el=>el.classList.remove('match'));
  for(const tr of tbody.rows) tr.cells[0].classList.remove('match');
  if(!s) return;
  ROWS.forEach((m,i)=>{ if(String(m.id)===s||m.name.toLowerCase().includes(s))
     tbody.rows[i].cells[0].classList.add('match'); });
  COLS.forEach((m,j)=>{ if(String(m.id)===s||m.name.toLowerCase().includes(s))
     theadRow.cells[j+1].classList.add('match'); });
});
</script>
</body></html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
