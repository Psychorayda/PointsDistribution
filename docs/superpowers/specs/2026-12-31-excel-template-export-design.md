# Excel 模板导出与商品内码管理设计方案

- **日期**：2026-12-31
- **仓库 / 分支**：`PointsDistribution` / `main`
- **适用范围**：商品信息管理、商品积分（培育商品积分）、积分测算（兑换上限矩阵）

---

## 1. 背景与目标

当前系统的 Excel 导出均面向内部浏览与复核。在将活动配置上传至外部积分平台时，平台对导入 Excel 的工作表名称、填写说明行、合并单元格、表头文字、列顺序与单元格数据类型有严格校验，格式略有偏差即会导致上传失败；同时，外部模板依赖 `商品内码` 字段，而系统当前商品主数据尚未存储该字段。

本次改造的目标：
1. **培育商品积分导出**：支持在「导出当前页面浏览表单」与「按《积分产生活动-导入模板》导出」之间选择；按模板导出前可预览并人工修改默认积分卡编码与积分卡名称，确认后导出严格符合模板格式的 Excel。
2. **商品内码持久化与异常监控**：将上传模板中的 235 条 `商品编码 → 商品内码` 沉淀进系统，商品信息管理新增 `商品内码` 字段并支持浏览、编辑与批量补录；后续新导入的商品版本若缺失商品内码，自动标记为异常（`待审核`）。
3. **积分测算 · 兑换上限矩阵导出**：支持在「原格式导出（按面板勾选）」与「按《消费活动-导入模板》导出」之间选择；按模板导出时动态依据当前周度小版本的系统积分区间重排数据，严格保持双工作表模板格式。

---

## 2. 范围、非目标与反目标

### 2.1 非目标（Non-goals）
- 不修改「激励商品积分」模块及其他基础数据模块（客户积分、客户档案、库存、价格）的导出结构。
- 不因部分商品缺失 `商品内码` 而阻止用户导出模板（仅在导出前弹窗提醒，用户确认后可继续导出且对应内码单元格留空）。
- 不重算已有历史商品版本（当前库内 16 条不在模板中的历史商品）的审核状态，避免污染既有已审数据。

### 2.2 反目标（Anti-goals）
- **绝不改动**两份原始模板的工作表名、第 1 行合并说明文字、第 2/3 行表头文字、30 个档位编码与名称、行高、列宽与表头样式。
- **绝不在**《消费活动-导入模板》的 `单户兑换上限` 中写入“不限量”字样（系统上限为 `0` 时导出 `0`）。
- **绝不将**积分区间写死为模板示例中的 11 段，必须随系统周度小版本所绑定的积分区间自动变化。

---

## 3. 技术方案对比与选定

### 方案一（已选定）：内置裁剪后的原始模板母版 + `openpyxl` 原样加载重写数据区
- **做法**：将用户上传的两份原始 `.xlsx` 文件裁剪掉示例数据行（保留表头、说明行、合并单元格及全部样式）作为只读母版存入 `product-data-manager/core/templates/`；同时将 235 条 `商品编码 → 商品内码` 提取为种子文件随库初始化。导出时通过 `openpyxl.load_workbook()` 加载母版，仅向数据区写入业务行。
- **优点**：与外部系统原始模板 100% 同源，最大限度杜绝样式 ID、合并区域、隐藏属性或字符差异导致的上传失败；后续若外部模板微调，直接替换母版文件即可。
- **权衡**：仓库新增两份约 10KB 的 `.xlsx` 母版文件与一份内码种子 JSON。

### 方案二（未采用）：纯代码用 `openpyxl.Workbook()` 从零拼装
- **权衡**：无二进制模板文件，但需在代码中硬编码全部表头、30 档位编码、样式与行高，极易出现细微格式偏差并导致外部导入校验失败。

---

## 4. 详细设计

### 4.1 母版与种子资产

新增目录 `product-data-manager/core/templates/`：
1. `points_earn_template.xlsx`：由上传的 `积分产生活动-导入模板.xlsx` 裁剪第 3 行起的示例数据生成，完整保留工作表 `积分卡积分设置`、`A1:K1` 合并说明、第 2 行 6 列表头及样式。
2. `consume_activity_template.xlsx`：由上传的 `消费活动-导入模板.xlsx` 裁剪示例数据行生成，完整保留：
   - Sheet 1 `单户兑换上限`：`A1:F1`、`A2:A3`～`F2:F3` 合并单元格，第 2/3 行表头及 `G`～`AJ` 共 30 个档位编码（`00000000000000000000000000000030` 至 `00000000000000000000000000000001`）与名称（`三十档` 至 `一档`）。
   - Sheet 2 `单条消耗积分及总量上限`：`A1:J1` 合并说明、第 2 行 6 列表头及各自样式。
3. `product_inner_codes_seed.json`：从上传模板提取的 235 条 `{"商品编码": "商品内码"}` 初始映射表。

---

### 4.2 模块一：商品内码存储、导入校验与商品信息管理

#### 4.2.1 数据库 Schema 变更（`core/storage.py`）
1. **`products` 表新增字段**：`inner_code TEXT NOT NULL DEFAULT ''`（通过 `_ensure_columns` 自动迁移兼容旧库）。
2. **新增主映射表 `product_inner_codes`**：
   ```sql
   CREATE TABLE IF NOT EXISTS product_inner_codes (
       code TEXT PRIMARY KEY,
       inner_code TEXT NOT NULL DEFAULT '',
       updated_at TEXT NOT NULL
   );
   ```
3. **初始化与历史数据回填（幂等）**：
   - `Storage._init_schema()` 检测到 `product_inner_codes` 为空（或首次引入）时，将 `product_inner_codes_seed.json` 中的 235 条记录 `INSERT OR IGNORE` 写入 `product_inner_codes`。
   - 对现有 `products` 表中 `inner_code = ''` 且 `code` 命中 `product_inner_codes` 的记录自动回填 `inner_code`（不修改已有记录的 `anomaly_reasons` / `review_status`）。

#### 4.2.2 新版本导入清洗与异常报告（`core/cleaner.py` + `core/storage.py`）
- `CleanRow` 新增 `inner_code: str = ""` 字段。
- `clean_file()` 将 `商品内码` 视为**可选列**：若上传 Excel 表头包含 `商品内码` 则读取并清洗（去首尾空白），不包含则保持 `""`（确保现有商品管理导出文件仍可正常上传）。
- `Storage.create_version()` 入库时逐行处理内码：
  1. 若 `row.inner_code` 非空：以该值为准，并同步 `INSERT OR REPLACE` 更新 `product_inner_codes`。
  2. 若 `row.inner_code` 为空：按 `row.code` 查询 `product_inner_codes`，命中则自动填充 `inner_code`。
  3. 若上述两步后 `inner_code` 仍为空：向该行的 `anomaly_reasons` 追加 `商品内码缺失`（与现有原因用 `；` 拼接），将 `review_status` 置为 `待审核`，并在 `versions` 表中准确计入 `pending_rows` / `normal_rows`。

#### 4.2.3 商品信息管理维护与展示
- **查询与排序（`core/storage.py`）**：
  - `_PRODUCT_COLUMNS`、`_SORT_COLUMNS`、全文搜索条件均纳入 `inner_code`。
- **商品信息浏览表与导出（`static/app.js`、`core/exporter.py`）**：
  - 浏览表格在 `卷烟编码` 后新增 `商品内码` 列（等宽字体、支持排序与搜索，空值显示 `—`）。
  - 商品管理原 Excel 导出（`core/exporter.py`）同步在 `卷烟编码` 后新增 `商品内码` 列，设为文本格式 `@`。
- **单条编辑与人工补录**：
  - 新增接口 `PATCH /api/products/{product_id}/inner-code`，请求体 `{"inner_code": "..."}`。
  - 逻辑：更新该记录 `inner_code`；若非空则同步更新 `product_inner_codes`；若该记录原 `anomaly_reasons` 包含 `商品内码缺失` 且现已补全，则移除 `商品内码缺失`，若移除后 `anomaly_reasons` 为空则自动将 `review_status` 恢复为 `正常` 并刷新版本统计。
  - 若将 `inner_code` 清空，则补回 `商品内码缺失` 并将 `review_status` 置为 `待审核`。
  - 前端在商品行内/详情操作区提供「编辑内码」入口；手动「新增商品」表单同步增加 `商品内码` 输入框（留空则触发 `商品内码缺失` 异常）。
- **批量导入内码模板**：
  - 新增接口 `POST /api/products/import-inner-codes`（接受 `.xlsx` 文件，可选 `version_id` 参数）。
  - 自动扫描工作簿首个包含 `商品编码`（或 `卷烟编码`）和 `商品内码` 列的工作表（兼容《积分产生活动-导入模板》与《消费活动-导入模板》），批量更新 `product_inner_codes`，并回填当前版本（或全部版本）中缺失内码的商品且同步消警；返回更新条数与回填条数。
  - 前端在商品信息管理顶部操作区提供「导入内码」按钮。

---

### 4.3 模块二：商品积分 · 培育商品积分双模式导出

#### 4.3.1 导出范围与字段映射
- **模式一（默认/原格式）**：`mode=browse`，完全沿用现有 `build_product_point_export()` 15 列浏览表单导出。
- **模式二（模板导出）**：`mode=template`，加载母版 `points_earn_template.xlsx`，在工作表 `积分卡积分设置` 中从第 3 行起写入数据：
  - **导出范围**：仅包含**已启用（`is_enabled = 1`）且本期积分（`current_points > 0`）**的商品（按当前浏览顺序）。
  - **商品编码与内码解析**：
    - 关联商品主数据版本（优先按版本绑定/最新商品版本），通过条目 `barcode` 匹配 `products.pack_barcode` / `carton_barcode`，未命中则按规范化 `name` 匹配 `products.name`，取得 `code` 与 `inner_code`；若 `products.inner_code` 为空再兜底查 `product_inner_codes[code]`。
  - **列映射**（从第 3 行起）：
    | 列 | 模板表头 | 数据来源 | 单元格类型 / 格式 |
    |---|---|---|---|
    | A | 商品编码 | `products.code`（缺失留空） | 文本 `@` |
    | B | 商品内码 | `products.inner_code`（缺失留空） | 文本 `@` |
    | C | 商品名称 | 条目商品名称 | 文本 |
    | D | 积分卡编码 | 弹窗确认值（默认 `AHJFK3416`） | 文本 `@` |
    | E | 积分卡名称 | 弹窗确认值（默认 `徽韵香积分卡`） | 文本 |
    | F | 订购1条增加积分(分/条) | `round(float(current_points), 2)` | 数值 |

#### 4.3.2 积分卡默认配置与接口
- 默认值常量：`DEFAULT_CARD_CODE = "AHJFK3416"`，`DEFAULT_CARD_NAME = "徽韵香积分卡"`。
- 新增预检接口：`GET /api/product-points/versions/{version_id}/export-preview?small_version_id=...`
  - 返回：`default_card_code`、`default_card_name`、`eligible_count`（已启用且积分 > 0 的商品数）、`missing_inner_code_items`（缺失内码的商品列表 `[{seq, code, name}]`）。
- 扩展导出接口：`GET /api/product-points/versions/{version_id}/export`
  - 新增查询参数：`mode: Literal["browse", "template"] = "browse"`、`card_code: str | None = None`、`card_name: str | None = None`。
  - 模板导出文件名：`积分产生活动-导入模板_{version_key}_{version_date或草稿}.xlsx`。

#### 4.3.3 前端交互（`static/index.html` + `static/app.js`）
- 点击培育商品积分页的「导出 Excel」按钮，改为弹出导出配置弹窗（不再直接下载）：
  - 单选导出模式：`当前页面浏览表单` / `积分产生活动-导入模板`。
  - 选中模板模式时展示：
    - `积分卡编码` 输入框（预填 `AHJFK3416`，可手动修改）；
    - `积分卡名称` 输入框（预填 `徽韵香积分卡`，可手动修改）；
    - 待导出商品数量统计；
    - **缺失内码提醒区**（仅当 `missing_inner_code_items.length > 0` 时显示）：黄色警告提示缺少 `商品内码` 的商品清单，说明「确认导出后对应商品内码单元格将留空」，**不禁用确认按钮**。
  - 点击「确认导出」即下载对应 Excel。

---

### 4.4 模块三：积分测算 · 兑换上限矩阵双模式导出

#### 4.4.1 导出范围与动态区间重排规则
- **模式一（原格式）**：`mode=standard`，完全沿用现有多面板勾选导出（`build_point_estimate_export`）。
- **模式二（模板导出）**：`mode=consume_template`，加载母版 `consume_activity_template.xlsx`，对当前测算方案中**已启用（`enabled = 1`）**的商品（按 `product_order_key` 排序）进行数据重排：
  - **商品编码与内码解析**：通过方案记录的 `product_version_id`（兜底最新商品版本），优先按 `inventory_code` 匹配 `products.code`，其次按 `barcode` / 规范化 `name` 匹配，获取 `code` 与 `inner_code`（兜底 `product_inner_codes[code]`）。
  - **动态积分区间转换**：直接读取当前方案（即当前周度小版本所绑定积分区间方案）的 `boundaries` 数组（例如 `[0, 10, 100, 300, ..., 5000]`）：
    - 共 `N = len(boundaries)` 个区间；
    - 第 `i` 段（`i` 从 `1` 到 `N`）：
      - `积分区间编码` = `str(i)`；
      - `积分区间名称` = 若存在下一边界 `upper = boundaries[i]`，格式为 `f"{lower}-{upper}"`（如 `0-10`、`10-100`）；若为最后一段无上限，格式为 `f"{lower}"`（如 `5000`）。
    - 当系统积分区间方案发生变更并刷新到周度测算方案时，导出模板的区间编码、名称与行数自动同步变化。
  - **Sheet 1 `单户兑换上限`**（从第 4 行起，共 `启用商品数 × N` 行）：
    | 列 | 模板表头 | 数据来源 | 单元格类型 / 格式 |
    |---|---|---|---|
    | A | 序号 | 从 `1` 递增的全局行序号 | 整数 |
    | B | 商品编码 | `code`（缺失留空） | 文本 `@` |
    | C | 商品内码 | `inner_code`（缺失留空） | 文本 `@` |
    | D | 商品名称 | `product.name` | 文本 |
    | E | 积分区间编码 | `str(i)` | 文本 `@` |
    | F | 积分区间名称 | `f"{lower}-{upper}"` 或 `f"{lower}"` | 文本 `@` |
    | G～AJ | 三十档 ～ 一档（30 列） | 该商品在第 `i` 个积分段的单户上限 `int(cap)` | 整数（为 0 则填 `0`，**不写“不限量”**） |
  - **Sheet 2 `单条消耗积分及总量上限`**（从第 3 行起，共 `启用商品数` 行）：
    | 列 | 模板表头 | 数据来源 | 单元格类型 / 格式 |
    |---|---|---|---|
    | A | 序号 | 从 `1` 递增的整数 | 整数 |
    | B | 商品编码 | `code`（缺失留空） | 文本 `@` |
    | C | 商品内码 | `inner_code`（缺失留空） | 文本 `@` |
    | D | 商品名称 | `product.name` | 文本 |
    | E | 消耗积分（分/条） | `int(product.points)` | 数值 |
    | F | 总量上限 | `math.ceil(float(product.target_carton))` | 整数 |

#### 4.4.2 接口与前端交互
- 新增预检接口：`GET /api/point-estimate/scenarios/{scenario_id}/export-template-preview`
  - 返回：`enabled_product_count`、`tiers`（`[{code, label}]`）、`missing_inner_code_items`（`[{seq, code, name}]`）。
- 扩展导出接口：`GET /api/point-estimate/scenarios/{scenario_id}/export`
  - 新增查询参数：`mode: Literal["standard", "consume_template"] = "standard"`。
  - 当 `mode=consume_template` 时，忽略 `sheets` 参数，直接返回《消费活动-导入模板》双工作表文件，文件名：`消费活动-导入模板_{cycle_label}_{scenario_name}.xlsx`。
- 前端交互（复用并扩展 `#estimateExportOverlay` 弹窗）：
  - 弹窗顶部新增导出模式单选切换：
    1. `原格式导出（按面板勾选）`：保留现有 7 个面板多选列表；
    2. `按“消费活动-导入模板”导出`：隐藏面板多选列表，展示本次导出的启用商品数、当前周度积分区间数量及明细预览；若存在缺失 `商品内码` 的商品则显示黄色提醒列表（不阻止导出），确认后下载模板文件。
  - 若当前测算页面有未保存改动（`estimateState.dirty`），导出前仍保持现有逻辑自动静默保存后再下载。

---

## 5. 留给实施阶段的细节（Left to Builder）

- 弹窗具体排版样式、警告提示框配色（与现有 `styles.css` 保持一致）。
- 批量导入内码时的兼容表头匹配细节（如首行合并说明跳过逻辑）。
- 自动化单元测试的文件组织与夹具设计。

---

## 6. 验证计划

1. **数据层与内码测试**：
   - 验证初始化后 235 条内码自动写入 `product_inner_codes` 并回填现有商品。
   - 验证新版本导入不含 `商品内码` 列时，命中映射表的商品自动补全内码且状态正常，未命中的商品自动标记 `商品内码缺失` 且状态为 `待审核`。
   - 验证手动编辑补全内码后自动消警、清空内码后重新报警，以及通过模板文件批量导入内码。
2. **模板严格一致性测试**：
   - 使用 `openpyxl` 逐项比对导出文件与原始上传模板：工作表名、合并单元格列表、第 1 行说明文字、第 2/3 行表头文字、30 个档位编码与名称、行高、列宽、表头样式 ID 均完全一致。
   - 验证《积分产生活动-导入模板》仅导出已启用且本期积分 > 0 的商品，且自定义积分卡编码/名称生效，缺失内码留空。
   - 验证《消费活动-导入模板》动态跟随不同 `boundaries` 生成正确行数与 `积分区间名称`，30 个档位列无“不限量”且 0 值写为 `0`，Sheet 2 正确写入消耗积分与目标消耗条数（向上取整）。
3. **全量回归**：运行 `product-data-manager/tests` 全套测试，确保无回归。
