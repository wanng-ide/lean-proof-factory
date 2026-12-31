# Lean Proof Factory · 716K 条训练样本

[English](README.md) · [Hugging Face](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) · [完整样例](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/examples/README.md) · [统计口径](docs/figures/stats.json) · [许可与署名](LICENSING.md)

**v0.2.0** · Junjie Wang、Baorong Shi、Yuhan Sun · PIN Team

从 Lean 4 定理构造证明任务，在本地核对导出的训练数据。

**716,360 条训练样本**来自 **13 个子集、180,348 个来源定理**。每个定理都有完整证明，**63,101** 个定理五类任务齐全。本项目使用 Python 和 Lean 构造任务，未调用教师模型或外部生成 API。

![任务分布与定理覆盖](docs/figures/coverage-zh.png)

训练数据见 [Hugging Face](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus)。用 Python 3.9+ 和[离线校验器](src/verify_corpus.py)可以核对全部 13 个子集。公开生成器目前支持固定版本的 Physlib，跨仓库生产调度器尚未随代码发布。

## 一道定理，五种训练任务

为什么每个射影锥都包含零向量？[原始定义](https://github.com/openai/math/blob/25d68c071b4859f800ddbe07a3d51f37830104d2/lean/OAI/AlgebraicGeometry/ComplexGroups/HolomorphicAlgebraicity/ProjectiveCone.lean)只对非零向量提出条件。代入零向量后，假设 `h : 0 ≠ 0` 自身就会导致矛盾。下面摘录定理和证明，省略所在模块的上下文。

```lean
theorem zero_mem_projectiveCone (Z : Set (Projectivization ℂ (ι → ℂ))) :
    (0 : ι → ℂ) ∈ projectiveCone Z := by
  intro h
  exact False.elim (h rfl)
```

| 任务 | 给模型的输入 | 目标答案 |
|---|---|---|
| `whole` 整题证明 | 以 `?PROOF` 结尾的定理声明 | 上面的完整 Lean 证明 |
| `plan` 引理提示 | 定理和 `rfl` 的签名 | 在 `proof` 字段给出完整证明 |
| `resume` 证明续写 | 到 `intro h` 为止的前缀及真实目标 | 在 `completion` 中写出 `exact False.elim (h rfl)` |
| `repair` 错误修复 | 失败的 `assumption` 和 Lean 诊断 | 修正后的完整证明 |
| `discover` 桥接引理 | `intro h` 后的证明状态 | 中间命题、证明及使用该命题的后续步骤 |

实际的 `discover` 答案把矛盾单独写成中间命题。

```json
{
  "proposition": "False",
  "proof": "(h rfl)",
  "continuation": "\n  exact False.elim p2_bridge"
}
```

[这五条完整对话](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/examples/zero_mem_projectiveCone.jsonl)能重建出 **两份不同的 Lean 程序**。前四种任务复用原证明，最后一种显式引入 `p2_bridge`。全库按程序字节去重后有 270,935 份程序，不能把它们都算作独立解法。

## 校验已下载的 v0.2.0 数据

在工程根目录执行。校验器只使用 Python 标准库。

```bash
export SNAPSHOT="/path/to/Lean-Proof-Corpus"
python3 -B src/verify_corpus.py "$SNAPSHOT"
```

校验器读取全部 290 对训练和溯源分片，重算消息、提示、程序的哈希，核对任务覆盖及 626,406 次候选引理引用。完整性检查与 Lean 重放的区别见[校验指南](docs/corpus.md)。

## 数据如何产生与验收

![生产与筛选流程](docs/figures/pipeline-zh.png)

1. **生成。** Python 固定源码和依赖版本，Lean 提供声明边界、证明状态和可见引理签名。部分提示来自参考证明用过的常量，`plan` 适合衡量有提示的证明能力。
2. **重放。** 生产时由 Lean 检查重建证明和允许的公理。续写使用真实目标，修复要求错误可复现，桥接要求后续证明用到该引理。用到引理本身不能证明它降低了难度。
3. **合并。** 728,238 条输入中，因答案可直接复制或来源风险排除 11,350 条，因缺少配套整题排除 498 条，跨机器去重移除 8 组冲突中的 30 条，最终留存 98.37%。
4. **审计。** 逐条对照生产回执，执行冻结评测集的重叠检查，并重编译修复后的 108 个 Mathlib 模块。本次打包没有重新编译全部历史证明，精确匹配和规范化指纹仍可能漏掉语义近似题。

## 在本地生成一个模块

先按 [Physlib 环境说明](docs/reproduce.md)设置 `PHYS_REPO` 和 `LEAN_HOME`。Lean 项目可执行构建代码，请使用可信来源和隔离的工作目录。

```bash
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export FACTORY_HOME="$PWD/out/neutrino"
export WORKERS=1
bash run.sh run
bash run.sh verify
```

运行支持的完整配置时，换用新输出目录，取消 `MODULE`，在已安装 tmux 的环境中执行 `bash run.sh start`，用 `bash run.sh status` 查看进度。公开过滤表不含私有评测集，本地产量可能不同。

[Method](docs/method.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## 版本规模对比

| 指标 | v0.1.0 | v0.2.0 | 净增 |
|---|---:|---:|---:|
| 训练样本 | 75,116 | 716,360 | +641,244 |
| 来源定理 | 18,279 | 180,348 | +162,069 |
| 五类任务齐全的定理 | 7,298 | 63,101 | +55,803 |
| 子集 | 3 | 13 | +10 |

## 样本大小

按序列化字节数统计，样本中位数落在 8–16 KiB 区间。请用目标模型的分词器测量长度，再决定上下文截断策略。

![样本长度分布](docs/figures/length-zh.png)

## 许可与署名

本项目原创部分使用 [Apache-2.0](LICENSE)。**使用或再分发时请遵守源仓库及具体文件的许可。** [署名与改动记录](LICENSING.md)和[数据集来源索引](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/NOTICE.md)可用于追溯引理来源。纯 Python 与 Lean 指本项目的任务构造环节，上游作者可能采用其他方式撰写证明。

## 引用

### Lean Proof Factory

使用本项目的代码或数据时，请引用 GitHub 仓库 [wanng-ide/lean-proof-factory](https://github.com/wanng-ide/lean-proof-factory)。

Junjie Wang, Baorong Shi, and Yuhan Sun. *Lean Proof Factory*, v0.2.0. PIN Team. GitHub.

```bibtex
@software{wang_shi_sun_lean_proof_factory,
  author       = {Wang, Junjie and Shi, Baorong and Sun, Yuhan},
  title        = {Lean Proof Factory},
  organization = {PIN Team},
  version      = {v0.2.0},
  publisher    = {GitHub},
  url          = {https://github.com/wanng-ide/lean-proof-factory}
}
```

### Riemann-8K

本项目的五类任务设计和对话格式参考了 [Riemann-8K-SFT](https://huggingface.co/datasets/WaltonFuture/Riemann-8K-SFT/tree/847019cf6c9fa077fb42225fb71547b48bc4b92c)。Wei 等人（2026）在[论文](https://arxiv.org/abs/2612.32252)中介绍了如何从黎曼猜想的 Lean 形式化证明中提取中间定理，并用 Lean 验证生成的训练样本。

如果 Riemann-8K 数据集或其构造方法对你的研究有帮助，也请引用这篇论文。

```bibtex
@article{wei2026riemann8k,
  title   = {{Riemann-8K}: Mining a {Riemann Hypothesis} Formalization for High-Quality Verified Training Data},
  author  = {Wei, Lai and Zou, Xiangyu and Kong, Linghe and Huang, Weiran},
  journal = {arXiv preprint arXiv:2612.32252},
  year    = {2026},
  url     = {https://arxiv.org/abs/2612.32252}
}
```
