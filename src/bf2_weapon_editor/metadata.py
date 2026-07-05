"""武器字段的中文标签与含义解释。

For every known ``.tweak`` field this maps the raw ``ObjectTemplate`` path to a
Chinese label, an explanation of what it does, a unit, an input type and a
category.  The GUI uses this so each editable field shows *both* the original
engine field name **and** a human explanation, as requested.

Unknown fields still render — :func:`get_meta` derives a reasonable category
and label from the path prefix so nothing is ever hidden from the user.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---- input types -----------------------------------------------------------
INT = "int"
FLOAT = "float"
BOOL = "bool"      # engine 0/1
TEXT = "text"      # free text: paths, CRD strings, multi-number tuples


@dataclass(frozen=True)
class FieldMeta:
    label: str            # 中文标签
    desc: str             # 中文含义解释
    input_type: str = TEXT
    unit: str = ""        # 单位（如 秒、发/分钟、米）
    category: str = "other"


# ---- categories (ordered; expanded=True 默认展开) --------------------------
@dataclass(frozen=True)
class Category:
    key: str
    title: str            # 中文分类名
    expanded: bool = True


CATEGORIES: list[Category] = [
    Category("fire", "① 开火 / 射速"),
    Category("ammo", "② 弹药 / 换弹"),
    Category("projectile", "③ 伤害 / 弹道"),
    Category("recoil", "④ 后坐力"),
    Category("deviation", "⑤ 精度 / 散布"),
    Category("zoom", "⑥ 瞄准 / 缩放"),
    Category("detonation", "⑦ 爆炸 / 引爆"),
    Category("penetrate", "⑧ 穿透"),
    Category("weaponHud", "⑨ HUD / 准星", expanded=False),
    Category("handling", "⑩ 操作 / 切换", expanded=False),
    Category("sound", "⑪ 声音", expanded=False),
    Category("structure", "⑫ 模型 / 结构", expanded=False),
    Category("meta", "⑬ 元数据", expanded=False),
    Category("other", "⑭ 其他 / 未分类", expanded=False),
]

CATEGORY_TITLES = {c.key: c.title for c in CATEGORIES}
CATEGORY_ORDER = {c.key: i for i, c in enumerate(CATEGORIES)}


# ---- the field dictionary --------------------------------------------------
FIELD_METADATA: dict[str, FieldMeta] = {
    # ===== ① 开火 / 射速 (SingleFireComp / AutoFireComp) ==================
    "fire.roundsPerMinute": FieldMeta(
        "射速 (RPM)", "每分钟发射的子弹数。数值越大开火越快。全自动武器的核心手感参数。",
        INT, "发/分钟", "fire"),
    "fire.addFireRate": FieldMeta(
        "开火模式档位", "为武器增加一个可切换的开火模式/射速档（每出现一次=一个档位）。"
        "常见 0=单发, 1=全自动/连发。", TEXT, "", "fire"),
    "fire.autoFireMode": FieldMeta(
        "自动开火模式", "自动开火的模式设定。", TEXT, "", "fire"),
    "fire.fireInCameraDof": FieldMeta(
        "景深内开火", "是否仅在相机景深范围内生成开火特效 (1=是)。", BOOL, "", "fire"),
    "fire.batchSize": FieldMeta(
        "每次射出弹丸数", "一次开火同时生成的弹丸数量。霰弹枪一枪多颗即靠此值 (>1)。",
        INT, "颗", "fire"),
    "fire.projectileStartPosition": FieldMeta(
        "弹丸生成位置", "子弹生成点相对武器的偏移 x/y/z（米）。", TEXT, "米", "fire"),
    "fire.projectileStartRotation": FieldMeta(
        "弹丸生成旋转", "子弹生成时的初始旋转 pitch/yaw/roll。", TEXT, "度", "fire"),
    "fire.fireLaunchDelay": FieldMeta(
        "开火延迟", "扣下扳机到子弹实际射出之间的延迟。", FLOAT, "秒", "fire"),
    "fire.fireLaunchDelaySoft": FieldMeta(
        "软开火延迟", "较软性的开火发射延迟。", FLOAT, "秒", "fire"),
    "fire.pullBackTime": FieldMeta(
        "扳机回位时间", "开火后扳机/机构复位所需时间。", FLOAT, "秒", "fire"),
    "fire.maxProjectilesInWorld": FieldMeta(
        "世界内最大弹丸数", "该武器同时存在于世界中的子弹上限（如地雷/C4 数量上限）。",
        INT, "个", "fire"),
    "fire.busyUntilButtonRelease": FieldMeta(
        "松开才可再次开火", "必须松开开火键才能再次开火 (1=是，半自动特性)。", BOOL, "", "fire"),
    "fire.altFireInput": FieldMeta(
        "副开火按键", "绑定到副开火功能的输入键 ID。", TEXT, "", "fire"),
    "fire.onlyFireWhenProne": FieldMeta(
        "仅卧姿可开火", "只有卧倒时才能开火 (1=是，如部署式武器)。", BOOL, "", "fire"),
    "fire.showWeaponAfterReloadDelay": FieldMeta(
        "换弹后显示武器延迟", "换弹后重新显示武器模型的延迟。", FLOAT, "秒", "fire"),
    "fire.hideWeaponAfterReloadDelay": FieldMeta(
        "换弹后隐藏武器延迟", "换弹时隐藏武器模型的延迟。", FLOAT, "秒", "fire"),
    "fire.dropWeaponAfterReloadDelay": FieldMeta(
        "换弹后丢弃延迟", "一次性武器（如 AT）发射后丢弃的延迟。", FLOAT, "秒", "fire"),
    "fire.radioMessageDelay": FieldMeta(
        "无线电消息延迟", "开火触发无线电语音的延迟。", FLOAT, "秒", "fire"),
    "fire.detonatorObject": FieldMeta(
        "引爆器对象", "配套的引爆器对象模板（C4 等）。", TEXT, "", "fire"),

    # ===== ② 弹药 / 换弹 (DefaultAmmoComp) ================================
    "ammo.magSize": FieldMeta(
        "弹匣容量", "每个弹匣的子弹数（打空前可连续射出的发数）。", INT, "发", "ammo"),
    "ammo.nrOfMags": FieldMeta(
        "弹匣数量", "携带的弹匣总数（含当前弹匣）。总备弹 = 弹匣容量 × 弹匣数量。",
        INT, "个", "ammo"),
    "ammo.reloadTime": FieldMeta(
        "换弹时间", "完成一次换弹所需时间。", FLOAT, "秒", "ammo"),
    "ammo.ammoType": FieldMeta(
        "弹药类型 ID", "弹药种类编号，用于与补给箱/共享弹药匹配。", INT, "", "ammo"),
    "ammo.minimumTimeUntilReload": FieldMeta(
        "换弹最短间隔", "开火后到允许换弹的最短时间。", FLOAT, "秒", "ammo"),
    "ammo.reloadWithoutPlayer": FieldMeta(
        "无人换弹", "无玩家操作时也能自动装填 (1=是，多见于固定/载具武器)。", BOOL, "", "ammo"),
    "ammo.autoReload": FieldMeta(
        "自动换弹", "弹匣打空后自动开始换弹 (1=是)。", BOOL, "", "ammo"),
    "ammo.instantReloadOnEnable": FieldMeta(
        "切枪即满弹", "切换到该武器时立即装满 (1=是)。", BOOL, "", "ammo"),
    "ammo.toggleWhenNoAmmo": FieldMeta(
        "无弹自动换枪", "备弹耗尽时自动切换到其他武器 (1=是)。", BOOL, "", "ammo"),
    "ammo.changeMagAt": FieldMeta(
        "换弹匣触发余量", "剩余多少发时判定为需要更换弹匣（影响换弹动画）。", INT, "发", "ammo"),
    "ammo.replenishingType": FieldMeta(
        "补给类型", "弹药自动回补的方式/类型。", TEXT, "", "ammo"),
    "ammo.reloadAmount": FieldMeta(
        "单次装填量", "每次装填补充的弹量。", INT, "", "ammo"),
    "ammo.firstShotExtraTime": FieldMeta(
        "首发额外延迟", "换弹后第一发的额外准备时间。", FLOAT, "秒", "ammo"),
    "ammo.lastShotExtraTime": FieldMeta(
        "末发额外延迟", "打完最后一发的额外时间。", FLOAT, "秒", "ammo"),

    # ===== ③ 伤害 / 弹道 (GenericProjectile / 武器初速) ===================
    "damage": FieldMeta(
        "最大伤害", "子弹在最近距离（开始衰减前）的伤害值。玩家满血通常 100。",
        FLOAT, "", "projectile"),
    "minDamage": FieldMeta(
        "最小伤害", "子弹衰减到最远后的最低伤害。配合下方衰减距离决定伤害曲线。",
        FLOAT, "", "projectile"),
    "velocity": FieldMeta(
        "子弹初速", "子弹出膛速度。与存活时间共同决定弹道下坠与最大射程。", FLOAT, "米/秒", "projectile"),
    "timeToLive": FieldMeta(
        "子弹存活时间", "子弹存在的时长，格式 CRD_NONE/秒/0/0。最大射程 ≈ 初速 × 存活时间。",
        TEXT, "秒", "projectile"),
    "distToStartLoseDamage": FieldMeta(
        "伤害衰减起点", "超过该距离后伤害开始从『最大伤害』向『最小伤害』线性衰减。",
        FLOAT, "米", "projectile"),
    "distToMinDamage": FieldMeta(
        "伤害衰减终点", "达到该距离后伤害降到『最小伤害』并不再降低。", FLOAT, "米", "projectile"),
    "material": FieldMeta(
        "子弹材质 ID", "子弹的材质编号，决定命中不同表面的效果与伤害修正。", INT, "", "projectile"),
    "gravityModifier": FieldMeta(
        "重力系数", "作用在子弹上的重力倍率，越大下坠越明显。", FLOAT, "", "projectile"),
    "drag": FieldMeta(
        "空气阻力", "子弹飞行受到的阻力系数。", FLOAT, "", "projectile"),
    "damageOwner": FieldMeta(
        "伤害发射者", "子弹/爆炸是否会伤到发射者本人 (1=是)。", BOOL, "", "projectile"),
    "tracerTemplate": FieldMeta(
        "曳光弹模板", "曳光效果使用的对象模板。", TEXT, "", "projectile"),
    "tracerInterval": FieldMeta(
        "曳光间隔", "每隔多少发出现一颗曳光弹。", INT, "发", "projectile"),
    "tracerScaler": FieldMeta("曳光缩放", "曳光弹视觉缩放系数。", FLOAT, "", "projectile"),
    "minTracerScaler": FieldMeta("曳光最小缩放", "曳光弹最小缩放。", FLOAT, "", "projectile"),
    "maxTracerScaler": FieldMeta("曳光最大缩放", "曳光弹最大缩放。", FLOAT, "", "projectile"),
    "tracerSizeModifier": FieldMeta("曳光尺寸修正", "曳光弹尺寸修正系数。", FLOAT, "", "projectile"),

    # ===== ④ 后坐力 (SoldierBasedRecoilComp) =============================
    "recoil.hasRecoilForce": FieldMeta(
        "启用后坐力", "是否对士兵施加后坐力 (1=是)。", BOOL, "", "recoil"),
    "recoil.recoilForceUp": FieldMeta(
        "垂直后坐力", "每发向上的后坐力，格式 CRD_UNIFORM/最小/最大/0（随机区间）。数值越大枪口越往上跳。",
        TEXT, "", "recoil"),
    "recoil.recoilForceLeftRight": FieldMeta(
        "水平后坐力", "每发左右晃动，格式 CRD_UNIFORM/左/右/0。决定枪口横向偏移。", TEXT, "", "recoil"),
    "recoil.zoomModifier": FieldMeta(
        "开镜后坐力倍率", "开镜（瞄准）时后坐力的乘数，<1 表示开镜后坐更小更稳。", FLOAT, "", "recoil"),
    "recoil.recoilGraphExponent": FieldMeta(
        "后坐恢复曲线指数", "后坐力恢复曲线的指数，影响准星回正的快慢形状。", FLOAT, "", "recoil"),
    "recoil.recoilGraphTotalMovement": FieldMeta(
        "后坐总位移", "后坐力曲线的总位移量。", FLOAT, "", "recoil"),
    "recoil.recoilGraphFrameCount": FieldMeta(
        "后坐曲线帧数", "后坐力恢复曲线的帧数（时长）。", INT, "帧", "recoil"),
    "recoil.goBackOnRecoil": FieldMeta(
        "后坐回正", "开火后视角是否自动回到原位 (1=是)。", BOOL, "", "recoil"),

    # ===== ⑤ 精度 / 散布 (SoldierDeviationComp) ==========================
    "deviation.minDev": FieldMeta(
        "最小散布", "基础不精确度（弹着圆锥的最小角度），越小越精准。", FLOAT, "", "deviation"),
    "deviation.setFireDev": FieldMeta(
        "开火散布", "开火造成的散布，格式 每发增量 最大值 恢复。连续射击时精度下降的主因。",
        TEXT, "", "deviation"),
    "deviation.setTurnDev": FieldMeta(
        "转身散布", "快速转动视角带来的散布（通常 4 个参数）。", TEXT, "", "deviation"),
    "deviation.setSpeedDev": FieldMeta(
        "移动散布", "移动速度带来的散布（走动/奔跑时更不准）。", TEXT, "", "deviation"),
    "deviation.setMiscDev": FieldMeta(
        "杂项散布", "跳跃、落地等其他动作带来的散布。", TEXT, "", "deviation"),
    "deviation.devModStand": FieldMeta(
        "站姿散布倍率", "站立时的散布乘数（通常最大）。", FLOAT, "", "deviation"),
    "deviation.devModCrouch": FieldMeta(
        "蹲姿散布倍率", "蹲下时的散布乘数（比站立小）。", FLOAT, "", "deviation"),
    "deviation.devModLie": FieldMeta(
        "卧姿散布倍率", "卧倒时的散布乘数（通常最小，最稳）。", FLOAT, "", "deviation"),
    "deviation.devModZoom": FieldMeta(
        "开镜散布倍率", "开镜瞄准时的散布乘数，<1 表示开镜更准。", FLOAT, "", "deviation"),
    "deviation.subProjectileDev": FieldMeta(
        "子弹丸散布", "霰弹每颗弹丸之间的散布范围（决定霰弹扩散）。", TEXT, "", "deviation"),

    # ===== ⑥ 瞄准 / 缩放 (DefaultZoomComp) ===============================
    "zoom.addZoomFactor": FieldMeta(
        "缩放倍率档", "添加一个视角缩放档（每出现一次=一档）。0=腰射不缩放，>0=开镜倍率(越大视野越窄=倍率越高)。",
        FLOAT, "", "zoom"),
    "zoom.zoomDelay": FieldMeta(
        "开镜时间", "从腰射切换到开镜（或档位间切换）的过渡时间。", FLOAT, "秒", "zoom"),
    "zoom.zoomLod": FieldMeta(
        "开镜模型 LOD", "开镜时使用的模型细节层级索引。", INT, "", "zoom"),
    "zoom.disableMuzzleWhenZoomed": FieldMeta(
        "开镜隐藏枪口火光", "开镜时是否隐藏枪口特效 (1=是)。", BOOL, "", "zoom"),
    "zoom.changeFovDelay": FieldMeta(
        "视野切换延迟", "改变 FOV（视野）的延迟。", FLOAT, "秒", "zoom"),
    "zoom.zoomOutAfterFire": FieldMeta(
        "开火后退镜", "开火后是否自动退出瞄准 (1=是，多见于狙击枪拉栓)。", BOOL, "", "zoom"),

    # ===== ⑦ 爆炸 / 引爆 (DefaultDetonationComp) =========================
    "detonation.explosionRadius": FieldMeta(
        "爆炸半径", "造成伤害的爆炸范围半径。", FLOAT, "米", "detonation"),
    "detonation.explosionDamage": FieldMeta(
        "爆炸伤害", "爆炸中心的伤害值（随距离衰减）。", FLOAT, "", "detonation"),
    "detonation.explosionForce": FieldMeta(
        "爆炸冲击力", "爆炸对物体/载具施加的物理冲击力。", FLOAT, "", "detonation"),
    "detonation.explosionMaterial": FieldMeta(
        "爆炸材质 ID", "爆炸使用的材质编号（决定伤害类型）。", INT, "", "detonation"),
    "detonation.detectionRadius": FieldMeta(
        "触发探测半径", "地雷等的敌人探测触发半径。", FLOAT, "米", "detonation"),
    "detonation.triggerRadius": FieldMeta(
        "触发半径", "触发引爆的接近半径。", FLOAT, "米", "detonation"),
    "detonation.triggerType": FieldMeta(
        "触发类型", "引爆触发方式（接触/接近/遥控等）。", TEXT, "", "detonation"),
    "detonation.timeUntilCanDetonate": FieldMeta(
        "可引爆延迟", "布置后到可以引爆的最短时间（防止瞬爆）。", FLOAT, "秒", "detonation"),
    "detonation.detonateOnWaterCollision": FieldMeta(
        "入水引爆", "碰到水面是否引爆 (1=是)。", BOOL, "", "detonation"),
    "detonation.maxDepthForExplosion": FieldMeta(
        "最大引爆深度", "允许发生爆炸的最大水深/深度。", FLOAT, "米", "detonation"),
    "detonation.endEffectTemplate": FieldMeta(
        "爆炸特效模板", "爆炸时播放的特效对象模板。", TEXT, "", "detonation"),
    "detonation.explosionYMod": FieldMeta(
        "爆炸高度修正", "爆炸伤害在垂直方向的修正。", FLOAT, "", "detonation"),
    "armingDelay": FieldMeta(
        "武装延迟", "投掷物/炸弹落地后到可引爆的武装时间。", FLOAT, "秒", "detonation"),

    # ===== ⑧ 穿透 (DefaultPenetrateComp) =================================
    "penetrate.allowSolidPenetration": FieldMeta(
        "穿透固体", "子弹是否能穿透固体表面 (1=是)。", BOOL, "", "penetrate"),
    "penetrate.allowLiquidPenetration": FieldMeta(
        "穿透液体", "子弹是否能穿透水面等液体 (1=是)。", BOOL, "", "penetrate"),

    # ===== ⑨ HUD / 准星 (WeaponHud) ======================================
    "weaponHud.deviationFactor": FieldMeta(
        "准星散布系数", "准星随实际散布张开的比例系数。", FLOAT, "", "weaponHud"),
    "weaponHud.maxVisualDeviation": FieldMeta(
        "准星最大张开", "准星视觉上能张开的最大值。", FLOAT, "", "weaponHud"),
    "weaponHud.minVisualDeviation": FieldMeta(
        "准星最小张开", "准星视觉上的最小张开（静止时的基础大小）。", FLOAT, "", "weaponHud"),
    "weaponHud.weaponIcon": FieldMeta("武器图标", "HUD 上显示的武器图标贴图路径。", TEXT, "", "weaponHud"),
    "weaponHud.altWeaponIcon": FieldMeta("小武器图标", "HUD 迷你/备用武器图标路径。", TEXT, "", "weaponHud"),
    "weaponHud.selectIcon": FieldMeta("选择图标", "武器选择轮盘中的图标路径。", TEXT, "", "weaponHud"),
    "weaponHud.crosshairIcon": FieldMeta("准星图标", "使用的准星贴图路径。", TEXT, "", "weaponHud"),
    "weaponHud.altCrosshairIcon": FieldMeta("备用准星图标", "备用准星贴图路径。", TEXT, "", "weaponHud"),
    "weaponHud.specialAbilityIcon": FieldMeta("特殊能力图标", "特殊能力（如医疗）图标路径。", TEXT, "", "weaponHud"),
    "weaponHud.hudName": FieldMeta(
        "武器显示名", "击杀信息等处显示的武器名称（本地化字符串键）。", TEXT, "", "weaponHud"),
    "weaponHud.guiIndex": FieldMeta("HUD 索引", "武器在 HUD/选择栏中的主索引。", INT, "", "weaponHud"),
    "weaponHud.altGuiIndex": FieldMeta("HUD 副索引", "武器的备用 HUD 索引。", INT, "", "weaponHud"),
    "weaponHud.disableOnSprint": FieldMeta(
        "冲刺隐藏准星", "冲刺奔跑时是否隐藏准星 (1=是)。", BOOL, "", "weaponHud"),
    "weaponHud.hasFireRate": FieldMeta(
        "显示射速切换", "HUD 是否显示开火模式/射速切换 (1=是)。", BOOL, "", "weaponHud"),
    "weaponHud.hasMag": FieldMeta("显示弹匣", "HUD 是否显示弹匣信息 (1=是)。", BOOL, "", "weaponHud"),
    "weaponHud.showClips": FieldMeta("显示弹夹数", "HUD 是否显示弹夹/弹匣数量 (1=是)。", BOOL, "", "weaponHud"),
    "weaponHud.showInfo": FieldMeta("显示信息", "HUD 是否显示附加信息 (1=是)。", BOOL, "", "weaponHud"),
    "weaponHud.overheatSound": FieldMeta("过热音效", "过热时播放的音效键。", TEXT, "", "weaponHud"),

    # ===== ⑩ 操作 / 切换 =================================================
    "itemIndex": FieldMeta(
        "装备槽位", "武器在兵种装备栏中的槽位序号（决定按几号键切出）。", INT, "", "handling"),
    "delayToUse": FieldMeta(
        "切枪时间", "切换到该武器后到可以开火的延迟（掏枪/举枪时间）。", FLOAT, "秒", "handling"),
    "mass": FieldMeta("质量", "对象的物理质量。", FLOAT, "", "handling"),
    "heatAddWhenFire": FieldMeta(
        "每发产热", "每次开火累积的热量（过热系统）。", FLOAT, "", "handling"),
    "coolDownPerSec": FieldMeta(
        "每秒冷却", "停火时每秒散去的热量。", FLOAT, "/秒", "handling"),
    "overheatPenalty": FieldMeta(
        "过热惩罚", "达到过热后的惩罚时间/强度（无法开火时长）。", FLOAT, "", "handling"),
    "inertiaModifier": FieldMeta("惯性系数", "武器移动/晃动的惯性修正。", FLOAT, "", "handling"),
    "canPickup": FieldMeta("可拾取", "该武器是否可被拾取 (1=是)。", BOOL, "", "handling"),
    "keepProjectiles": FieldMeta("保留弹丸", "切枪后是否保留已发射的子弹 (1=是)。", BOOL, "", "handling"),
    "refillAmmoSpeed": FieldMeta("补弹速度", "补给箱等回补弹药的速度。", FLOAT, "", "handling"),
    "healSpeed": FieldMeta("治疗速度", "医疗类道具的治疗速度。", FLOAT, "", "handling"),
    "healStorageSize": FieldMeta("治疗储量", "医疗道具可用的治疗总量。", FLOAT, "", "handling"),

    # ===== ⑪ 声音 (Sound 对象) ===========================================
    "soundFilename": FieldMeta("音效文件", "该声音使用的 wav 文件路径。", TEXT, "", "sound"),
    "volume": FieldMeta("音量", "播放音量 (0~1 常见)。", FLOAT, "", "sound"),
    "pitch": FieldMeta("音调", "播放音调倍率 (1=原始)。", FLOAT, "", "sound"),
    "pan": FieldMeta("声像", "左右声道平衡 (0.5=居中)。", FLOAT, "", "sound"),
    "reverbLevel": FieldMeta("混响强度", "混响/回声强度。", FLOAT, "", "sound"),
    "loopCount": FieldMeta("循环次数", "循环播放次数 (0=不循环单次)。", INT, "", "sound"),
    "is3dSound": FieldMeta("3D 音效", "是否为 3D 空间定位声音 (1=是)。", BOOL, "", "sound"),
    "stopType": FieldMeta("停止方式", "声音停止的方式编号。", INT, "", "sound"),
    "minDistance": FieldMeta("最小距离", "3D 声音开始衰减的最近距离。", FLOAT, "米", "sound"),
    "halfVolumeDistance": FieldMeta("半音量距离", "音量衰减到一半的距离。", FLOAT, "米", "sound"),
    "soundRadius": FieldMeta("声音半径", "声音可被听到的范围半径。", FLOAT, "米", "sound"),
    "pitchEnvelope": FieldMeta("音调包络", "音调随时间变化的包络曲线参数。", TEXT, "", "sound"),
    "volumeEnvelope": FieldMeta("音量包络", "音量随时间变化的包络曲线参数。", TEXT, "", "sound"),
    "lowSamples": FieldMeta("低配采样", "低音质设置下使用的采样文件。", TEXT, "", "sound"),
    "mediumSamples": FieldMeta("中配采样", "中音质设置下使用的采样文件。", TEXT, "", "sound"),
    "sound.noisy": FieldMeta("嘈杂声", "该声音是否算作可被 AI 侦测的噪声 (1=是)。", BOOL, "", "sound"),

    # ===== ⑫ 模型 / 结构 =================================================
    "geometry": FieldMeta("模型", "武器使用的 3D 网格模型名。", TEXT, "", "structure"),
    "setCollisionMesh": FieldMeta("碰撞网格", "碰撞检测使用的网格名。", TEXT, "", "structure"),
    "collisionMesh": FieldMeta("碰撞网格", "碰撞检测网格。", TEXT, "", "structure"),
    "physicsType": FieldMeta("物理类型", "物理模拟类型 (Mesh/Point 等)。", TEXT, "", "structure"),
    "hasCollisionPhysics": FieldMeta("启用碰撞物理", "是否参与碰撞物理 (1=是)。", BOOL, "", "structure"),
    "hasMobilePhysics": FieldMeta("启用移动物理", "是否有可移动物理 (1=是)。", BOOL, "", "structure"),
    "collisionGroups": FieldMeta("碰撞组", "参与碰撞的分组掩码。", INT, "", "structure"),
    "mapMaterial": FieldMeta("材质映射", "网格材质槽到材质 ID 的映射。", TEXT, "", "structure"),
    "addTemplate": FieldMeta("附加子对象", "挂接一个子对象模板（特效/声音/枪口等）。", TEXT, "", "structure"),
    "setPosition": FieldMeta("位置", "上一个附加对象的相对位置 x/y/z。", TEXT, "米", "structure"),
    "setRotation": FieldMeta("旋转", "上一个附加对象的相对旋转。", TEXT, "度", "structure"),
    "position": FieldMeta("位置", "对象/声音的相对位置 x/y/z。", TEXT, "米", "structure"),
    "animationSystem1P": FieldMeta("第一人称动画", "第一人称动画系统 .inc 文件。", TEXT, "", "structure"),
    "animationSystem3P": FieldMeta("第三人称动画", "第三人称动画系统 .inc 文件。", TEXT, "", "structure"),
    "projectileTemplate": FieldMeta("子弹模板", "发射时生成的子弹对象模板名。", TEXT, "", "structure"),
    "aiTemplate": FieldMeta("AI 模板", "AI 使用的武器行为模板名。", TEXT, "", "structure"),
    "geometryPart": FieldMeta("几何部件", "几何部件索引。", INT, "", "structure"),
    "castsDynamicShadow": FieldMeta("投射动态阴影", "是否投射动态阴影 (1=是)。", BOOL, "", "structure"),

    # ===== ⑬ 元数据 ======================================================
    "creator": FieldMeta("创建者", "创建该对象的作者标记（仅注释性质）。", TEXT, "", "meta"),
    "modifiedByUser": FieldMeta("最后修改者", "最后修改者标记（仅注释性质）。", TEXT, "", "meta"),
    "saveInSeparateFile": FieldMeta("独立保存", "编辑器保存标志 (1=是)。", BOOL, "", "meta"),
    "createdInEditor": FieldMeta("编辑器创建", "标记为编辑器内创建 (1=是)。", BOOL, "", "meta"),
    "createNotInGrid": FieldMeta("不入网格", "创建时不加入空间网格 (1=是)。", BOOL, "", "meta"),
    "preCacheObject": FieldMeta("预缓存", "是否预先缓存该对象 (1=是)。", BOOL, "", "meta"),
    "activeSafe": FieldMeta("激活对象", "开始定义/激活一个对象：类型 名称。", TEXT, "", "meta"),
    "create": FieldMeta("创建对象", "创建一个新对象：类型 名称。", TEXT, "", "meta"),
    "createComponent": FieldMeta("创建组件", "为当前对象添加一个功能组件。", TEXT, "", "meta"),
    "networkableInfo": FieldMeta("网络同步信息", "网络同步配置模板。", TEXT, "", "meta"),
    "setNetworkableInfo": FieldMeta("网络同步信息", "设置网络同步配置。", TEXT, "", "meta"),
}


def _default_category(path: str) -> str:
    """Derive a category for an unknown field from its component prefix."""
    prefix = path.split(".", 1)[0] if "." in path else ""
    mapping = {
        "fire": "fire", "ammo": "ammo", "recoil": "recoil", "deviation": "deviation",
        "zoom": "zoom", "detonation": "detonation", "penetrate": "penetrate",
        "weaponHud": "weaponHud", "HelpHud": "weaponHud", "Radio": "handling",
        "armor": "handling", "target": "handling", "animation": "structure",
        "collision": "structure", "sound": "sound",
    }
    if prefix in mapping:
        return mapping[prefix]
    return "other"


def get_meta(path: str) -> FieldMeta:
    """Return metadata for *path*, synthesising a default when unknown."""
    meta = FIELD_METADATA.get(path)
    if meta is not None:
        return meta
    category = _default_category(path)
    # Nice label: strip the component prefix for readability.
    short = path.split(".", 1)[1] if "." in path else path
    return FieldMeta(label=short, desc="（暂无中文说明，显示原始字段）", input_type=TEXT,
                     unit="", category=category)


def is_known(path: str) -> bool:
    return path in FIELD_METADATA
