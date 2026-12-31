# Lean Proof Factory · 716K 条训练样本

[English](README.md) · [Hugging Face](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/tree/v0.2.0) · [完整样例](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/examples/README.md) · [校验指南](docs/corpus.md) · [复现指南](docs/reproduce.md)

**v0.2.0** · Junjie Wang、Baorong Shi、Yuhan Sun · PIN Team

Lean Proof Factory 把 Lean 4 证明转成五类训练任务。Python 构造题面和答案，Lean 在原定理的上下文中重验完整证明。[v0.2.0 数据集](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/tree/v0.2.0) 覆盖 **13 个子集、180,348 个定理、716,360 条训练样本**。

| 想做什么 | 从哪里开始 | 所需环境 |
|---|---|---|
| 看样本或加载数据 | [数据集](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/tree/v0.2.0) · [同题五条完整对话](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/examples/zero_mem_projectiveCone.jsonl) | 浏览器，或 Python 与 `datasets` |
| 校验 13 个子集 | [校验下载的完整快照](docs/corpus.md) | Python 3.9+ 标准库 |
| 从源码生成新任务 | [运行固定版本的 Physlib 示例](docs/reproduce.md) | Python、Lean 4.37.1 和编译好的依赖 |

公开生成器目前支持固定版本的 Physlib。其余子集使用的跨仓库调度器尚未发布。

## 1. 从源码到训练样本

我们用 Python 规则和 Lean 4 构造任务，未调用教师模型或生成 API。这里描述的是数据加工过程，上游作者编写原证明时使用的工具可能不同。

![五类任务分别构造，经 Lean 重验后汇总 728,238 条样本，筛选至 716,360 条](docs/figures/pipeline-zh.png)

**Lean 如何验收。** 从原定理声明之前的环境开始，拼回完整证明，核对命题类型、所用公理和剩余目标。续写要匹配切分处的真实状态，修复要能复现首条报错，中间引理要在后续证明中实际使用。

**图里的数字如何读。** 五个分支标出通过重验、进入合并阶段的样本量。728,238 条输入中，11,350 条因答案可直接复制或来源问题被排除，498 条失去了配套整题证明，另有 30 条因跨机器冲突被移除。最终收录 **716,360 条**，合并阶段留存率为 **98.37%**。[筛选记录](docs/figures/production.json)和[最终统计](docs/figures/stats.json)分别列出各阶段数量。

## 2. 同一个定理怎样变成五类任务

为什么射影锥总包含零向量？[定义](https://github.com/openai/math/blob/25d68c071b4859f800ddbe07a3d51f37830104d2/lean/OAI/AlgebraicGeometry/ComplexGroups/HolomorphicAlgebraicity/ProjectiveCone.lean)只对非零向量提出条件。代入零向量后，`intro h` 引入假设 `h : 0 ≠ 0`。由于 `rfl` 证明了 `0 = 0`，`h rfl` 就给出了矛盾。下面摘录原模块中的证明。

```lean
theorem zero_mem_projectiveCone (Z : Set (Projectivization ℂ (ι → ℂ))) :
    (0 : ι → ℂ) ∈ projectiveCone Z := by
  intro h
  exact False.elim (h rfl)
```

| 任务 | 这道题给模型什么 | 模型应返回什么 | 全库收录量 |
|---|---|---|---:|
| `whole` 整题证明 | 以 `?PROOF` 结尾的定理声明 | 从 `by` 开始的完整证明 | 180,348 |
| `plan` 引理提示 | 定理声明和 `rfl` 的签名 | 在 `proof` 字段写出完整证明 | 178,682 |
| `resume` 证明续写 | 到 `intro h` 为止的前缀和当前目标 | 在 `completion` 中写出 `exact False.elim (h rfl)` | 86,427 |
| `repair` 错误修复 | 失败的 `assumption` 和 Lean 首条报错 | 在 `proof` 中返回修正后的完整证明 | 180,316 |
| `discover` 中间引理 | `intro h` 之后的证明状态 | 中间命题、证明和使用该命题的后续步骤 | 90,587 |

在 `discover` 中，答案把矛盾单独写成中间命题。拼接程序将它命名为 `p2_bridge`，最后一步直接使用这个引理。

```json
{
  "proposition": "False",
  "proof": "(h rfl)",
  "continuation": "\n  exact False.elim p2_bridge"
}
```

将前缀和这三个字段拼在一起，就能看到 Lean 实际检查的证明。

```lean
by
  intro h
  have p2_bridge : (False : Prop) := (h rfl)
  exact False.elim p2_bridge
```

[同题的五条完整对话](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/examples/zero_mem_projectiveCone.jsonl)可以拼回**两份 Lean 程序**。前四类复用原证明，第五类增加了一步 `have`。全库按程序字节去重得到 **270,935 份程序**。仅凭程序差异无法判断有多少种数学上独立的解法。

## 3. 在本地校验完整数据集

在工程根目录执行以下命令。下载需要 Hugging Face 命令行工具。已有完整快照时，将 `SNAPSHOT` 指向含 `manifest.json` 的目录，跳过下载即可。

```bash
export SNAPSHOT="$PWD/data/Lean-Proof-Corpus-v0.2.0"
hf download pin-team/Lean-Proof-Corpus --repo-type dataset \
  --revision v0.2.0 --local-dir "$SNAPSHOT"
python3 -B src/verify_corpus.py "$SNAPSHOT"
```

[校验器](src/verify_corpus.py)逐条读取 290 对训练与溯源文件，拼回证明，核对消息和程序的哈希。运行结束应显示 `716360` 条样本、`180348` 个定理和 `626406` 次引理引用。此过程使用 Python 标准库，不启动 Lean。[校验指南](docs/corpus.md)还介绍了如何检查完整性、追溯一条引理提示的来源。

## 4. 从一个模块生成任务

先按[环境说明](docs/reproduce.md)设置 `PHYS_REPO` 和 `LEAN_HOME`，准备好锁定版本的依赖。Lean 构建会执行上游代码，请先审阅源码，再在隔离目录中运行。

```bash
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export FACTORY_HOME="$PWD/out/neutrino"
export WORKERS=1
bash run.sh run
bash run.sh verify
```

查看 `$FACTORY_HOME/data/summary.json` 了解覆盖情况，在 `$FACTORY_HOME/data/failures.jsonl` 排查失败模块。发布验收时，这个模块在本地生成了 33 条样本，其中发布的 29 条全部匹配 ID 和证明信息。公开生成器未附带私有评测排除表，因此本地产量可能不同。

要处理固定版本的整个 Physlib，先执行 `unset MODULE` 并换一个空的 `FACTORY_HOME`，安装 tmux 后用 `bash run.sh start` 后台启动，使用 `bash run.sh status` 查看进度。续跑时沿用原输出目录和参数。

## 5. 数据覆盖与评测建议

每个定理有一条 `whole` 样本，其余任务每类至多一条。**63,101 个定理五类齐全**，适合在相同题目上对比不同任务。

![各类任务的最终数量和定理覆盖分布](docs/figures/coverage-zh.png)

- **按定理划分数据。** 用溯源索引中的 `parent` 把同题任务放在同一划分。跨领域评测还应按模块或定理家族分组。已有的留出集检查仍可能漏掉写法不同但语义相同的命题。
- **单独报告有提示的成绩。** 部分 `plan` 提示来自参考证明。对于 `discover`，Lean 能检查后续证明是否用到了引理。要判断引理是否降低了难度，还需要删步对照。

### 训练时需要多长的上下文？

按未压缩的 JSONL 字节数统计，样本中位数介于 8 和 16 KiB 之间。建议先用训练模型的分词器统计 token 数，再确定上下文长度，避免截掉最后一步证明或答案结尾。

![按 KiB 统计的序列化样本大小分布](docs/figures/length-zh.png)

## 6. 版本变化

| 指标 | v0.1.0 | v0.2.0 | 净增 |
|---|---:|---:|---:|
| 训练样本 | 75,116 | 716,360 | +641,244 |
| 来源定理 | 18,279 | 180,348 | +162,069 |
| 五类任务齐全的定理 | 7,298 | 63,101 | +55,803 |
| 子集 | 3 | 13 | +10 |

本版沿用上一版的 72,865 条样本，移除 2,251 条，新增 643,495 条，净增 641,244 条。

[构造方法](docs/method.md) · [参与贡献](CONTRIBUTING.md) · [安全说明](SECURITY.md) · [更新记录](CHANGELOG.md)

## 7. 许可与署名

项目原创部分采用 [Apache-2.0](LICENSE)。使用或再分发上游证明、注释和引理签名时，**请遵守来源仓库及具体文件的许可要求**，保留相应的署名与修改说明。[来源索引](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/NOTICE.md)可用于追溯上游版本和贡献者。

代码与数据的署名方式见[许可指南](LICENSING.md)。

## 8. 引用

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
