# SDA_Capstone_Group-10

# 教育-创新差距（Education-Innovation Gap）数据处理与计算流水线

## 项目概述

本项目旨在衡量**社会科学领域 AI 相关知识的教育-创新差距（Education-Innovation Gap）**。

核心问题：高校社会科学课程的教学内容，与同时期学术研究前沿之间，存在多大的知识滞后？

**理论依据**：算法改编自 Bhatt & Kim（2022，NBER Working Paper 29853），原文度量了跨学科、跨院校的教学内容与学术发表之间的相似度差异，并将其定义为"教-研差距"。本项目聚焦于 AI 相关词汇，在社会科学范围内复现并扩展该指标。

**数据来源**：

- **教育侧**：OSP（Open Syllabus Project），提供美国高校课程大纲的元数据与引文信息
- **学术侧**：SciSciNet（基于 MAG/OpenAlex），提供社会科学领域学术论文的标题、摘要与字段分类

---

## 核心算法简介

### Gap 的计算逻辑

对于每份大纲 $d$（发布于年份 $t$）：

1. 提取大纲的 TFBIDF 向量 $V_d$，权重基于 AI 关键词词表（共 2166 个 n-gram 关键词）
2. 构建"旧知识"论文矩阵 $M_\text{old}$：SciSciNet 中发表于 $[t-15, t-13]$ 年的论文
3. 构建"新知识"论文矩阵 $M_\text{new}$：SciSciNet 中发表于 $[t-2, t]$ 年的论文
4. 计算平均余弦相似度：$S_\text{old}$ 和 $S_\text{new}$
5. 计算差距值：

$$\text{Gap}_d = 100 \times \frac{S_{\text{old}}}{S_{\text{new}}}$$

- Gap > 100：大纲内容更接近旧知识，教学存在滞后
- Gap ≈ 100：教学与前沿同步
- Gap < 100：教学内容领先于旧论文（理论上可能）

**关键参数**：τ = 14（旧知识窗口中心距离），τ' = 1（新知识窗口中心距离），均由协作方预先通过字段特定分析确定。

**BIDF（Backward-IDF）**：时序感知 IDF，仅用年份 $t$ 之前发表的论文计算文档频率：

$$\text{BIDF}_{t,w} = \ln\left(\frac{|D_t|}{1 + \text{df}_t[w]}\right)$$

---

## 数据说明

### 1. SciSciNet 原始数据

路径：`D:\CapstoneData\SciSciNet\ss\ss\`

#### `paper_id_ss.csv`

社会科学领域论文 ID 基础列表。


| 字段        | 类型     | 说明                                  |
| --------- | ------ | ----------------------------------- |
| `paperid` | string | 论文唯一标识（OpenAlex 格式，如 `W2159739307`） |


---

#### `sciscinet_papers.csv`（约 1.5 GB）

论文核心元数据。


| 字段                  | 类型     | 说明                                                       |
| ------------------- | ------ | -------------------------------------------------------- |
| `paperid`           | string | 论文唯一标识                                                   |
| `doi`               | string | DOI（含 `https://doi.org/` 前缀）                             |
| `year`              | int    | 发表年份（2000–2021）                                          |
| `doctype`           | string | 文献类型：`article`、`book-chapter`、`review`、`preprint`、`book` |
| `reference_count`   | int    | 参考文献数量                                                   |
| `citation_count`    | int    | 被引次数                                                     |
| `C3` / `C5` / `C10` | int    | 发表后 3/5/10 年内被引次数                                        |
| `disruption`        | float  | 颠覆性指数（D 指数，范围约 −1 到 +1）                                  |
| `Atyp_Median_Z`     | float  | 非典型性指标（中位数 Z 分）                                          |
| `Atyp_10pct_Z`      | float  | 非典型性指标（10th 百分位 Z 分）                                     |
| `team_size`         | int    | 合著作者数                                                    |
| `institution_count` | int    | 机构数量                                                     |
| `newsfeed_count`    | int    | 新闻提及数                                                    |
| `nsf_count`         | int    | NSF 资助关联数                                                |


---

#### `sciscinet_paperfields_L0L1.csv`（约 695 MB）

论文的 L0/L1 学科分类（每篇论文可能对应多条记录）。


| 字段             | 类型     | 说明                                      |
| -------------- | ------ | --------------------------------------- |
| `paperid`      | string | 论文唯一标识                                  |
| `display_name` | string | 学科名称（如 `Economics`、`Political science`） |
| `level`        | int    | 层级：0 = L0 大类，1 = L1 子类                  |


**本项目使用的 7 个 L0 社会科学字段**：Economics、Political_science、Psychology、Sociology、Geography、History、Philosophy

---

#### `sciscinet_papertitle.csv`（约 1.3 GB，制表符分隔）

论文标题。


| 字段        | 类型     | 说明          |
| --------- | ------ | ----------- |
| `paperid` | string | 论文唯一标识      |
| `title`   | string | 论文标题（原始大小写） |


> 注意：该文件使用 `\t` 分隔符，读取时需指定 `sep='\t'`。

---

#### `sciscinet_paperabstract_ss.csv`（约 12 GB，制表符分隔）

论文摘要。


| 字段         | 类型     | 说明         |
| ---------- | ------ | ---------- |
| `paperid`  | string | 论文唯一标识     |
| `abstract` | string | 摘要全文（可能缺失） |


> 注意：同样为 `\t` 分隔符。

---

#### `sciscinet_authors_paperid.csv`（约 1.7 GB）

作者-论文关联。


| 字段             | 类型     | 说明     |
| -------------- | ------ | ------ |
| `authorid`     | string | 作者唯一标识 |
| `display_name` | string | 作者姓名   |
| `paperid`      | string | 论文唯一标识 |


---

#### `sciscinet_paper_author_affiliation.csv`（约 1.7 GB）

论文-作者-机构关联。


| 字段                | 类型     | 说明                           |
| ----------------- | ------ | ---------------------------- |
| `paperid`         | string | 论文唯一标识                       |
| `author_position` | string | 作者排位：`first`、`middle`、`last` |
| `authorid`        | string | 作者唯一标识                       |
| `institutionid`   | string | 机构唯一标识（可能为空）                 |


---

#### `sciscinet_paperrefs.csv`（约 5.6 GB）

论文引用关系。


| 字段               | 类型     | 说明      |
| ---------------- | ------ | ------- |
| `citing_paperid` | string | 施引论文 ID |
| `cited_paperid`  | string | 被引论文 ID |


---

#### `cited_papers/` 子目录

包含被社会科学论文引用的所有论文（可能来自其他学科）的同结构文件，含 `authors_paperid.csv`、`cited_papers_id.csv`、`paper_author_affiliation.csv`、`paperfields_L0L1.csv`、`papers.csv`。

---

### 2. SciSciNet 处理后数据

路径：`D:\CapstoneData\SciSciNet\ss_cleaned\`

#### `ss_cleaned_all_source_correct.csv`（02 阶段输出）

合并后的社会科学论文元数据。


| 字段         | 类型     | 说明       |
| ---------- | ------ | -------- |
| `paper_id` | string | 论文唯一标识   |
| `L0_field` | string | L0 大类字段名 |
| `L1_field` | string | L1 子类字段名 |
| `year`     | int    | 发表年份     |
| `doi`      | string | DOI      |
| `doctype`  | string | 文献类型     |
| `title`    | string | 论文标题     |


#### `ss_cleaned_all_source_nlp.csv`（07a 阶段输出）

在上述基础上增加 NLP 预处理后的标题列。


| 新增字段        | 类型     | 说明                        |
| ----------- | ------ | ------------------------- |
| `title_nlp` | string | 经过小写化、去标点、去停用词、词干归一化处理的标题 |


#### `organized_by_year_l0/`（05 阶段输出）

按年份和 L0 字段组织的目录树：

```
organized_by_year_l0/
    2000/
        2000_Economics.csv
        2000_Political_science.csv
        ...
    2001/
        ...
    2019/
        ...
```

每个 CSV 最终列结构（经 06–08 阶段处理后）：


| 字段             | 类型     | 说明         |
| -------------- | ------ | ---------- |
| `paper_id`     | string | 论文唯一标识     |
| `L0_field`     | string | L0 大类字段名   |
| `L1_field`     | string | L1 子类字段名   |
| `year`         | int    | 发表年份       |
| `doi`          | string | DOI        |
| `doctype`      | string | 文献类型       |
| `title_nlp`    | string | NLP 处理后的标题 |
| `abstract_nlp` | string | NLP 处理后的摘要 |


---

### 3. OSP 数据

路径：`D:\CapstoneData\OSP\original\`

#### `syllabus .csv`（注意文件名含空格）

课程大纲元数据。


| 字段               | 类型     | 说明                      |
| ---------------- | ------ | ----------------------- |
| `SID`            | string | 大纲唯一标识                  |
| `institution_id` | string | 院校标识                    |
| `S_Year`         | int    | 大纲年份（2015–2018 为计算目标范围） |
| `OSP_Name`       | string | OSP 学科名称（用于匹配字段映射表）     |


#### `syllabus_doc_10pct.json`

10% 大纲样本的全文（NDJSON 格式，每行一条记录，约 5 GB）。


| 字段     | 类型     | 说明               |
| ------ | ------ | ---------------- |
| `SID`  | int    | 大纲唯一标识           |
| `text` | string | 大纲正文（课程描述、阅读书目等） |


> 建议先运行 `00_osp_preprocessing/convert_json_to_parquet.py` 将其转换为 Parquet，避免每次流水线运行都重新扫描 5 GB 文件。

#### `syllabus_mag .csv`（注意文件名含空格）

大纲引用 MAG 论文的关联表。


| 字段    | 类型     | 说明        |
| ----- | ------ | --------- |
| `SID` | string | 大纲唯一标识    |
| `PID` | string | MAG 论文 ID |


#### `mag.csv`

OSP 引用的 MAG 论文元数据。


| 字段      | 类型     | 说明                      |
| ------- | ------ | ----------------------- |
| `PID`   | string | MAG 论文 ID               |
| `year`  | int    | 发表年份                    |
| `title` | string | 论文标题                    |
| `doi`   | string | DOI（用于与 SciSciNet 匹配摘要） |


#### `institution.csv`

院校特征信息（用于方差分解扩展分析）。


| 字段            | 类型    | 说明                                     |
| ------------- | ----- | -------------------------------------- |
| `unitid`      | int   | 院校唯一标识（与 `institution_id` 对应）          |
| `CONTROL`     | float | 院校类型：1 = 公立，2 = 私立非营利，3 = 私立营利         |
| `research`    | float | 是否为研究型大学：1 = 是，0 = 否                   |
| `BASIC2015`   | float | Carnegie 分类（2015 年）                    |


#### `field_crosswalk/OSP_CIP_MAG_Field_Index.xlsx`

OSP 学科名称到 SciSciNet L0 字段的映射表（关键桥接文件）。


| 字段         | 类型     | 说明                                                  |
| ---------- | ------ | --------------------------------------------------- |
| `OSP_Name` | string | OSP 学科名称（与 `syllabus .csv` 中的 `OSP_Name` 匹配）        |
| `FName_L0` | string | 对应的 SciSciNet L0 字段名（小写，如 `economics`、`philosophy`） |


#### `OSP_final_cleaned.csv`（03 阶段输入，已由他人准备）

OSP 与 SciSciNet 预合并结果，每行对应一个（大纲, 被引论文）对。


| 字段         | 类型     | 说明             |
| ---------- | ------ | -------------- |
| `SID`      | string | 大纲唯一标识         |
| `S_Year`   | int    | 大纲年份           |
| `OSP_Name` | string | OSP 学科名称       |
| `Field_L0` | string | L0 字段分类        |
| `text`     | string | 大纲直接文本（可能大量缺失） |
| `title`    | string | 被引论文标题         |


---

### 4. AI 关键词词表

路径：`C:\Users\Lenovo\Desktop\Capstone\`


| 文件                                        | 说明                                                   |
| ----------------------------------------- | ---------------------------------------------------- |
| `ai_concepts_panel.csv`                   | AI 概念面板原始数据，含 `display_name`（概念名）和 `level`（层级：L1/L2） |
| `ai_concepts_display_names_lowercase.txt` | 2166 个 AI 关键词，每行一个，全部小写，包含多词短语（最长 9 个词）              |
| `ai_concepts_panel_lowercase.csv`         | 在原始面板基础上增加 `display_name_lower` 列                    |


---

## 数据流水线总览

```
原始 SciSciNet 文件
    │
    ├─ [01] 数据探索（只读，不产出生产数据）
    │
    └─ [02] 数据提取 ──→ ss_cleaned_all_source_correct.csv
                │
           [07a] NLP 标题 ──→ ss_cleaned_all_source_nlp.csv
                │
           [05] 按年×字段组织 ──→ organized_by_year_l0/
                │
           [06] 添加摘要列
                │
           [07b] NLP 摘要
                │
           [08] 删除原始列
                │
           [09] 文件重命名 ──→ {year}_{Field}.csv（最终格式）
                │
           [10] QA 验证

原始 OSP 文件
    │
    ├─ [00] OSP 预处理 ──→ syllabus_doc_text.parquet  ← 新增（一次性）
    │
    └─ [03] OSP 数据聚合 ──→ OSP_gap_calculation.csv
                │
           [04] 按字段拆分 ──→ OSP_gap_calculation_{Field}.csv

AI 关键词
    │
    └─ [11] 小写化处理 ──→ ai_concepts_display_names_lowercase.txt

[12] Gap 流水线（综合以上所有产出）
    │
    ├─ [12-01] 构建大纲语料库 ──→ syllabus_combined_text.parquet
    ├─ [12-02] 构建论文 TF 向量 ──→ papers_tf_{year}.parquet
    ├─ [12-03] 计算 BIDF 向量 ──→ bidf_{year}.npy
    └─ [12-04] 计算 Gap ──→ gap_results.csv

[robustness_check] τ 稳健性检验（在 Gap 计算完成后可独立运行）
    │
    ├─ [RC-01] 标准方法计算各字段 τ ──→ tau_by_field_standard.csv
    ├─ [RC-02] AI 关键词过滤后计算 τ ──→ tau_by_field_ai_filtered.csv
    └─ [RC-03] 对比报告（输出到控制台）

[13] 方差分解（在 Gap 计算完成后可独立运行）
    │
    ├─ [13-01] Shapley-Owen 分解（Year / Field / School）──→ shapley_owen_results.csv
    ├─ [13-02] 扩展分解（加入院校特征 CONTROL / research）──→ shapley_owen_extended.csv
    └─ [13-04] 原文 Table 3 复现（六个规格）──→ table3_replication.csv
```

---

## 各阶段脚本详解

### 00 `00_osp_preprocessing/` — OSP 原始文件预处理（一次性）

---

#### `convert_json_to_parquet.py`

**目的**：将 OSP 大纲全文 NDJSON（`syllabus_doc_10pct.json`，约 5 GB）一次性转换为 Parquet 格式，供 `12_gap_pipeline/01_build_syllabus_corpus.py` 快速读取，避免每次流水线运行重新扫描 5 GB 文件。

**输入**：`D:\CapstoneData\OSP\original\syllabus_doc_10pct.json`

**处理步骤**：

1. 流式逐行读取 NDJSON，每 200,000 条记录刷新一批
2. 提取 `SID`（转字符串）和 `text` 两列，填充缺失文本为空字符串
3. 合并所有批次后对 `SID` 去重（同 SID 保留最后一条）
4. 写出 Snappy 压缩 Parquet

**输出**：`D:\CapstoneData\OSP\processed\syllabus_doc_text.parquet`
列：`SID`（string）、`text`（string）

**注意**：
- 默认检测到输出文件已存在则跳过；使用 `--force` 参数强制重跑
- 只需运行一次；后续 `01_build_syllabus_corpus.py` 会自动优先读取 Parquet，若不存在则回退到原始 JSON 扫描（含警告提示）

---

### 01 `data_exploration/` — 数据探索（不参与生产流程）

这四个脚本是纯探索工具，运行后只输出日志，不生成任何持久化文件。

---

#### `analyze_doctype.py`

**目的**：了解 `sciscinet_papers.csv` 中 `doctype` 字段的分布。

**输入**：`sciscinet_papers.csv`（仅读取 `doctype` 列，采样前 10,000 行）

**处理步骤**：

1. 读取前 10,000 行
2. 统计 `doctype` 各取值的频次与占比
3. 统计缺失值数量

**输出**（日志）：每个 doctype 的数量和百分比

---

#### `analyze_papers_fields.py`

**目的**：对 `sciscinet_papers.csv` 的每一列做字段级统计（dtype、唯一值数量、缺失率、值分布或范围）。

**输入**：`sciscinet_papers.csv`（采样前 1,000 行）

**处理步骤**：

1. 先读取表头，列出所有列名
2. 读取 1,000 行样本
3. 对每列：若唯一值 ≤ 20 则显示 Top-5 分布；数值列显示 min/max；字符串列显示样本值
4. 对 `doi` 列额外检查是否含 `doi.org` 前缀

**输出**（日志）：各字段的类型、唯一值数、缺失情况、值分布

---

#### `analyze_sciscinet_files.py`

**目的**：预览 SciSciNet 各主要 CSV 文件的结构（文件大小、列名、数据类型、前若干行）。

**输入**：`BASE_DIR` 下的 8 个主文件，以及 `cited_papers/` 子目录中的 5 个文件

**处理步骤**：

1. 对每个文件：获取文件大小、读取前 10 行、展示列名和 dtype
2. 对缺失文件只输出警告

**输出**（日志）：每个文件的结构预览

---

#### `ss_data_exploration.py`

**目的**：深度检查 4 个关键文件的原始格式（字节级别的分隔符、编码），并分析 L0/L1 字段结构。

**输入**：`sciscinet_paperfields_L0L1.csv`、`sciscinet_papers.csv`、`sciscinet_papertitle.csv`、`sciscinet_paperabstract_ss.csv`

**处理步骤**：

1. 对每个文件：读取前 5 行原始文本、统计逗号数量、尝试 pandas 读取
2. 若 pandas 失败，逐一尝试 `,` `;` `\t` `|` 分隔符
3. 对 `sciscinet_paperfields_L0L1.csv` 额外分析 paperid ↔ level ↔ display_name 关系

**输出**（日志）：文件格式信息、L0/L1 分布统计

---

### 02 `data_extraction/` — SciSciNet 数据提取

#### `ss_data_extract_correct.py`

**目的**：将分散在 4 个原始文件中的社会科学论文信息合并为一个干净的 CSV。

**输入**：


| 文件                               | 用途             |
| -------------------------------- | -------------- |
| `paper_id_ss.csv`                | 社会科学论文 ID 基础名单 |
| `sciscinet_paperfields_L0L1.csv` | L0/L1 字段标签     |
| `sciscinet_papers.csv`           | 年份、DOI、文献类型    |
| `sciscinet_papertitle.csv`       | 论文标题（tab 分隔）   |


**处理步骤**：

1. **构建查找字典**：分块流式读取三个元数据文件，构建 `paperid → L0字段`、`paperid → L1字段`、`paperid → year`、`paperid → doi`、`paperid → doctype`、`paperid → title` 共 6 个内存字典
2. **流式处理基础 ID 列表**：以 50,000 行为块读取 `paper_id_ss.csv`，对每个 paperid 用字典查找其所有字段，追加写入输出文件
3. **验证**：比较输入行数与输出行数是否一致

**输出**：`ss_cleaned_all_source_correct.csv`
列：`paper_id, L0_field, L1_field, year, doi, doctype, title`

**注意**：内存占用由 6 个查找字典决定，约需 4–8 GB RAM。

---

### 03 `data_merging/` — OSP 数据聚合

#### `Data_process_merged_database.py`

**目的**：将约 8.8 GB 的 `OSP_final_cleaned.csv`（每行 = 一个"大纲×被引论文"对）压缩为**每个大纲一行**，并将所有被引论文标题拼接为 `text_data` 字段。

**输入**：`D:\CapstoneData\OSP\processed\OSP&ScisciNet_SS_Cleaned\OSP_final_cleaned.csv`

**处理步骤**：

1. 流式读取（每块 5,000 行），按 `SID` 分组
2. 对每个 SID：记录首行的 `S_Year`、`OSP_Name`、`Field_L0`、`text`；收集所有唯一的被引论文标题到 set
3. 全部读完后，将每个 SID 的标题 set 排序后拼接：`text_data = syllabus_text + " " + " ".join(titles)`；若大纲文本缺失则仅用标题拼接
4. 批量（每批 10,000 SID）构建最终 DataFrame，拼接后保存
5. 如中途崩溃，已处理的部分可部分恢复

**输出**：`OSP_gap_calculation.csv`
列：`SID, S_Year, OSP_Name, Field_L0, text_data, num_titles`

---

### 04 `data_splitting/` — 按字段拆分

#### `split_by_field_l0_fixed.py`

**目的**：将 `OSP_gap_calculation.csv` 按 `Field_L0` 拆分为若干个独立 CSV，方便按字段分析。

**输入**：`OSP_gap_calculation.csv`

**处理步骤**：

1. **扫描**：流式读取全文件，收集所有 `Field_L0` 唯一值
2. **开文件句柄**：为每个字段值创建一个输出文件，写入表头
3. **流式过滤写入**：再次读取，每块数据按字段过滤后直接写入对应文件句柄
4. **关闭**：finally 块确保所有文件句柄被关闭
5. **验证**：比较输入总行数与各字段输出行数之和

**输出**：`OSP_gap_calculation_{Field}.csv`（位于 `OUTPUT_DIR`，每个字段一个文件）

---

### 05 `file_organization/` — 按年×字段组织

#### `organize_by_year_l0_optimized.py`

**目的**：将 `ss_cleaned_all_source_nlp.csv`（NLP 处理后的平铺文件）重组为 `年份/字段` 的目录树，每个组合对应一个独立 CSV，供后续按年按字段处理。

**输入**：`ss_cleaned_all_source_nlp.csv`

**处理步骤**：

1. **创建目录**：为 `range(2000, 2022)` 中每个年份在 `BASE_FOLDER` 下创建子目录
2. **扫描字段**：读取全文件的 `L0_field` 列，收集所有唯一值
3. **流式分发写入**：每块数据按 `(year, L0_field)` 分组，追加写入对应路径 `{BASE_FOLDER}/{year}/{year}_{Field}.csv`；第一次写入时包含表头，后续追加时不含表头
4. **验证**：检查目录树结构，输出各年文件数

**输出**：`organized_by_year_l0/{year}/{year}_{Field}.csv`

> 此脚本直接输出带年份前缀的文件名（如 `2000_Economics.csv`），无需单独的重命名步骤。

---

### 06 `abstract_addition/` — 添加摘要

#### `add_abstract_final.py`

**目的**：为 `organized_by_year_l0/` 下每个年份/字段 CSV 文件添加 `abstract`（原始摘要）列。

**输入**：

- `sciscinet_paperabstract_ss.csv`（约 12 GB，tab 分隔）
- `organized_by_year_l0/` 目录树中所有现有 CSV

**处理步骤**：

1. **构建摘要字典**：流式读取摘要文件，构建 `paperid → abstract` 内存字典（约需 8–16 GB RAM）
2. **遍历写入**：对每个年份目录下的每个 CSV 文件，若尚无 `abstract` 列，则通过向量化 `.map()` 查找并添加该列，原地覆盖文件
3. 已含 `abstract` 列的文件直接跳过（幂等）
4. **验证**：抽查部分文件确认列已添加

**输出**：原地更新 `organized_by_year_l0/` 内各 CSV，添加 `abstract` 列

---

### 07 `nlp_processing/` — NLP 文本预处理

#### `nlp_title_basic.py`（07a，在 05 之前运行）

**目的**：对 `ss_cleaned_all_source_correct.csv` 中的 `title` 列进行 NLP 处理，生成 `title_nlp` 列，输出到新文件。

**NLP 处理步骤**（每条标题）：

1. 小写化
2. 去除全部标点（`string.punctuation`）
3. 去除停用词（内置约 50 个高频英语停用词）
4. 词干归一化：应用 `STEM_MAP` 字典（如 `studies→study`、`analyses→analysis`）

**输入**：`ss_cleaned_all_source_correct.csv`（02 阶段输出）

**输出**：`ss_cleaned_all_source_nlp.csv`（新增 `title_nlp` 列）

> 不依赖 NLTK、spaCy 等外部 NLP 库，纯 Python 实现。

---

#### `nlp_abstract_simple.py`（07b，在 06 之后运行）

**目的**：对 `organized_by_year_l0/` 下所有 CSV 的 `abstract` 列进行 NLP 处理，添加 `abstract_nlp` 列。

**NLP 处理步骤**（每条摘要）：

1. 小写化
2. 去除全部标点
3. 去除非 ASCII / 非拉丁字符（保留字母、数字、空格）
4. 去除停用词
5. 合并多余空白

**输入**：`organized_by_year_l0/` 中所有含 `abstract` 列但尚无 `abstract_nlp` 列的 CSV

**输出**：原地更新，添加 `abstract_nlp` 列；已有该列的文件跳过（幂等）

---

### 08 `data_cleaning/` — 删除原始文本列

#### `remove_title_column.py`

**目的**：删除原始 `title` 列，只保留 NLP 处理后的 `title_nlp`，节省存储。

**条件**：

- 跳过已无 `title` 列的文件（已处理）
- 跳过尚无 `title_nlp` 列的文件（需先运行 07）

---

#### `remove_abstract_column.py`

**目的**：删除原始 `abstract` 列，只保留 `abstract_nlp`。

**最终列集合**（仅保留存在的列）：
`paper_id, L0_field, L1_field, year, doi, doctype, title_nlp, abstract_nlp`

---

### 09 `file_renaming/` — 文件重命名

#### `rename_files_with_year.py`

**目的**：将各年份子目录中未带前缀的文件从 `{Subject}.csv` 重命名为 `{year}_{Subject}.csv`。

> 若已由 05 阶段直接输出带前缀名称，则此脚本全部跳过（幂等）。

**幂等设计**：文件名已以 `{year}_` 开头则跳过，可安全重复运行。

---

### 10 `verification/` — QA 验证

#### `check_all_files_abstract_nlp.py`

**目的**：系统检查 `organized_by_year_l0/` 中每个 CSV 是否存在 `abstract_nlp` 列，并对抽样年份的文件检查非空覆盖率。

**输出**（日志）：

- 每年的文件覆盖情况（OK / 缺失）
- 汇总：总文件数、有 `abstract_nlp` 的文件数及百分比
- 缺失文件列表（含文件大小和现有列名）
- 抽样年份各字段的非空摘要行数

---

### 11 `concept_vocabulary/` — AI 关键词词表生成

#### `lowercase_display_names.py`

**目的**：从 `ai_concepts_panel.csv` 生成全小写的 AI 关键词列表，供 Gap 流水线的 n-gram 匹配使用。

**输入**：`ai_concepts_panel.csv`（含 `display_name`、`level` 列）

**处理步骤**：

1. 读取所有 concept 的 `display_name`
2. 全部转为小写，统计大小写变化数量
3. 写出纯文本列表（每行一个关键词）
4. 写出附加 `display_name_lower` 列的 CSV
5. 与原始 `ai_concepts_display_names.txt` 对比，检查小写化后是否产生重复词条

**输出**：

- `ai_concepts_display_names_lowercase.txt`（2166 个关键词，每行一个）
- `ai_concepts_panel_lowercase.csv`

---

### 12 `gap_pipeline/` — 教育-创新差距计算

这是项目核心，完整复现 Bhatt & Kim（2022）算法框架。

---

#### `01_build_syllabus_corpus.py`

**目的**：为 2015–2018 年社会科学大纲构建富文本语料，并过滤保留含 AI 关键词的大纲。

**输入**：

- `D:\CapstoneData\OSP\original\syllabus .csv`（大纲元数据）
- `D:\CapstoneData\OSP\processed\syllabus_doc_text.parquet`（优先）或 `syllabus_doc_10pct.json`（回退）
- `D:\CapstoneData\OSP\original\syllabus_mag .csv`（大纲→MAG 引文链接）
- `D:\CapstoneData\OSP\original\mag.csv`（MAG 论文元数据含 DOI）
- `D:\CapstoneData\SciSciNet\ss_cleaned\organized_by_year_l0\`（SciSciNet DOI→摘要索引）
- `field_crosswalk/OSP_CIP_MAG_Field_Index.xlsx`（字段映射表）
- `ai_concepts_display_names_lowercase.txt`（AI 关键词）

**处理步骤**：

1. 加载字段映射表，筛选出对应 7 个社会科学 L0 字段的 OSP 课程
2. 筛选目标年份（2015–2018）大纲
3. 优先从 **Parquet 缓存**加载大纲全文；若不存在则回退至 JSON 流式扫描（并打印警告）
4. 加载大纲引文链接；从 MAG 获取被引论文标题和 DOI
5. **并行（ThreadPoolExecutor）**扫描所有 SciSciNet CSV，构建 `DOI → abstract` 索引
6. 对每份大纲：拼接直接文本 + 被引论文标题 + 通过 DOI 匹配到的 SciSciNet 摘要
7. **并行（multiprocessing.Pool）** n-gram 滑动窗口扫描关键词，过滤出含至少 1 个 AI 关键词的大纲
8. 保存结果

**输出**：`D:\CapstoneData\OSP\processed\syllabus_combined_text.parquet`
列：`SID, institution_id, S_Year, FName_L0, combined_text`

---

#### `02_build_paper_tf.py`

**目的**：为 SciSciNet 社会科学论文计算逐年 TF 向量（基于 AI 关键词词表）。

**输入**：

- `organized_by_year_l0/{year}/{year}_{Field}.csv`（2000–2019，含 `title_nlp` 和 `abstract_nlp`）
- `ai_concepts_display_names_lowercase.txt`（AI 关键词词表）

**处理步骤**（逐年，**并行 ProcessPoolExecutor**）：

1. 合并 `title_nlp + abstract_nlp` 为文本
2. 对每篇论文滑动窗口扫描，统计各 AI 关键词出现次数
3. 归一化为 TF（词条频次 / 该论文中 AI 关键词总命中次数）
4. 丢弃零命中的论文
5. TF 字典序列化为 JSON 字符串后写入 parquet

**输出**：`D:\CapstoneData\SciSciNet\processed\papers_tf_{year}.parquet`（2000–2019，各年一文件）
列：`paper_id, year, L0_field, tf`（tf 为 JSON 字符串，如 `{"machine learning": 0.5, ...}`）

---

#### `03_compute_bidf.py`

**目的**：增量计算每年的 Backward-IDF（BIDF）向量，用年份 $t$ 之前所有论文的文档频率构建。

**输入**：`papers_tf_{year}.parquet`（02 阶段输出，2000–2019）

**处理步骤**（顺序处理，2000→2019）：

1. 建立关键词索引（`keywords_index.json`），确保 2166 个关键词的稳定顺序
2. 维护两个增量累加器：`doc_count`（已见论文总数）、`df_counts[W]`（各关键词文档频率）
3. 对每年 $t$：
  - 若 `bidf_{t}.npy` 尚不存在：用当前累加器计算 $\text{BIDF}_{t,w} = \ln(|D_t| / (1 + \text{df}_t[w]))$，负值裁为 0
  - 读取该年 TF 文件，更新两个累加器（用于下一年的计算）
4. 若部分文件已存在，断点续跑时仍会重建累加器以保证状态正确

**输出**：

- `D:\CapstoneData\SciSciNet\processed\bidf_{year}.npy`（2000–2019，shape `(2166,)`，float32）
- `D:\CapstoneData\SciSciNet\processed\keywords_index.json`

---

#### `04_compute_gap.py`

**目的**：综合以上所有中间产物，计算每份目标大纲的 Gap 值。

**输入**：

- `syllabus_combined_text.parquet`（01 阶段输出）
- `papers_tf_{year}.parquet`（02 阶段输出）
- `bidf_{year}.npy`（03 阶段输出）
- `keywords_index.json`

**处理步骤**（对 2015/2016/2017/2018 各年）：

1. 筛选该年大纲，构建 TFBIDF 向量矩阵 $M_\text{syl}$（行 = 大纲，列 = AI 关键词，L2 归一化）
2. **并行（ThreadPoolExecutor）**加载"旧知识"和"新知识"论文的 TFBIDF 矩阵：
  - 旧知识论文：$[t-15, t-14, t-13]$
  - 新知识论文：$[t-2, t-1, t]$
3. 分块矩阵乘法计算余弦相似度（避免 $N \times K$ 矩阵内存过大）：
  - $S_\text{old}$：大纲与旧论文的平均相似度
  - $S_\text{new}$：大纲与新论文的平均相似度
4. 计算 $\text{Gap} = 100 \times S_\text{old} / S_\text{new}$；若 $S_\text{new} = 0$ 则 Gap 设为 NaN

**输出**：`D:\CapstoneData\OSP\processed\gap_results.csv`
列：`SID, institution_id, S_Year, FName_L0, S_old, S_new, Gap`

**后处理**：Gap > 200 的极端异常值（由 $S_\text{new} \approx 0$ 导致的数值不稳定）已被过滤，原始结果备份于 `gap_results_raw.csv`。

---

#### `run_all.bat`

顺序执行四个脚本的批处理文件，含错误检测和日志重定向。

```
run_all.bat
├── python 01_build_syllabus_corpus.py  → logs/stage1.log
├── python 02_build_paper_tf.py         → logs/stage2.log
├── python 03_compute_bidf.py           → logs/stage3.log
└── python 04_compute_gap.py            → logs/stage4.log
```

每个阶段若上一阶段失败则终止；各阶段均已实现断点续跑（检测输出文件是否已存在）。

---

### robustness_check/ — τ 稳健性检验

对 Gap 计算中关键参数 τ（引用滞后时间窗口）进行稳健性检验，对应原文 Appendix 中的替代 τ 估计方案。依赖 `D:\CapstoneData\SciSciNet\ss\ss\` 原始数据，可在 Gap 计算完成后独立运行。

中间文件和输出均保存在 `D:\CapstoneData\robustness_check\`。

---

#### `01_compute_tau_by_field.py`

**目的**：按照原文标准方法，计算 7 个社会科学字段各自的引用滞后分布，并输出 τ' 和 τ 参数。

**方法**：统计各字段所有社会科学论文的全量引用中，引用滞后（`citing_year − cited_year`）的第 5 百分位（τ'，新知识窗口参数）和第 90 百分位（τ，旧知识窗口参数）。

**输入**：

| 文件 | 说明 |
| --- | --- |
| `sciscinet_papers.csv` | 施引论文年份 |
| `sciscinet_paperfields_L0L1.csv` | 论文字段分类 |
| `sciscinet_paperrefs.csv` | 引用对（约 5.6 GB） |
| `cited_papers/papers.csv` | 被引论文年份（约 2.6 GB） |
| `paper_id_ss.csv` | SS 论文 ID 名单 |

**处理步骤**：

1. 构建施引论文 `paperid → year` 字典（缓存至 Parquet）
2. 构建被引论文 `paperid → year` 字典（缓存至 Parquet）
3. 流式读取引用对，筛选施引论文属于目标字段，计算滞后值，过滤 (0, 80] 范围
4. 逐字段计算百分位，输出 τ' 和 τ

**输出**：`D:\CapstoneData\robustness_check\tau_by_field_standard.csv`
列：`field, tau_prime_p05, tau_p90, n_citations`

**中间缓存**：`intermediate/yearmap_*.parquet`（首次运行时生成，后续复用）

---

#### `02_compute_tau_ai_filtered.py`

**目的**：与 Script 01 相同，但仅统计被引论文标题（或摘要）包含 AI 关键词的引用，以反映社会科学研究者实际引用 AI 相关工作的时序模式。

**额外输入**（在 01 基础上增加）：

| 文件 | 说明 |
| --- | --- |
| `sciscinet_papertitle.csv` | 论文标题（tab 分隔，约 1.3 GB） |
| `sciscinet_paperabstract_ss.csv` | 论文摘要（tab 分隔，约 12 GB，可选） |
| `ai_concepts_display_names_lowercase.txt` | AI 关键词词表 |

**配置**：`USE_ABSTRACTS = True` 时同时扫描摘要文件（更准确但更慢）；设为 `False` 仅用标题做快速初估。

**输出**：`D:\CapstoneData\robustness_check\tau_by_field_ai_filtered.csv`
列：`field, tau_prime_p05, tau_p90, n_citations`

---

#### `03_compare_tau.py`

**目的**：读取 01 和 02 的输出结果，生成并排对比表，并输出各字段 τ 值的 ASCII 条形图。

**输入**：`tau_by_field_standard.csv`、`tau_by_field_ai_filtered.csv`

**输出**（控制台）：

- 按字段排列的并排对比表（标准 vs AI 过滤）
- τ' 和 τ 的 ASCII 条形图（帮助直观判断分布差异）

---

#### `run_robustness.ps1`

顺序执行三个 Python 脚本的 PowerShell 编排脚本。

```
run_robustness.ps1
├── python 01_compute_tau_by_field.py   → logs/robustness_s1.log
├── python 02_compute_tau_ai_filtered.py → logs/robustness_s2.log
└── python 03_compare_tau.py            → 控制台输出
```

- 输出实时同步显示在控制台，并同时写入日志文件
- 已硬编码 Python 完整路径（`D:\Develop\python\anaconda\python.exe`），不依赖 conda 环境激活

---

### 13 `13_variance_decomposition/` — 方差分解

对 `gap_results.csv` 中的 Gap 值进行 Shapley-Owen 方差分解，复现原文 Section 3.4 及 Table 3，量化 Year、Field、School 等因素各自对 Gap 方差的贡献。可在 Gap 计算完成后独立运行。

---

#### `01_shapley_owen_decomposition.py`

**目的**：用 Year、Field、School 三个属性对 Gap 进行基础 Shapley-Owen 方差分解，对应原文 Section 3.4 的核心规格。

**方法**：对 {Year, Field, School} 的所有非空子集 S 构建固定效应虚拟变量矩阵，拟合 OLS 并记录 Adjusted R²，然后按 Shapley-Owen 公式计算每个属性的边际贡献（Partial R²）。

**输入**：`D:\CapstoneData\OSP\processed\gap_results.csv`

**输出**（`D:\CapstoneData\variance_decomposition\`）：

| 文件 | 说明 |
| --- | --- |
| `shapley_owen_results.csv` | 各属性的 Partial R² |
| `r2_by_subset.csv` | 所有子集的 Adjusted R² |
| `gap_descriptive_stats.csv` | Gap 变量的描述性统计 |
| `decomposition_report.txt` | 人类可读的汇总报告 |

---

#### `02_decomposition_with_institution.py`

**目的**：引入院校特征变量（`CONTROL`：公/私立，`research`：是否研究型大学），在基础分解的基础上增加一个扩展规格，探索机构类型对 Gap 方差的解释力。

**两个规格**：

- **规格 A**（原始）：Year + Field + School（与 01 一致，在匹配子集上复现）
- **规格 B**（扩展）：Year + Field + CONTROL + research（以院校类型虚拟变量替代院校 ID 固定效应）

**额外输入**：`D:\CapstoneData\OSP\original\institution.csv`

**输出**（追加至 `D:\CapstoneData\variance_decomposition\`）：

| 文件 | 说明 |
| --- | --- |
| `institution_gap_descriptive.csv` | 按院校类型分层的 Gap 描述性统计 |
| `shapley_owen_original_matched.csv` | 规格 A 的 Partial R²（匹配子集） |
| `shapley_owen_extended.csv` | 规格 B 的 Partial R²（扩展模型） |
| `institution_report.txt` | 汇总报告 |

---

#### `04_table3_replication.py`

**目的**：尽可能复现原文 Table 3 的六列规格（受限于无教师数据），使用稀疏矩阵和 Ridge 回归处理高维固定效应。

**六个规格**（对应原文 Table 3 各列）：

| 规格 | 属性组合 |
| --- | --- |
| Spec 1 | Year + Field |
| Spec 2 | Year + Field + School |
| Spec 3 | Year + Field + Course（= OSP_Name × School） |
| Spec 4 | Year + Field + School + CourseType（= OSP_Name） |
| Spec 5 | FieldYear（交叉项）+ School + Course |
| Spec 6 | FieldYear + School + CourseType |

其中 Course 固定效应含 ~7,390 个虚拟变量，使用 `scipy.sparse` + `sklearn.OneHotEncoder(sparse_output=True)` + `Ridge(alpha=1e-6)` 高效处理（原文未提供 Instructor 数据，此处无法复现该列）。

**输入**：

- `D:\CapstoneData\OSP\processed\gap_results.csv`
- `D:\CapstoneData\OSP\original\syllabus .csv`

**输出**（追加至 `D:\CapstoneData\variance_decomposition\`）：

| 文件 | 说明 |
| --- | --- |
| `table3_replication.csv` | 各规格各属性的 Partial R²（格式对齐原文 Table 3） |
| `table3_report.txt` | 人类可读的汇总表 |

---

## 运行说明

### 运行顺序

> 步骤 00、11 可在任意时间独立运行；步骤 01 仅用于探索，不需要在生产中执行。
> `robustness_check` 和 `13_variance_decomposition` 依赖 Gap 结果，在步骤 12 完成后可独立运行。

```powershell
# ── OSP 大纲全文预处理（只需运行一次）─────────────────
python 00_osp_preprocessing/convert_json_to_parquet.py

# ── SciSciNet 预处理链（按序运行）──────────────────────
python 02_data_extraction/ss_data_extract_correct.py
python 07_nlp_processing/nlp_title_basic.py
python 05_file_organization/organize_by_year_l0_optimized.py
python 06_abstract_addition/add_abstract_final.py
python 07_nlp_processing/nlp_abstract_simple.py
python 08_data_cleaning/remove_title_column.py
python 08_data_cleaning/remove_abstract_column.py
python 09_file_renaming/rename_files_with_year.py     # 视情况可省略
python 10_verification/check_all_files_abstract_nlp.py

# ── OSP 预处理链（独立，按序运行）──────────────────────
python 03_data_merging/Data_process_merged_database.py
python 04_data_splitting/split_by_field_l0_fixed.py

# ── AI 词表（独立，任意时间运行）───────────────────────
python 11_concept_vocabulary/lowercase_display_names.py

# ── Gap 核心计算（在上述全部完成后）──────────────────
cd 12_gap_pipeline
run_all.bat

# ── 稳健性检验（Gap 完成后，独立运行）──────────────────
cd robustness_check
powershell -ExecutionPolicy Bypass -File run_robustness.ps1

# ── 方差分解（Gap 完成后，独立运行）──────────────────
python 13_variance_decomposition/01_shapley_owen_decomposition.py
python 13_variance_decomposition/02_decomposition_with_institution.py
python 13_variance_decomposition/04_table3_replication.py
```

### 冒烟测试（调试用）

在开始全量计算前，可使用 `debug_runner.py` 对 01–11 全部脚本做快速验证（每个脚本仅处理约 1% 的数据）：

```bash
cd C:\Users\Lenovo\Desktop\Capstone
python debug_runner.py
```

脚本会将所有输出写入 `D:\CapstoneData\debug_run\`，不影响真实数据。结束后输出一张 PASS/FAIL/SKIP 汇总表。

---

## 输出目录结构

```
D:\CapstoneData\
├── SciSciNet\
│   ├── ss\ss\                             原始 SciSciNet 文件（只读）
│   ├── ss_cleaned\
│   │   ├── ss_cleaned_all_source_correct.csv    [02 输出]
│   │   ├── ss_cleaned_all_source_nlp.csv         [07a 输出]
│   │   └── organized_by_year_l0\
│   │       ├── 2000\
│   │       │   ├── 2000_Economics.csv
│   │       │   └── ...
│   │       └── ...（至 2019）
│   └── processed\
│       ├── keywords_index.json                    [12-03 输出]
│       ├── papers_tf_{2000..2019}.parquet         [12-02 输出]
│       └── bidf_{2000..2019}.npy                 [12-03 输出]
│
├── OSP\
│   ├── original\                                  原始 OSP 文件（只读）
│   └── processed\
│       ├── syllabus_doc_text.parquet              [00 输出，一次性预处理]
│       ├── syllabus_combined_text.parquet         [12-01 输出]
│       ├── gap_results_raw.csv                    [12-04 原始输出备份]
│       └── gap_results.csv                        [12-04 过滤异常值后]
│
├── robustness_check\
│   ├── intermediate\
│   │   ├── yearmap_*.parquet                      [RC-01/02 年份映射缓存]
│   │   └── lags_*.npy                             [RC-01/02 滞后数组缓存]
│   ├── tau_by_field_standard.csv                  [RC-01 输出]
│   └── tau_by_field_ai_filtered.csv               [RC-02 输出]
│
└── variance_decomposition\
    ├── shapley_owen_results.csv                   [13-01 输出]
    ├── r2_by_subset.csv                           [13-01 输出]
    ├── gap_descriptive_stats.csv                  [13-01 输出]
    ├── decomposition_report.txt                   [13-01 输出]
    ├── institution_gap_descriptive.csv            [13-02 输出]
    ├── shapley_owen_original_matched.csv          [13-02 输出]
    ├── shapley_owen_extended.csv                  [13-02 输出]
    ├── institution_report.txt                     [13-02 输出]
    ├── table3_replication.csv                     [13-04 输出]
    └── table3_report.txt                          [13-04 输出]
```

---

## 环境依赖

```bash
pip install pandas numpy openpyxl pyarrow scikit-learn scipy
```


| 包           | 用途                                         |
| ----------- | ------------------------------------------ |
| `pandas`    | 数据读写、分组、合并                                 |
| `numpy`     | BIDF / TFBIDF 向量计算、余弦相似度矩阵乘法、τ 百分位计算       |
| `openpyxl`  | 读取 `OSP_CIP_MAG_Field_Index.xlsx`          |
| `pyarrow`   | 读写 `.parquet` 中间文件                         |
| `scikit-learn` | Shapley-Owen 分解中的 OLS/Ridge 回归及 R² 计算   |
| `scipy`     | 稀疏矩阵（`scipy.sparse`），用于 Table 3 复现的高维 FE   |


Python 版本要求：**3.10+**（使用了 `X | Y` 联合类型注解语法）

---

## 关键参数速查


| 参数              | 值           | 含义                                    |
| --------------- | ----------- | ------------------------------------- |
| τ（旧知识窗口）        | 14 年        | 旧知识中心 = 大纲年份 t - 14；窗口 = [t-15, t-13] |
| τ'（新知识窗口）       | 1 年         | 新知识中心 = 大纲年份 t - 1；窗口 = [t-2, t]      |
| 目标大纲年份          | 2015–2018   | 由数据范围与窗口宽度共同决定                        |
| AI 关键词数量        | 2166        | 多词短语（n-gram），最长 9 个词                  |
| Gap 异常值阈值       | 200         | Gap > 200 的结果被过滤（S_new ≈ 0 导致的数值不稳定）  |
| CHUNK_ROWS      | 500         | Gap 计算时每批处理的大纲数，用于控制内存                |
| τ 滞后范围          | (0, 80]     | 稳健性检验中有效引用滞后区间                        |
| USE_ABSTRACTS   | True        | RC-02 中是否同时扫描摘要文件（更准确，更慢）             |

