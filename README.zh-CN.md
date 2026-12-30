# Lean Proof Factory · 75K 条训练样本

从 Lean 4 源码中提取真实证明状态，为每个定理构造最多五类训练任务，再用 Lean 逐条验证重建的完整证明。

[English](README.md) · [Hugging Face 数据集](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) · [复现指南](docs/reproduce.md) · [验证原理](docs/method.md) · [许可证与上游条款](LICENSING.md)

**Junjie Wang**（PIN Team） · **Yuhan Sun**（PIN Team）

**v0.1.0 · [Lean-Proof-Corpus](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus)** · 75,116 条训练样本 · 18,279 个原始定理 · 3 个子集

读取数据只需要 Python。重新生产首版样本需要 Python 3.9+、Lean 4.37.1 和指定版本的 Physlib。无需模型、GPU 或 API 密钥。

> 本项目的原创代码和文档采用 **[Apache-2.0](LICENSE)**。使用示例或用本工具生成、分发数据时，**请同时遵守来源仓库及对应文件的许可证**，保留适用的署名与修改声明。详见[上游许可说明](LICENSING.md)。

## 一道定理，五类任务

三个相位角都为零时，对角相位矩阵等于单位矩阵。[Prabhoda Chandra Sarjapur 在 Physlib 中的证明](https://github.com/leanprover-community/physlib/blob/272362610c71f9f131cfb2fa6ab7fc03364dd355/Physlib/Particles/NeutrinoPhysics/Basic.lean#L31-L34)先用 `ext i j` 把矩阵相等转化为对应元素相等，再用 `simp` 化简。下面省略了导入和 `diagPhase` 的定义。

```lean
lemma diagPhase_zero:
    diagPhase (fun _ : Fin 3 => 0) = 1 := by
    ext i j
    simp [Matrix.one_apply]
```

例如，**局部续写**让模型从第一步结束的位置接着证明。此时 Lean 给出的真实目标如下。

```text
i j : Fin 3
⊢ diagPhase (fun x => 0) i j = 1 i j
```

模型只需返回最后一行。下面是去掉空推理分隔符后的答案，四个前导空格会原样拼回 Lean 源码。

```json
{
  "completion": "    simp [Matrix.one_apply]"
}
```

每条训练样本包含一份任务输入和一份参考答案。下表前三列用 `diagPhase_zero` 展示五种任务，最后一列统计三个子集的样本总数。

| 任务 | 本题输入 | 预期答案 | 全数据集样本数 |
|---|---|---|---:|
| 整题 `whole` | 以 `?PROOF` 结尾的声明 | 从 `by` 开始的完整证明项 | 18,279 |
| 引理提示 `plan` | 原声明和包括 `Matrix.ext` 在内的四条签名 | 在 `proof` 中给出完整证明 | 18,156 |
| 局部续写 `resume` | 执行 `ext i j` 后的前缀和目标 | 在 `completion` 中仅补上剩余代码 | 11,063 |
| 中间命题 `discover` | 原始矩阵等式 | 给出逐元素相等的命题、证明和使用它的后续步骤 | 9,342 |
| 首错修复 `repair` | 错误的 `constructor` 和 Lean 首条诊断 | 在 `proof` 中给出修复后的完整证明 | 18,276 |

**这道定理生成了 5 条训练样本，能还原出 2 份不同的 Lean 程序。** 整题、引理提示、续写和修复的答案还原出同一份程序。桥接任务引入中间引理 `p2_bridge`，得到另一份程序。

<details>
<summary>展开中间命题、局部证明和收尾步骤的真实答案</summary>

```json
{
  "proposition": "∀ (i j : Fin (3 : ℕ)), diagPhase (fun (x : Fin (3 : ℕ)) => (0 : ℝ)) i j = (1 : Matrix (Fin (3 : ℕ)) (Fin (3 : ℕ)) ℂ) i j",
  "proof": "by\n      intro i j\n      simp [Matrix.one_apply]",
  "continuation": "\n    ext i j\n    exact p2_bridge i j"
}
```

生成器将中间命题命名为 `p2_bridge`。后续证明用 `p2_bridge i j` 完成逐元素比较，最后由 Lean 检查完整程序。

</details>

[查看五条原始对话记录](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/examples/diagPhase_zero.json) · [上游署名与修改记录](NOTICE)

## 数据生产流程

![从 Lean 源码到首版训练数据的生产流程](docs/figures/pipeline-zh.png)

**答案从哪里来？** Lean 解析并执行上游证明，记录真实目标，最后重验构造出的答案。Python 根据这些信息按规则出题。v0.1.0 没有收录教师模型生成的答案。

- **65,774 条**整题、引理提示、续写和修复样本在拼回完整程序后，与上游源码逐字节一致。修复题的错误由规则注入，诊断来自 Lean，标准答案恢复原证明。
- **9,342 条**桥接样本从原证明中提取或构造中间命题，插入 `have` 并在后续证明中使用。与同一定理的整题样本相比，5,939 条证明项指纹改变，5,909 条结构指纹改变。指纹变化不能证明解法在数学上独立。

图中五个分支统计的是**验证前的候选答案数**。122,949 个候选答案中，102,423 个通过 Lean 验证和任务检查。每个定理的每类任务最多保留一个答案，得到 77,496 条样本。跨模块去重后剩余 76,790 条，来源审查暂缓收录其中 1,674 条，最终保留 **75,116 条训练样本**。

[各阶段计数](docs/figures/production.json) · [重绘与复核](docs/reproduce.md#5-reproduce-the-figures)

## 首版数据

![各任务与子集的训练样本数](docs/figures/overview-zh.png)

| 子集 | 训练样本数 | 原始定理数 | 五类任务齐全的定理数 |
|---|---:|---:|---:|
| `Physlib` | 28,353 | 7,014 | 2,459 |
| `PhyslibAlpha` | 41,332 | 9,895 | 4,359 |
| `QuantumInfo` | 5,431 | 1,370 | 480 |
| **合计** | **75,116** | **18,279** | **7,298** |

三个子集来自同一上游仓库的三个库根，均只提供 `train`。1,724 个模块贡献了样本。按完整源码去重得到 27,621 份程序，按证明项去重得到 24,208 个指纹，抽象表达式结构后得到 22,299 个指纹。这些数字不能直接换算为独立数学解法数。

**18,279 个定理中，7,298 个（39.9%）具备全部五类任务的样本。** 在完整证明超过 1,024 个 UTF-8 字节的 864 个定理中，857 个有续写样本，750 个有桥接样本。模型训练收益需要单独评测。

[分子集覆盖率](docs/figures/coverage-zh.png) · [证明长度分布](docs/figures/length-zh.png) · [绘图数据](docs/figures/stats.json) · [复现图表](docs/reproduce.md#5-reproduce-the-figures)

## 只读数据

在仓库根目录设置数据路径。查看、校验文件时只需要 Python 标准库。

```bash
export SNAPSHOT=/absolute/path/to/Lean-Proof-Corpus
python3 -B src/dataset.py show "$SNAPSHOT" diagPhase_zero
python3 -B src/dataset.py check "$SNAPSHOT"
```

训练文件每行存放一条样本，顶层字段只有 `id` 和 `messages`。三条消息依次为 system、user 和 assistant。四类过程题的输入和答案在消息里编码为 JSON。各子集的 `provenance/<子集名>/index.jsonl` 一一记录对应的原始定理、来源、任务、程序、证明项和回执摘要。读取两份文件时按 ID 核对。各子集均仅有 train 划分。不要打散同一定理的不同视图后随机划分评测集。

## 运行 Lean

按[环境说明](docs/reproduce.md)准备可信的上游检出目录、锁定依赖和工具链，设置 `PHYS_REPO`、`LEAN_HOME`。先从小模块起步。

```bash
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export FACTORY_HOME="$PWD/out/neutrino"
export WORKERS=1
bash run.sh run
bash run.sh verify
python3 -B src/compare.py "$SNAPSHOT" "$FACTORY_HOME" "$MODULE"
```

本地复跑该模块生成了 33 条样本。数据集收录的 30 条均与复跑结果一致。其余 3 条来自同一个定理，因与内部评测集重叠而被排除。代码仓库中的评测过滤表默认为空，使用前请按自己的评测集配置隔离规则。

整库运行时取消 `MODULE`，切换到新输出目录，然后执行 `bash run.sh start`。使用 `status` 查看进度，`pause` 请求暂停，`resume` 在前台恢复。模块重试、缓存校验和失败记录均在本地完成。不要将生成的 candidate 和已有快照重复相加。

## 验证与局限

原始生产时对候选答案重新执行 Lean，检查声明边界、目标类型、证明项、公理及本地隔离规则。续写要求真实状态匹配，桥接要求中间命题通过检查且被使用，错误修复要求两次复现相同首错。打包时逐条核对重组源码与已通过重验的程序一致。离线校验本身不运行 Lean。

提示引理使用了参考解信息，修复题使用合成错误。桥接被使用不能证明它是必要步骤。数据构造未证明模型训练收益。首版只开放准备好的 Physlib 工程，其他仓库尚在适配。项目使用原创指令，样本不含教师模型的推理过程。

## 引用

### Lean Proof Factory

使用本项目的代码或数据时，请引用 GitHub 仓库 [wanng-ide/lean-proof-factory](https://github.com/wanng-ide/lean-proof-factory)。

Junjie Wang and Yuhan Sun. *Lean Proof Factory*, v0.1.0. PIN Team. GitHub.

```bibtex
@software{wang_sun_lean_proof_factory,
  author       = {Wang, Junjie and Sun, Yuhan},
  title        = {Lean Proof Factory},
  organization = {PIN Team},
  version      = {v0.1.0},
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
