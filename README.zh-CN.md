# VESTA-mcp

[English](README.md) | 简体中文

**VESTA-mcp** 是面向 AI Agent 与 [VESTA](https://jp-minerals.org/vesta/) 的规范化 **CLI + MCP（Model Context Protocol）** 双入口桥接工具，提供晶体结构检查、格式转换、三维渲染与常用建模功能（基于 ASE 与 pymatgen）。

- **CLI（`vesta-mcp`）**：面向 AI 凭记忆不易出错的高频终端命令，支持 `--json` 结构化输出。
- **MCP（`vesta-mcp serve`）**：面向冷门或易错参数（如 3×3 超胞矩阵、密勒指数、切面厚度/层数互斥参数、输出分辨率与路径安全校验），提供严格的 JSON Schema 校验。

> [!IMPORTANT]
> **非官方第三方开源项目声明**：`VESTA-mcp` 是独立的第三方开源封装工具，与 VESTA 官方作者无任何从属或背书关系。本项目**不内置、也不分发** VESTA 软件本体，用户需自行从 [VESTA 官网](https://jp-minerals.org/vesta/) 下载并安装 VESTA。

## 能实现什么功能

### 架构与双入口流程

```mermaid
flowchart LR
    Agent["AI Agent"] --> CLI["CLI（高频直觉命令）"]
    Agent --> MCP["MCP Server（强 Schema 防错校验）"]
    CLI --> Engine["核心引擎：ASE / pymatgen 建模 + .vesta 模板 + VESTA CLI"]
    MCP --> Engine
    Engine --> Conv["结构信息提取与格式转换"]
    Engine --> Model["晶体建模（扩胞 / 切面 / 真空层）"]
    Engine --> Render["稳定 3D 渲染出图（PNG）"]
```

### 功能清单速览

| 核心功能 | CLI / MCP 入口 | 功能说明 | 需要 VESTA |
| :--- | :--- | :--- | :---: |
| **环境诊断** | `doctor` / `vesta_doctor` | 检测本机 VESTA 版本并验证无界面 CLI 连通性 | 是 |
| **结构信息提取** | `inspect` / `vesta_inspect` | 提取化学式、元素组成、晶格参数、体积与空间群 | 否 |
| **无界面多格式互转** | `convert` / `vesta_convert` | 无 GUI 弹窗完成 `.cif`、`.vasp`/POSCAR、`.xyz`、`.vesta` 互转 | 是 |
| **模板与视角可控出图** | `render` / `vesta_render` | 支持旋转视角、缩放比例与精准子进程回收的 PNG 渲染 | 是 |
| **周期性扩超胞** | `supercell` / `vesta_build_supercell` | 按 `[nx, ny, nz]` 倍数或 3×3 整数矩阵扩展超胞 | 否 |
| **晶面切割（Slab）** | `slab` / `vesta_build_slab` | 按密勒指数切面，支持厚度、真空层与端面移位选择 | 否 |
| **添加真空层** | `vacuum` / `vesta_add_vacuum` | 沿 `a`/`b`/`c` 轴居中原子并设置精确双侧总真空厚度 | 否 |

### 视觉展示（全功能真实运行效果）

以下全部 8 项核心能力示例均基于公开标准岩盐结构 NaCl（`Fm-3m`，`a = 5.6402 Å`，8 原子）由本项目真实运行生成：

#### 晶体建模与三维渲染（`render` / `supercell` / `slab` / `vacuum`）

| `render` — 视角与缩放可控渲染（456×387 PNG） | `supercell` — 2×2×2 周期性扩超胞（64 原子） |
| :---: | :---: |
| ![NaCl 原始晶胞渲染](docs/assets/nacl-sample.png) | ![NaCl 2x2x2 超胞渲染](docs/assets/nacl-supercell.png) |
| 支持自定义旋转视角与缩放构图，兼容结构文件与 `.vesta` 样式模板场景直接输入（`vesta_render`）。 | 将 8 原子原始晶胞周期扩展为 64 原子超胞，晶格常数 `a = 11.2804 Å`（`vesta_build_supercell`）。 |
| `uv run vesta-mcp render nacl.cif nacl-sample.png --rotate-x 18 --rotate-y 28 --scale 0.6` | `uv run vesta-mcp supercell nacl.cif supercell.cif -s 2,2,2` |

| `slab` — (100) 晶面切割（`c = 16.92 Å`） | `vacuum` — 15 Å 双侧总真空层调整（`c = 23.46 Å`） |
| :---: | :---: |
| ![NaCl 100 晶面切割渲染](docs/assets/nacl-slab.png) | ![NaCl 100 切面加 15 A 真空层渲染](docs/assets/nacl-slab-vacuum.png) |
| 按 `(100)` 密勒指数切出 4 层表面薄片（`P4/nmm`，8 原子）及基础间距（`vesta_build_slab`）。 | 在同一 4 层切面基础上居中原子并拉长至 15 Å 总真空层，同视角对比一目了然（`vesta_add_vacuum`）。 |
| `uv run vesta-mcp slab nacl.cif slab.cif -m 1,0,0 --min-slab 10 --min-vacuum 2` | `uv run vesta-mcp vacuum slab.cif slab_vac.cif -v 15 --axis 2` |

#### 环境诊断、结构检查、格式转换与 MCP 协议（`doctor` / `inspect` / `convert` / `serve`）

| `doctor` — 环境一键诊断 | `inspect` — 离线结构信息提取 |
| :---: | :---: |
| ![vesta-mcp doctor 输出](docs/assets/showcase-doctor.svg) | ![vesta-mcp inspect 输出](docs/assets/showcase-inspect.svg) |
| 自动检测本机 VESTA 版本并完成无界面 CIF 探针校验，兼容 Windows `-nogui` 退出码（`vesta_doctor`）。 | 基于 ASE / pymatgen 离线提取化学式、元素计数、晶格参数、体积与空间群（`vesta_inspect`）。 |
| `uv run vesta-mcp doctor` | `uv run vesta-mcp inspect nacl.cif` |

| `convert` — 无界面多格式互转 | `serve` — MCP Server 与 AI Agent 接入 |
| :---: | :---: |
| ![vesta-mcp convert 输出](docs/assets/showcase-convert.svg) | ![vesta-mcp serve 工具与协议](docs/assets/showcase-mcp.svg) |
| 无 GUI 弹窗原子落盘完成 `.cif` 到 `.vasp`/POSCAR、`.xyz`、`.vesta` 格式转换（`vesta_convert`）。 | 通过 stdio JSON-RPC 2.0 暴露全部 7 个强 Schema 校验工具，直连 Orca、Claude Desktop、Codex、Cursor。 |
| `uv run vesta-mcp convert nacl.cif nacl.vesta` | `uv run vesta-mcp serve` |

## 安装与配置

环境要求：Python `>= 3.10`、[`uv`](https://docs.astral.sh/uv/)，以及本机安装的 VESTA（`doctor`、`convert`、`render` 需要 VESTA；`inspect` 与建模命令基于 ASE/pymatgen 可离线运行）。

```bash
uv sync
```

如需严格复现 `uv.lock` 锁定依赖，请运行 `uv sync --locked`。

### 配置 VESTA 路径（`VESTA_PATH`）

`vesta-mcp` 按以下优先级查找 VESTA 可执行文件：

1. CLI 参数 `--vesta <路径>`（支持可执行文件或安装目录）
2. 环境变量 `VESTA_PATH`（支持可执行文件或安装目录）
3. 常见默认安装路径（`C:\VESTA\VESTA.exe`、`C:\Program Files\VESTA\VESTA.exe`、`C:\Program Files (x86)\VESTA\VESTA.exe`、`/Applications/VESTA/VESTA.app/Contents/MacOS/VESTA`、`/usr/local/bin/VESTA`）
4. 系统 `PATH`（`VESTA.exe`、`VESTA`、`vesta`）

```powershell
# PowerShell
$env:VESTA_PATH = "C:\path\to\VESTA\VESTA.exe"
uv run vesta-mcp doctor --json
```

```bash
# bash / zsh
export VESTA_PATH="/path/to/VESTA"
uv run vesta-mcp doctor --json
```

## CLI 速查表

除 `serve` 外，所有子命令均支持 `--json` 输出。

| 子命令 | 用法 | 核心参数与默认值 |
| :--- | :--- | :--- |
| `doctor` | `vesta-mcp doctor` | `--vesta PATH`、`--timeout 15.0`、`--json` |
| `inspect` | `vesta-mcp inspect INPUT` | `--json`（化学式、元素计数、晶格参数、体积、空间群） |
| `convert` | `vesta-mcp convert INPUT OUTPUT` | `--vesta PATH`、`--timeout 30.0`、`--json`（`.vesta` 用 `-save`，其余用 `-o`） |
| `render` | `vesta-mcp render INPUT OUTPUT` | `--rotate-x`、`--rotate-y`、`--rotate-z`（度）、`--scale`（`> 0`）、`--vesta PATH`、`--timeout 20.0`、`--json` |
| `supercell` | `vesta-mcp supercell INPUT OUTPUT -s SCALING` | `-s/--scaling`（`'2,2,1'` 或 9 整数 / JSON 3×3 矩阵）、`--json` |
| `slab` | `vesta-mcp slab INPUT OUTPUT -m MILLER` | `-m/--miller`（如 `'1,1,1'`）、`--min-slab 10.0`、`--min-vacuum 15.0`、`--shift 0`、`--no-primitive`、`--json` |
| `vacuum` | `vesta-mcp vacuum INPUT OUTPUT -v VACUUM` | `-v/--vacuum`（双侧总真空厚度，Å）、`--axis {0,1,2}`（默认 `2`）、`--json` |
| `serve` | `vesta-mcp serve` | 启动 MCP stdio 服务 |

常用流水线示例：

```bash
uv run vesta-mcp doctor --json
uv run vesta-mcp inspect input.cif --json
uv run vesta-mcp supercell input.cif supercell.cif -s 2,2,1
uv run vesta-mcp slab input.cif POSCAR -m 1,1,1 --min-slab 10 --min-vacuum 15
uv run vesta-mcp vacuum POSCAR slab_vac.cif -v 18 --axis 2
uv run vesta-mcp convert slab_vac.cif slab_vac.vesta
uv run vesta-mcp render slab_vac.vesta preview.png --rotate-x 18 --rotate-y 28 --scale 0.6
```

## MCP 服务与 7 个工具说明

通过 `uv run vesta-mcp serve` 启动 stdio MCP 服务。所有 7 个工具均返回结构化结果（成功时含 `ok: true`，失败时返回 `ok: false`、`error` 与 `hint`），并校验路径安全（禁止 `..`、`@`、空字符、系统保留文件名以及覆盖输入文件）。

| MCP 工具名 | 功能 | 参数与 Schema 约束 |
| :--- | :--- | :--- |
| `vesta_doctor` | 检查环境版本并探测无界面 VESTA | `timeout: float = 15.0`（`> 0`） |
| `vesta_inspect` | 检查化学式、晶格、体积与空间群 | `input_path: str` |
| `vesta_convert` | 无界面 VESTA 格式转换 | `input_path`、`output_path`、`output_format: "cif" \| "vasp" \| "xyz" \| "vesta"`、`timeout = 30.0`（输出后缀须与 `output_format` 一致） |
| `vesta_render` | 将结构文件或 `.vesta` 渲染为 PNG | `input_path`、`output_path`（`.png`），可选 `rotate_x`/`rotate_y`/`rotate_z`（`-360..360`）、`scale`（`> 0`）、`width` 与 `height`（`1..4096`，须同时提供或同时省略，按比例适配填充）、`timeout = 20.0` |
| `vesta_build_supercell` | 周期结构扩胞 | `input_path`、`output_path`、`scaling`：`[nx, ny, nz]` 正整数三元组或非奇异 3×3 整数矩阵 |
| `vesta_build_slab` | 按密勒指数切面并加真空层 | `input_path`、`output_path`、`miller: [h, k, l]`（非零）、`min_slab_size`（Å）与 `layers`（整数层数）二选一（均省略时默认 `10.0` Å）、`min_vacuum_size = 15.0`、`shift_index = 0`、`primitive = true` |
| `vesta_add_vacuum` | 沿指定轴居中原子并添加总真空层 | `input_path`、`output_path`、`vacuum: float`（`> 0`，总厚度 Å）、`axis: 0 \| 1 \| 2 = 2` |

### MCP 客户端配置示例

适用于 Orca、Claude Desktop、Codex、Cursor 等支持 stdio 的 MCP 客户端：

```json
{
  "mcpServers": {
    "vesta-mcp": {
      "command": "uv",
      "args": ["--directory", "/path/to/VESTA-mcp", "run", "vesta-mcp", "serve"],
      "env": {
        "VESTA_PATH": "/path/to/VESTA/VESTA.exe"
      }
    }
  }
}
```

如果客户端已将工作目录设为仓库根目录，可将 `args` 简写为 `["run", "vesta-mcp", "serve"]`。

> AI Agent 使用规范请参考精简操作模板：[docs/SKILL.md](docs/SKILL.md)。

## Windows 实测行为与避坑说明

- **`-nogui` 成功时退出码 `-1` / `4294967295`**：Windows 下 VESTA 无界面模式即使转换成功也常返回 `-1`（无符号 `4294967295`）。`vesta-mcp` 先在临时目录写入并严格校验新生成的非空输出文件，再原子落盘，不依赖退出码误判失败。
- **`-export_img` 需交互桌面 OpenGL 上下文与精准进程回收**：VESTA 的图片导出依赖已解锁的交互式桌面与 OpenGL 环境（无头 CI 或锁屏会话下无法渲染）。`vesta-mcp render` 使用 `-open <file> -export_img <png> -close` 启动子进程，持续轮询 PNG 文件头、`IEND` 结束块及文件大小稳定性，确认落盘完整后仅终止本次拉起的子进程 PID，确保零残留 `VESTA.exe` 且不误杀用户已打开的 VESTA 窗口。
- **旋转视角构图建议（`--scale`）**：在 VESTA 默认缩放 `1.0` 下旋转晶胞时，边缘原子容易贴边或被裁切；配合 `--scale 0.6`（或在 `0.5–0.8` 间微调）可保证结构居中且四周留白完整。
- **周期性建模与 XYZ 格式**：`supercell`、`slab`、`vacuum` 均要求三维周期晶格。普通 XYZ 不含晶格信息，请使用 CIF、POSCAR/VASP 或扩展 XYZ（extended XYZ）。`vacuum` 参数代表沿目标轴**两侧合计**的总真空厚度。

## 开发与测试

```bash
# 代码风格检查
uv run ruff check .

# 离线 CI 测试模式（无需安装 VESTA 或 OpenGL 桌面）
uv run pytest -m "not live_vesta"

# 本机全量回归测试（包含真实 VESTA 转换与 PNG 渲染验收）
uv run pytest
```

项目路线图见 [PLAN.md](PLAN.md)，实测验收记录见 [PROGRESS.md](PROGRESS.md)。

## 开源协议

基于 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) 发布。
