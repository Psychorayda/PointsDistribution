# Excel 模板导出与商品内码管理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为商品信息管理新增 `商品内码` 持久化、展示、编辑、批量导入与缺失异常报告，并为「培育商品积分」和「积分测算 · 兑换上限矩阵」新增严格保真原始母版的双模式 Excel 导出。

**Architecture:** 采用「内置裁剪后的原始 `.xlsx` 母版 + `openpyxl` 原样加载并仅重写数据区」方案，避免纯代码重建导致的样式/合并区域/XML 偏差；在 `core/storage.py` 中新增 `products.inner_code` 列与 `product_inner_codes` 主映射表，由独立模块 `core/template_exporter.py` 负责两套模板导出与内码匹配解析，最后在 `app.py` 与 `static/` 中接入预检弹窗与内码维护入口。

**Tech Stack:** Python 3.12, FastAPI, SQLite3, `openpyxl>=3.1,<4.0`, `unittest`, Vanilla JS / HTML / CSS

**Spec:** [docs/superpowers/specs/2026-12-31-excel-template-export-design.md](file:///home/antigravity/Psychorayda/PointsDistribution/docs/superpowers/specs/2026-12-31-excel-template-export-design.md)

## Global Constraints

- 绝不改动两份原始模板的工作表名、第 1 行合并说明文字、第 2/3 行表头文字、30 个档位编码（`00000000000000000000000000000030` ～ `00000000000000000000000000000001`）与名称（`三十档` ～ `一档`）、行高、列宽与表头样式。
- 不修改「激励商品积分」及客户积分、客户档案、库存、价格模块的导出结构。
- 不修改现有历史商品版本（16 条不在模板中的历史商品）的 `anomaly_reasons` / `review_status`。
- 缺失 `商品内码` 在模板导出前弹窗黄色提醒，**不阻止导出**，用户确认后对应单元格留空。
- 《积分产生活动-导入模板》仅导出**已启用（`is_enabled = 1`）且本期积分（`current_points > 0`）**的商品；默认积分卡编码 `AHJFK3416`，默认积分卡名称 `徽韵香积分卡`。
- 《消费活动-导入模板》仅导出**已启用（`enabled = 1`）**的商品；积分区间**动态读取当前测算方案 `boundaries`**，区间名称格式 `f"{lower}-{upper}"`（末段 `f"{lower}"`）；30 个档位列**不出现“不限量”**，系统为 `0` 则导出 `0`；Sheet 2 的 `总量上限` 取 `math.ceil(float(target_carton))`。
- 仅使用现有依赖（`requirements.txt`），不引入新第三方包。

## Review Focus

1. **新导入文件不含 `商品内码` 列且含重复/前后空格编码**：编码去空格后查 `product_inner_codes` 命中则填充并保持 `正常`；未命中则追加 `商品内码缺失` 且置 `待审核`，不覆盖原有其他异常原因。
2. **手工编辑 `inner_code` 为空或由空改为非空**：清空时若原本无 `商品内码缺失` 则追加并置 `待审核`；补全时仅移除 `商品内码缺失`，若仍存在价格倒挂等其他异常则保持 `待审核`，若无其他异常则自动恢复为 `正常` 并刷新版本统计。
3. **批量导入内码上传《消费活动-导入模板》或《积分产生活动-导入模板》（首行为合并说明行）**：扫描表头时必须跳过首行合并说明行，能正确定位第 2 行（或前 10 行内）包含 `商品编码`/`卷烟编码` 与 `商品内码` 的表头行。
4. **模板导出时某商品 `inner_code` 为空或积分卡编码/名称用户传空字符串**：`inner_code` 单元格写 `None`（留空）且保留预检清单；`card_code`/`card_name` 若传空或仅空白，回退默认值 `AHJFK3416` / `徽韵香积分卡` 或在前端提示必填。
5. **《消费活动-导入模板》的 `boundaries` 动态变化（例如 5 段或 11 段）及 `cap` 列表长度不足**：第 `i` 段缺失 cap 时按 `0` 处理，绝不抛出 `IndexError`；总数据行数严格等于 `启用商品数 * len(boundaries)`。

---

### Task 1: 生成裁剪后的模板母版与 235 条商品内码种子文件

**Files:**
- Create: `product-data-manager/core/templates/points_earn_template.xlsx`
- Create: `product-data-manager/core/templates/consume_activity_template.xlsx`
- Create: `product-data-manager/core/templates/product_inner_codes_seed.json`
- Test: `product-data-manager/tests/test_template_assets.py`

**Interfaces:**
- Consumes: 用户上传的两份原始 `.xlsx` 文件
  - `/home/antigravity/upload/3d4e506a-eec9-4814-b893-f28045a2cb08/积分产生活动-导入模板.xlsx`
  - `/home/antigravity/upload/3d4e506a-eec9-4814-b893-f28045a2cb08/消费活动-导入模板.xlsx`
- Produces: 三份只读静态资产文件供 Task 2 与 Task 4 加载

- [ ] **Step 1: 确认运行环境已安装 `requirements.txt` 依赖**

Run: `python3 -c "import openpyxl, fastapi" || python3 -m pip install -r product-data-manager/requirements.txt`
Expected: 退出码 0，可正常导入 `openpyxl` 与 `fastapi`。

- [ ] **Step 2: 编写一次性提取脚本（放于 scratch）生成母版与种子 JSON**

在 `/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5c50eb56-a893-422e-8dde-c858bc1002bd/scratch/build_template_assets.py` 中：
1. 从 `积分产生活动-导入模板.xlsx` 的 `积分卡积分设置` 第 3 行起提取 `A`（商品编码）→ `B`（商品内码）去重排序写入 `product_inner_codes_seed.json`（确认共 235 条）。
2. 加载 `积分产生活动-导入模板.xlsx`，`delete_rows(3, ws.max_row - 2)` 删除示例数据行，保留工作表名、合并单元格 `A1:K1`、第 1~2 行样式与列宽/行高，保存为 `points_earn_template.xlsx`。
3. 加载 `消费活动-导入模板.xlsx`，Sheet 1 `单户兑换上限` 执行 `delete_rows(4, ws.max_row - 3)`，Sheet 2 `单条消耗积分及总量上限` 执行 `delete_rows(3, ws.max_row - 2)`，完整保留合并单元格、第 1~3 / 1~2 行样式与 30 个档位表头，保存为 `consume_activity_template.xlsx`。

- [ ] **Step 3: 编写失败/验证测试 `product-data-manager/tests/test_template_assets.py`**

断言：
- `product_inner_codes_seed.json` 含 235 条非空键值对，且包含 `"021053118": "3413260522000000001"`。
- `points_earn_template.xlsx` 工作表为 `["积分卡积分设置"]`，合并单元格含 `A1:K1`，第 2 行表头为 `["商品编码", "商品内码", "商品名称", "积分卡编码", "积分卡名称", "订购1条增加积分(分/条)"]`，`max_row == 2`。
- `consume_activity_template.xlsx` 工作表为 `["单户兑换上限", "单条消耗积分及总量上限"]`，Sheet 1 `max_row == 3`、`G2` 为 `"00000000000000000000000000000030"`、`AJ2` 为 `"00000000000000000000000000000001"`、`G3` 为 `"三十档"`、`AJ3` 为 `"一档"`，合并单元格含 `A1:F1` 及 `A2:A3`～`F2:F3`；Sheet 2 `max_row == 2`，合并单元格含 `A1:J1`。

- [ ] **Step 4: 执行生成脚本并运行测试**

Run: `python3 -m unittest tests/test_template_assets.py -v`（Cwd: `product-data-manager`）
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add product-data-manager/core/templates/ product-data-manager/tests/test_template_assets.py
git commit -m "feat(templates): add stripped Excel import templates and inner code seed"
```

---

### Task 2: 商品内码持久化、清洗校验、单条编辑与批量导入（后端存储与导出层）

**Files:**
- Modify: `product-data-manager/core/cleaner.py`
- Modify: `product-data-manager/core/storage.py`
- Modify: `product-data-manager/core/exporter.py`
- Test: `product-data-manager/tests/test_inner_code_storage.py`
- Modify: `product-data-manager/tests/test_exporters.py`

**Interfaces:**
- Produces:
  - `CleanRow.inner_code: str = ""`
  - `Storage.get_inner_code_map() -> dict[str, str]`
  - `Storage.update_product_inner_code(product_id: int, inner_code: str) -> dict[str, Any]`（返回 `{"product": ..., "version": ...}`）
  - `Storage.import_inner_codes_from_xlsx(path: str | Path, version_id: int | None = None) -> dict[str, int]`（返回 `{"mapping_updated": int, "products_backfilled": int, "anomalies_cleared": int}`）
  - `Storage.add_product` 接收可选 `inner_code`，为空则追加 `商品内码缺失` 并置 `待审核`。
  - `core/exporter.py` 的 `RESULT_HEADERS` 在 `卷烟编码` 后新增 `商品内码`（文本格式 `@`）。

- [ ] **Step 1: 编写测试 `product-data-manager/tests/test_inner_code_storage.py` 覆盖核心场景与 Review Focus 1~3**

测试方法：
- `test_seed_loaded_and_existing_products_backfilled_without_changing_status`：旧库创建 `products` 含一条模板商品和一条非模板历史商品（`review_status='正常'`），重新初始化 `Storage(db_path)` 后断言：映射表 235 条、模板商品自动回填 `inner_code`、非模板历史商品 `inner_code == ''` 且 `review_status` 仍为 `'正常'`。
- `test_new_version_import_auto_fills_or_flags_missing_inner_code`：新版本导入 2 行（无 `商品内码` 列），1 行编码在映射表中（带前后空格），1 行不在映射表中；断言前者填充内码且 `正常`，后者 `anomaly_reasons` 含 `商品内码缺失` 且 `待审核`。
- `test_new_version_import_with_inner_code_updates_mapping`：新版本含 `商品内码` 列且值非空，入库后 `get_inner_code_map()` 同步更新。
- `test_update_product_inner_code_clears_and_restores_anomaly`：
  - 仅含 `商品内码缺失` 的记录补全后变为 `正常`；
  - 同时含 `价格倒挂：工商调拨价>统一批发价；商品内码缺失` 的记录补全内码后仅移除 `商品内码缺失` 并保持 `待审核`；
  - 正常记录清空内码后追加 `商品内码缺失` 并变为 `待审核`。
- `test_import_inner_codes_from_template_skips_merged_note_row`：直接上传 `消费活动-导入模板.xlsx` 与 `积分产生活动-导入模板.xlsx` 风格的文件（第 1 行为合并说明、第 2 行为表头），断言成功解析并回填、消警。
- `test_product_query_searches_and_sorts_by_inner_code`：按内码子串搜索与按 `sort="inner_code"` 排序均生效。

同时更新 `tests/test_exporters.py::ExporterHeaderTests::test_product_export_headers` 期望表头包含 `商品内码`。

- [ ] **Step 2: 运行测试确认失败**

Run: `python3 -m unittest tests/test_inner_code_storage.py tests/test_exporters.py -v`（Cwd: `product-data-manager`）
Expected: FAIL（字段/方法尚未实现）

- [ ] **Step 3: 修改 `core/cleaner.py`**

- `CleanRow` 新增 `inner_code: str = ""`。
- `_build_row()` 中新增可选读取 `inner_code = text("商品内码")`，并传入 `CleanRow(..., inner_code=inner_code)`。

- [ ] **Step 4: 修改 `core/storage.py`**

- `_PRODUCT_COLUMNS`、`_SORT_COLUMNS`、`_SCHEMA`（含 `product_inner_codes` 表与 `products.inner_code` 列）、`query_products` 搜索字段均加入 `inner_code`。
- `_init_schema()`：
  1. `_ensure_columns(connection, "products", {"inner_code": "TEXT NOT NULL DEFAULT ''"})`
  2. 若 `product_inner_codes` 为空，读取 `core/templates/product_inner_codes_seed.json` 批量 `INSERT OR IGNORE`。
  3. 对 `products` 中 `inner_code = ''` 且命中 `product_inner_codes` 的行执行 `UPDATE` 回填（不改 `anomaly_reasons` / `review_status`）。
- `create_version()`：入库前加载 `product_inner_codes`；若 `row.inner_code` 非空则同步 `INSERT OR REPLACE`；否则查映射表填充；仍为空则向 `anomaly_reasons` 追加 `商品内码缺失` 并将 `review_status` 置为 `待审核`，同时重算 `normal_rows` / `pending_rows`。
- `add_product()`：读取可选 `inner_code`，非空同步更新映射表，为空则查映射表，仍为空则标记 `商品内码缺失` / `待审核`。
- 新增 `get_inner_code_map()`、`update_product_inner_code(product_id, inner_code)`、`import_inner_codes_from_xlsx(path, version_id=None)` 及内部辅助 `_apply_inner_code_reason(reasons, has_inner_code)`。

- [ ] **Step 5: 修改 `core/exporter.py`**

- `RESULT_HEADERS` 在 `卷烟编码` 后新增 `"商品内码"`，`COLUMN_WIDTHS["商品内码"] = 22`，`TEXT_COLUMNS.add("商品内码")`，`_export_values()` 对应输出 `row.get("inner_code", "")`。

- [ ] **Step 6: 运行测试确认通过**

Run: `python3 -m unittest tests/test_inner_code_storage.py tests/test_exporters.py tests/test_cleaner.py tests/test_storage.py -v`（Cwd: `product-data-manager`）
Expected: PASS

- [ ] **Step 7: 提交**

```bash
git add product-data-manager/core/cleaner.py product-data-manager/core/storage.py product-data-manager/core/exporter.py product-data-manager/tests/test_inner_code_storage.py product-data-manager/tests/test_exporters.py
git commit -m "feat(product): store inner_code, validate on new imports, and support editing/bulk import"
```

---

### Task 3: 双模板导出引擎 `core/template_exporter.py`

**Files:**
- Create: `product-data-manager/core/template_exporter.py`
- Test: `product-data-manager/tests/test_template_exporter.py`

**Interfaces:**
- Consumes:
  - `core/templates/points_earn_template.xlsx`
  - `core/templates/consume_activity_template.xlsx`
  - `core/point_estimate_engine.py`: `normalize_name`, `product_order_key`, `ensure_caps`
- Produces:
  - `DEFAULT_CARD_CODE = "AHJFK3416"`
  - `DEFAULT_CARD_NAME = "徽韵香积分卡"`
  - `build_product_lookup(products: list[dict[str, Any]], inner_code_map: dict[str, str]) -> dict[str, dict[str, str]]`（内部匹配辅助，返回 `{"by_code": ..., "by_barcode": ..., "by_name": ...}`）
  - `resolve_product_codes(name: str, barcode: str, inventory_code: str, lookup: dict[str, dict[str, str]], inner_code_map: dict[str, str]) -> tuple[str, str]`（返回 `(code, inner_code)`）
  - `filter_points_earn_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]`（仅保留 `is_enabled` 且 `float(current_points or 0) > 0`）
  - `preview_points_earn_export(entries, products, inner_code_map) -> dict[str, Any]`
  - `build_points_earn_template_export(entries, products, inner_code_map, card_code=DEFAULT_CARD_CODE, card_name=DEFAULT_CARD_NAME) -> bytes`
  - `format_consume_tiers(boundaries: list[int]) -> list[dict[str, str]]`（返回 `[{"code": "1", "label": "0-10"}, ..., {"code": "N", "label": "5000"}]`）
  - `preview_consume_activity_export(detail, products, inner_code_map) -> dict[str, Any]`
  - `build_consume_activity_template_export(detail, products, inner_code_map) -> bytes`

- [ ] **Step 1: 编写测试 `product-data-manager/tests/test_template_exporter.py` 覆盖严格一致性与 Review Focus 4~5**

测试方法：
- `test_points_earn_template_preserves_exact_structure_and_filters_rows`：
  - 传入 3 条商品（1 条已启用且积分 12.5、1 条已启用且积分 0、1 条未启用且积分 20），断言导出仅 1 行数据（第 3 行），工作表名 `积分卡积分设置`、合并单元格 `A1:K1`、第 1 行说明文字、第 2 行表头文字与样式均与母版一致；
  - 断言自定义 `card_code="CARD001"`、`card_name="测试卡"` 生效；空字符串回退 `AHJFK3416` / `徽韵香积分卡`；
  - 断言缺失 `inner_code` 时单元格值为 `None` 且 `preview_points_earn_export` 返回对应缺失项。
- `test_consume_activity_template_dynamic_tiers_and_no_unlimited`：
  - 传入含 2 个启用商品 + 1 个停用商品的 `detail`，`boundaries=[0, 10, 100, 5000]`（4 段），断言 Sheet 1 `单户兑换上限` 共 `2 * 4 = 8` 行数据（第 4~11 行）；
  - 断言 `积分区间编码` 为 `"1"~"4"`，`积分区间名称` 为 `"0-10"`、`"10-100"`、`"100-5000"`、`"5000"`；
  - 断言 `G~AJ` 共 30 列全部为整数（无 `"不限量"`），`cap=0` 或缺失时写为 `0`；
  - 断言 Sheet 2 `单条消耗积分及总量上限` 共 2 行数据（第 3~4 行），`E` 列为 `points`，`F` 列为 `math.ceil(target_carton)`；
  - 断言两张工作表合并单元格、第 1 行说明文字、第 2/3 行表头与母版 100% 一致。
- `test_format_consume_tiers_matches_different_boundaries`：验证 1 段 `[0]` → `[("1", "0")]`，5 段 `[0, 50, 200, 1000, 3000]` → `"0-50"`, `"50-200"`, `"200-1000"`, `"1000-3000"`, `"3000"`。

- [ ] **Step 2: 运行测试确认失败**

Run: `python3 -m unittest tests/test_template_exporter.py -v`（Cwd: `product-data-manager`）
Expected: FAIL（`ModuleNotFoundError: core.template_exporter`）

- [ ] **Step 3: 实现 `product-data-manager/core/template_exporter.py`**

- 直接使用 `load_workbook(TEMPLATE_PATH)` 加载母版，写入文本单元格时设置 `cell.number_format = "@"`（尤其是编码、内码、积分卡编码、区间编码），数值单元格写入 `int`/`float`。
- `resolve_product_codes()` 优先级：若提供了 `inventory_code` 且命中 `by_code` 优先；其次按 `barcode` 查 `by_barcode`；再按 `normalize_name(name)` 查 `by_name`；拿到 `code` 后取商品 `inner_code`，为空再兜底 `inner_code_map.get(code, "")`。

- [ ] **Step 4: 运行测试确认通过**

Run: `python3 -m unittest tests/test_template_exporter.py -v`（Cwd: `product-data-manager`）
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add product-data-manager/core/template_exporter.py product-data-manager/tests/test_template_exporter.py
git commit -m "feat(export): add template-preserving exporters for earn and consume templates"
```

---

### Task 4: 后端 API 接入（`app.py`）

**Files:**
- Modify: `product-data-manager/app.py`
- Test: `product-data-manager/tests/test_template_api.py`

**Interfaces:**
- 新增 / 扩展路由：
  1. `PATCH /api/products/{product_id}/inner-code`（请求体 `InnerCodePayload(inner_code: str = "")`）
  2. `POST /api/products/import-inner-codes`（`file: UploadFile = File(...)`, `version_id: int | None = Form(None)`）
  3. `GET /api/product-points/versions/{version_id}/export-preview?small_version_id=...`
  4. `GET /api/product-points/versions/{version_id}/export?small_version_id=...&mode=browse|template&card_code=...&card_name=...`
  5. `GET /api/point-estimate/scenarios/{scenario_id}/export-template-preview`
  6. `GET /api/point-estimate/scenarios/{scenario_id}/export?sheets=...&mode=standard|consume_template`

- [ ] **Step 1: 编写 API 烟雾测试 `product-data-manager/tests/test_template_api.py`**

使用 `fastapi.testclient.TestClient`（或检查现有测试方式，若无 `httpx` 则直接调用路由函数）：
- 验证 `update_product_inner_code` 正常与异常 404/400；
- 验证 `export_product_point_preview` 返回默认积分卡信息与缺失清单；
- 验证 `export_product_point_version(..., mode="template", card_code="X", card_name="Y")` 返回可被 `openpyxl` 正常解析的母版格式 xlsx；
- 验证 `export_point_estimate_template_preview` 与 `export_point_estimate_scenario(..., mode="consume_template")` 返回双表模板 xlsx。

- [ ] **Step 2: 修改 `product-data-manager/app.py`**

- 新增 `InnerCodePayload` Pydantic 模型与辅助函数 `_latest_product_rows(version_id: int | None)`（按指定或最新商品版本读取 `products` 列表供内码匹配）。
- 接入上述 6 个路由（保留原有 `mode="browse"` / `mode="standard"` 默认行为不变）。
- 模板导出响应头 `Content-Disposition` 使用 UTF-8 `quote(filename)`：
  - `积分产生活动-导入模板_{version_key}_{version_date或草稿}.xlsx`
  - `消费活动-导入模板_{cycle_label}_{scenario_name}.xlsx`

- [ ] **Step 3: 运行测试**

Run: `python3 -m unittest tests/test_template_api.py -v`（Cwd: `product-data-manager`）
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add product-data-manager/app.py product-data-manager/tests/test_template_api.py
git commit -m "feat(api): add inner code endpoints and template export routes"
```

---

### Task 5: 前端界面与交互接入（`index.html`、`app.js`、`styles.css`）

**Files:**
- Modify: `product-data-manager/static/index.html`
- Modify: `product-data-manager/static/app.js`
- Modify: `product-data-manager/static/styles.css`

**UI 变更清单：**
1. **商品信息管理**：
   - 表格列 `product.columns` 在 `卷烟编码` 后新增 `商品内码`（等宽字体、支持排序、空值显示 `—`），`searchPlaceholder` 更新为 `"搜索编码、内码、名称、品牌或条码"`。
   - `ADD_RECORD_CONFIGS.product.fields` 在 `卷烟编码` 后新增 `{ key: "inner_code", label: "商品内码" }`。
   - 详情抽屉（或行内操作）针对 `state.module === "product"` 新增「编辑商品内码」表单/按钮，保存调用 `PATCH /api/products/{id}/inner-code` 后刷新列表与统计。
   - 商品信息管理操作区新增「导入内码」按钮（隐藏 `<input type="file" accept=".xlsx">`），选择后 `POST /api/products/import-inner-codes` 并 toast 汇报更新/回填/消警条数。
2. **培育商品积分导出弹窗（`#pointsExportOverlay`）**：
   - 点击培育商品积分页「导出 Excel」按钮不再直接下载，改为弹出 `#pointsExportOverlay`：
     - 单选模式：`当前页面浏览表单`（`browse`） / `按“积分产生活动-导入模板”导出`（`template`）。
     - 选择模板模式时请求 `/api/product-points/versions/{id}/export-preview`，展示：
       - `积分卡编码` 输入框（预填 `AHJFK3416`）与 `积分卡名称` 输入框（预填 `徽韵香积分卡`），支持人工修改；
       - 待导出商品数提示；
       - 缺失 `商品内码` 黄色警告框（若存在缺失项，列出最多前 20 条及总数，明确提示「确认导出后对应单元格将留空」，**不禁用确认按钮**）。
     - 确认导出后按所选模式下载 Excel。
3. **积分测算导出弹窗（扩展现有 `#estimateExportOverlay`）**：
   - 弹窗顶部新增导出模式单选切换：`原格式导出（按面板勾选）`（`standard`） / `按“消费活动-导入模板”导出`（`consume_template`）。
   - 切换为模板模式时隐藏 7 个面板勾选区，请求 `/api/point-estimate/scenarios/{id}/export-template-preview`，展示启用商品数、动态积分区间摘要（如 `10 段：0-10、10-100 … 5000`）以及缺失 `商品内码` 黄色提醒框（不禁用确认按钮）。
   - 确认导出前若 `estimateState.dirty` 为真，保持现有静默自动保存逻辑，随后下载模板文件。

- [ ] **Step 1: 更新 `product-data-manager/static/index.html`**

在 `#estimateExportOverlay` 内新增模式切换与模板预览容器，并新增 `#pointsExportOverlay` 弹窗结构；在商品信息工具栏新增「导入内码」按钮及隐藏文件输入框（仅在 `product` 模块显示）。

- [ ] **Step 2: 更新 `product-data-manager/static/styles.css`**

补充导出模式单选卡片、表单行及黄色缺失内码提醒框样式，与现有弹窗视觉一致。

- [ ] **Step 3: 更新 `product-data-manager/static/app.js`**

接入上述 3 处模块逻辑（商品内码列/新增/编辑/批量导入、培育商品积分导出弹窗、积分测算导出弹窗双模式切换）。

- [ ] **Step 4: 检查 JS 语法并做静态检查**

Run: `node --check product-data-manager/static/app.js`
Expected: 退出码 0，无语法错误。

- [ ] **Step 5: 提交**

```bash
git add product-data-manager/static/index.html product-data-manager/static/app.js product-data-manager/static/styles.css
git commit -m "feat(ui): add inner code management and dual-mode Excel template export modals"
```

---

### Task 6: 全量回归与实库端到端验证

**Files:**
- Modify: 无（仅验证；如发现问题按最小修改修复并重跑）

- [ ] **Step 1: 运行全部单元测试**

Run: `python3 -m unittest discover -s tests -v`（Cwd: `product-data-manager`）
Expected: 全部测试通过。

- [ ] **Step 2: 使用实际 `data/app.db` 副本做端到端导出核验**

拷贝 `data/app.db` 至临时路径（不污染原库），依次验证：
1. `Storage` 初始化后 235 条种子写入 `product_inner_codes`，251 条现有商品中 235 条成功回填内码，16 条历史商品状态保持不变；
2. 对实际培育商品积分版本生成《积分产生活动-导入模板》并与原始上传模板对比表名、合并单元格、说明行、表头行、单元格类型；
3. 对实际测算方案生成《消费活动-导入模板》并与原始上传模板对比双表结构、30 档表头、动态区间数量及无“不限量”。

- [ ] **Step 3: 清理临时文件并报告完成结果**
