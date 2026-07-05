"""材质伤害表解析 / 载荷组装测试。"""

from __future__ import annotations

from bf2_weapon_editor import material_table as MT

DEFINE = (
    'Material.active 0\r\n'
    'Material.name "Default"\r\n'
    'Material.active 38\r\n'
    'Material.name "Bullet_small_arms"\r\n'
    'Material.active 25\r\n'
    'Material.name "Human_head"\r\n'
    'Material.active 23\r\n'
    'Material.name "Human_bodyarmour"\r\n'
)

SETTINGS = (
    "Run MaterialManagerdefine.con\r\n"
    "MaterialManager.createCell 38 25\r\n"
    "MaterialManager.damageMod 3\r\n"
    "MaterialManager.createCell 38 23\r\n"
    "MaterialManager.damageMod 0.66\r\n"
    "MaterialManager.createCell 38 0\r\n"          # no damageMod -> default 1.0
)


def test_parse_names():
    names = MT.parse_material_names(DEFINE)
    assert names[38] == "Bullet_small_arms"
    assert names[25] == "Human_head"
    assert names[0] == "Default"


def test_parse_table_defaults_and_overrides():
    table = MT.parse_damage_table(SETTINGS)
    assert table[(38, 25)] == 3.0
    assert table[(38, 23)] == 0.66
    assert table[(38, 0)] == 1.0           # createCell with no damageMod -> 1.0


def test_payload_orientation_rows_are_attackers():
    names = MT.parse_material_names(DEFINE)
    table = MT.parse_damage_table(SETTINGS)
    p = MT.build_payload(names, table, source="x")
    # attacker 38 is the only row; defenders 0,23,25 are columns (sorted)
    assert [r["id"] for r in p["rows"]] == [38]
    assert [c["id"] for c in p["cols"]] == [0, 23, 25]
    row_name = p["rows"][0]["name"]
    assert row_name == "Bullet_small_arms"
    # locate the headshot cell and confirm value + names
    ci = {c["id"]: i for i, c in enumerate(p["cols"])}
    head_col = ci[25]
    cell = next(c for c in p["cells"] if c[0] == 0 and c[1] == head_col)
    assert cell[2] == 3.0
    assert p["cols"][head_col]["name"] == "Human_head"


def test_payload_counts():
    p = MT.build_payload(MT.parse_material_names(DEFINE), MT.parse_damage_table(SETTINGS))
    assert p["meta"]["amp"] == 1          # 3.0
    assert p["meta"]["red"] == 1          # 0.66
    assert p["meta"]["neu"] == 1          # 1.0 default
    assert p["meta"]["nCells"] == 3


def test_build_html_injects_data_and_is_self_contained():
    html = MT.build_html(MT.parse_material_names(DEFINE), MT.parse_damage_table(SETTINGS))
    assert "/*__DATA__*/null" not in html        # placeholder replaced
    assert "Bullet_small_arms" in html
    assert "Human_head" in html
    assert "http://" not in html and "https://" not in html   # no external refs
