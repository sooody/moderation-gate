# Portal 提交说明 — ModerationGate（Intelligent Contracts）

## 名称
ModerationGate — 规则钉在链上的社区内容审核合约

## 这是什么
一个可复用的 Intelligent Contract，专门回答社区里最常吵的那件事：
这个页面到底有没有违反这份规则。
开案时把内容链接和规则原文一起写进合约，规则就此钉死；
任何人都能触发审核，GenLayer 验证者自己抓取页面，
按钉住的规则判断，给出 `ALLOW` / `FLAG` / `REMOVE` 三种判定之一，
结果和案例一起存下来，别的合约和前端可以直接读 `get_verdict(case_id)` 使用。

## 解决什么问题
内容被删、奖励被扣的时候，作者和管理员各说各话，
外面的人看不到当时用的哪版规则，也没法复核。
单个管理员或单个服务器说了算，本质还是信任问题。
ModerationGate 把判定本身变成共识结果，而且规则原文、内容链接、判定都在链上，
事后谁都能查。`FLAG` 给灰区内容留了出口：
先冻结、交人工，而不是在没把握时自动放行或没收。

## 为什么需要 GenLayer
核心就是非确定性部分：验证者实时抓网页（`gl.nondet.web.render`）
加 LLM 按规则判断（`gl.nondet.exec_prompt`），
再用等价原则收敛。设计上只让非确定性块输出一个判定词，
严格相等共识（`gl.eq_principle.strict_eq`）才能收敛。
没有 GenLayer，这个组件就退回成一个可信的审核服务器。

和我之前交的 ClaimOracle 区别很明确：
那个是通用事实核查（说法对不对），这个只做内容对规则的合规判定，
输入是内容链接加规则原文，输出是审核动作，面向社区、论坛和奖励发放场景。

## 接口
- `open_case(content_url, policy, note) -> case_id`
- `moderate_case(case_id) -> "ALLOW" | "FLAG" | "REMOVE"`
- 读方法：`get_case(id)`、`get_verdict(id)`、`list_cases()`、`stats()`

完整说明和接入方式在仓库 README 里。

## 线上部署与实测（GenLayer Studio 测试网）
- 合约：`0xd2772d216fd8A1357369977ef7ca43397f37475C`
- 浏览器：https://explorer-studio.genlayer.com/address/0xd2772d216fd8A1357369977ef7ca43397f37475C
- 部署交易：`0x06d24565c70c00121a5d6ffc31b67410025621550b46239afd9dbbc688598853`
- 案例 1（example.com，同一份规则下判 `ALLOW`）：
  开案 `0x873316497380b269a542a6cb44b493e9878fc74e683e04ec14a6e867d474a668`，
  审核 `0x59ca725916c3804b3df3dba1893f727d4057111957315fbd688b6b33bcd7ee99`
- 案例 2（维基百科 Gambling 词条，主题明确的测试夹具，判 `REMOVE`）：
  开案 `0xc6d0c3ce9f4f735cc537674ea7cb9a606cc525c90ca8f9f6a98d48680629f795`，
  审核 `0x30d04f5a86d51d1aae96fb59248196a8d8f2d2760c3eb2539849ec7cfdd97070`
- 实测后回读：`stats() = {cases_opened: 2, cases_decided: 2}`
  （见仓库 `deployment.json`）

## 怎么复用
直接部署 `contracts/moderation_gate.py`，或者接上面这个测试网部署。
社区把规则写清允许、移除、标记三档，开案后触发审核，
奖励合约按判定分支：`ALLOW` 放行，`REMOVE` 拦截，`FLAG` 冻结等人工。
`scripts/deploy_and_verify.py` 可以一键复现部署和两个实测案例。

## 建议仓库（待用户创建后推送）
- 仓库名建议：`moderation-gate`
- 描述建议："On-chain content moderation for GenLayer: pinned community
  policy, validator consensus verdicts (ALLOW / FLAG / REMOVE) that other
  contracts can read."
- Topics：`genlayer`、`intelligent-contracts`、`moderation`、`llm-consensus`

## 后续
申诉复审轮次、多社区规则模板、keeper 奖励、Bradbury 部署。
