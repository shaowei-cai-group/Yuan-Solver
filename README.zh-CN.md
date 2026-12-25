# Yuan-Solver 自进化元求解器

[English](README.md) · 简体中文

Yuan-Solver 是一个能**在求解过程中设计算法**的自进化元求解器。大语言模型智能体分析问题结构，协调布尔可满足性（SAT）、伪布尔可满足性（PBS）和混合整数规划（MIP）求解器，分工解决同一道难题。每完成一批任务，系统就从中提炼可复用的算法，并改进智能体选择和验证算法的方法。

在我们的测试中，Yuan-Solver **解出了全部 2,513 个实例**。其中，2,273 个来自 2024 至 2026 年国际 SAT 竞赛主赛道和国际伪布尔竞赛的两个判定赛道，已跨年去重。其余 240 个覆盖了 MIPLIB 2017 v2 的整个基准测试集。

## 测试结果

| 测试集 | 解出数 / 实例数 | 求解率 | 单例时限 | 线程数 |
| --- | ---: | ---: | ---: | ---: |
| SAT 主赛道 | 1,166 / 1,166 | 100% | 5,000 秒 | 1 |
| PBS 线性判定（DEC-LIN） | 1,080 / 1,080 | 100% | 3,600 秒 | 1 |
| PBS 非线性判定（DEC-NLC） | 27 / 27 | 100% | 3,600 秒 | 1 |
| [MIPLIB 2017 v2][miplib] | 240 / 240 | 100% | 7,200 秒 | 12 |
| **合计** | **2,513 / 2,513** | **100%** | — | — |

我们在搭载 AMD EPYC 9Y54 处理器的服务器上测试了 Yuan-Solver。竞赛测试集中，**131 个 SAT 实例和 87 个 PBS 实例**曾在当届相应赛道中难倒所有参赛求解器。重复出现的难例只计一次，PBS 统计涵盖串行和并行参赛配置。

<details>
<summary>查看 2024 至 2026 年各赛道逐年对照结果</summary>

下表按各届原始测试集统计，重复出现的实例逐年计入。SAT 对照项为当届主赛道冠军，PBS 对照项为当届相应赛道解出实例最多的串行求解器。对照成绩取自各届竞赛官网，Yuan-Solver 成绩来自团队独立测试。

| 赛道 | 实例数 | 对照求解器 | 对照解出 | Yuan-Solver 解出 |
| --- | ---: | --- | ---: | ---: |
| [SAT 2024][sat24] | 400 | Kissat-sc2024 | 306 | 400 |
| [SAT 2025][sat25] | 400 | AE-Kissat-MAB | 327 | 400 |
| [SAT 2026][sat26] | 400 | Satsuma-iter+Kissat | 276 | 400 |
| [PBS 2024 DEC-LIN][pb24] | 397 | Hybrid-CASHWMaxSATDisjCadSP+Exact | 312 | 397 |
| [PBS 2025 DEC-LIN][pb25] | 502 | SCIP-NaPS | 406 | 502 |
| [PBS 2026 DEC-LIN][pb26lin] | 492 | Local-PB | 399 | 492 |
| [PBS 2024 DEC-NLC][pb24] | 10 | FiberSCIP | 9 | 10 |
| [PBS 2025 DEC-NLC][pb25] | 10 | pb_picat | 9 | 10 |
| [PBS 2026 DEC-NLC][pb26] | 10 | scip-printemps | 8 | 10 |

按三届原始测试集汇总，SAT 主赛道冠军共解出 909/1,200 个实例（75.75%）。PBS 两个赛道各届最佳串行求解器分别解出 1,117/1,391 个线性实例（80.30%）和 26/30 个非线性实例（86.67%）。

</details>

在 MIPLIB 2017 的[公开测试][milp]中，表现最佳的商用求解器解出了 [240 个实例中的 225 个][milp-results]（93.75%）。Yuan-Solver 在研究团队的测试中解出了 MIPLIB 2017 v2 基准测试集的全部 240 个实例（100%）。

## 工作原理

![内置求解器与智能体同时启动，共享算法库支持跨问题复用，系统根据每批求解记录迭代更新。](yuan-solver-zh.png)

1. **边求解，边设计算法。** 内置求解器开始搜索时，大语言模型智能体同时分析原始约束和求解日志。它可以调度已有求解器，也可以设计搜索与剪枝规则，编写并编译专用程序。系统在同一时限内按原始约束核验结果。
2. **让不同求解器分工。** 智能体根据问题的数学结构，从共享算法库中选择和组合方法。以 MIPLIB 难例 [`supportcase22`][case] 为例，MIP 求解器先找到一个可行解，给出目标值的上界。经过多轮改进的并行 SAT 求解器随后证明，不存在目标值更小的可行解。上下界由此相等，最优性得到证明。
3. **递归自我改进（RSI）。** 每批任务结束后，系统分析哪些搜索步骤耗时最长、哪些方法失效，将有效的专用算法推广到同类问题并加入共享库。系统还会改进智能体识别问题结构、设计和验证算法的策略。负责更新的程序也能修改自身代码。新版本通过独立评测后才会启用。

## 工业应用

- **工程机械实时通信调度。** 团队利用 Volvo Construction Equipment 公开的通信数据构建了 20 个测试实例。在通信速率为 134 kbit/s 的实例以及更难的临界不可行实例上，系统生成的专用算法仅需约 **2 毫秒**即可判定能否满足调度要求，较对照求解器加速约 1,000 倍。
- **电力系统调度。** 94 个测试实例涵盖火电机组组合、新能源消纳、抽水蓄能调度、山火风险下的输电网络重构和跨区域水电优化。其中，专用算法在多个大规模调度实例上平均用时约 **100 毫秒**，较参与对比的商用求解器加速数千倍。

以上耗时指专用算法在所述实例上的求解时间。面对结构未知的新问题，或需要在工业软件中实时响应的任务，系统性能仍取决于可用的底层求解器。

## 研究团队

Yuan-Solver 由[中国科学院软件研究所](https://www.iscas.ac.cn/)约束求解与决策智能研究中心与[晞德求索](https://www.seedmath.com/)联合研发。

软件所团队成员按署名顺序为孙一文、初一、周家豪、蔡少伟（团队负责人）。

[sat24]: https://satcompetition.github.io/2024/results.html
[sat25]: https://satcompetition.github.io/2025/satcomp25slides.pdf#page=19
[sat26]: https://satcompetition.github.io/2026/downloads/satcomp26slides.pdf#page=18
[pb24]: https://www.cril.univ-artois.fr/PB24/results/ranking.php?idev=108
[pb25]: https://www.cril.univ-artois.fr/PB25/results/ranking.php?idev=115&wcLimit=3605
[pb26lin]: https://www.cril.univ-artois.fr/PB26/results/solver.php?idev=123&idsolver=3595
[pb26]: https://www.cril.univ-artois.fr/PB26/results/ranking.php?idev=123&par2=1
[miplib]: https://miplib.zib.de/download.html
[milp]: https://plato.asu.edu/ftp/milp.html
[milp-results]: https://plato.asu.edu/ftp/milp_tables/12threads.res
[case]: https://miplib.zib.de/instance_details_supportcase22.html
