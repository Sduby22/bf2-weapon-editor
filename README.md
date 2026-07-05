# 战地2 武器数据可视化编辑器 (BF2 Weapon Data Editor)

一个用于 **Battlefield 2** 的可视化武器数据编辑工具。直接读取 mod 压缩包（`.zip`）
中的武器定义（Refractor 引擎 `.tweak` 文件），以带**中文含义解释**的表单形式展示每个
字段，编辑后保存回压缩包 —— 未改动的内容保持原样，字节级别不变。

> ⚠️ 说明：BF2 的武器数据实际位于各 mod 的 **`Objects_server.zip`**（例如
> `mods/bf2/Objects_server.zip`）里的 `Weapons/Handheld/<武器>/<武器>.tweak`。
> `Common_server.zip` 里只有材质/声音/天空等公共资源，不含武器数值。本工具打开时
> 会自动扫描并列出**包含武器数据的压缩包**，无需手动辨别。

## 特性

- 📦 直接读写 mod 压缩包，无需手动解压/打包
- 📝 每个字段同时显示**原始引擎字段名** + **中文含义解释** + 单位
- 🗂 字段按功能分组（射速 / 弹药 / 伤害弹道 / 后坐力 / 散布 / 缩放 / 爆炸 …）
- 🧬 **武器克隆**：把一把武器复制成独立的新武器（默认 `xxx_copy`），
  自动重命名其对象模板 / 子弹 / 音效，共用原模型与动画
- ✏️ **武器重命名**：修改武器对象名，并**自动同步更新引用它的所有兵种**
- 🎖 **兵种武器编辑**：查看/编辑每个兵种（US/EU/MEC/CH 各 7 个）的武器与装备
  列表，支持添加 / 移除 / 调整顺序
- 🔍 武器/兵种列表搜索、字段搜索
- 💾 保存时自动创建 `.bak` 原始备份；原子写入，未改动内容字节不变
- 🎨 现代化深色界面（PySide6 / Qt）

## 材质伤害表可视化（附带工具）

另有一个独立命令，把 `Common_server.zip` 里的**材质伤害表**
（`materialManagerSettings.con` 的 `damageMod`）渲染成**交互式 HTML 热力图**：

```bash
uv run bf2-material-table            # 自动定位 Common_server.zip 并在浏览器打开
uv run bf2-material-table --archive "D:\games\Battlefield 2\mods\xpack\Common_server.zip"
uv run bf2-material-table -o table.html --no-open
```

- 整张表用 **HTML/CSS/JS**（真实 DOM 表格）绘制 —— 文字/格子清晰不糊
- 纵轴=**攻击材质**、横轴=**防御材质**，坐标用小字显示材质**代码**
- **增伤为绿、减伤为红**，按倍率对数着色（灰=×1，深色空格=未定义）
- 悬停格子显示攻击/防御材质的**代码与名称**（名称取自 `materialManagerDefine.con`）
  以及倍率（如 子弹→头部 = ×3 增伤 +200%）
- 顶部可搜索材质代码/名称，高亮所在行列；生成的 HTML 自包含，可离线打开/分享

## 环境要求

- Windows / macOS / Linux
- [uv](https://docs.astral.sh/uv/)（依赖与虚拟环境管理）

## 快速开始

```bash
# 在项目目录下
uv sync            # 创建虚拟环境并安装依赖 (PySide6)
uv run bf2-weapon-editor
```

首次运行会尝试自动定位 BF2 安装目录下的武器压缩包；也可以在界面里手动
「打开压缩包…」选择任意 `Objects_server.zip`。

### 指定游戏目录启动

```bash
uv run bf2-weapon-editor --game-dir "D:\games\Battlefield 2"
# 或直接打开某个压缩包
uv run bf2-weapon-editor --archive "D:\games\Battlefield 2\mods\bf2\Objects_server.zip"
```

## 材质伤害表可视化（`bf2-material-table`）

另一个独立工具：把 `Common_server.zip` 里的**材质伤害表**渲染成交互式热力图并在浏览器打开。

```bash
uv run bf2-material-table          # 自动定位 Common_server.zip 并打开
uv run bf2-material-table --archive "D:\games\Battlefield 2\mods\bf2\Common_server.zip"
uv run bf2-material-table -o table.html --no-open   # 只生成 HTML，不打开
```

- 数据来源：`Material/materialManagerSettings.con`（`createCell A B` + `damageMod`）
  与 `Material/materialManagerDefine.con`（材质 `name`）。
- **纵轴（行）= 攻击材质**，**横轴（列）= 防御材质**；坐标轴用小字显示材质**代码**。
- **绿色 = 增伤**（`damageMod > 1`），**红色 = 减伤**（`< 1`），灰=无变化(×1)，空=未定义；
  颜色深浅按倍率对数分级。
- **鼠标移到格子上**：显示攻击材质、防御材质的**代码 + 名称**，以及倍率（如
  子弹→头部 `×3 (+200%)` 爆头，子弹→防弹衣 `×0.66 (-34%)`）。
- 顶部搜索框可按材质代码/名称高亮所在行列；生成的 HTML **自包含**、可离线打开/分享。

## 使用流程

顶部有 **「武器」/「兵种」** 两个模式切换按钮。

### 武器模式
1. 从武器列表中选择一把武器。
2. 右侧按分类编辑字段；鼠标悬停查看完整说明与原始字段名。
3. 左下角 **「克隆所选」** 复制出一把新武器；**「重命名」** 修改武器对象名。
4. 点击「保存」写回压缩包。

### 兵种模式
1. 从兵种列表（按阵营分组）选择一个兵种。
2. 右侧显示该兵种的武器/装备列表（顺序即携带顺序）。
3. 用下方下拉框选择/输入武器名后「添加到该兵种」；选中条目可「上移/下移/移除」。
4. 点击「保存」写回压缩包。

> 首次保存会生成 `*.zip.bak` 原始备份。

## 关于克隆 / 重命名的重要说明

克隆与重命名是**对当前压缩包的数据操作**，工具保证生成的文件语法正确、内部引用
自洽、原文件不被破坏。但游戏内的实际效果请自行测试，尤其注意：

- 武器同时定义在 **`Objects_server.zip`（服务端）** 和 **`Objects_client.zip`（客户端）**。
  本工具对当前打开的压缩包生效；要让**克隆的新武器**在游戏里完整显示，通常需要对
  **客户端压缩包**做同样的克隆。
- 多人游戏要求客户端 / 服务端数据一致，否则可能报错或被反作弊拦截。
- 克隆默认**共用原武器的模型 / 动画 / 音效资源**（只新建 `.con` / `.tweak`），
  因此是一把「换数值不换外观」的变体；如需全新模型需另行添加美术资源。

## 数据安全

- 每个压缩包首次保存前会生成一次性的原始备份 `*.zip.bak`。
- 采用「重打包 + 原子替换」写入：先写临时文件，成功后再替换原文件。
- 仅被编辑过的行会重新生成，其余内容原样复制。

## 开发

```bash
uv run pytest      # 运行往返保真 / 编辑测试
```

## 免责声明

修改游戏数据可能影响多人游戏的一致性/反作弊。请仅在单机、自建服务器或
获得授权的环境中使用，并自行备份原始文件。
