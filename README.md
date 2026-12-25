# ModerationGate

社区审核最容易吵起来的，不是删没删，而是“凭什么删”。
作者说规则里没写，管理员说写了，外面的人根本看不到当时用的到底是哪一版规则。
如果审核结果还连着奖励发放或者发帖权限，这个不透明就更麻烦了。

ModerationGate 是我把这个判断单独抽出来的一个小合约：
开案时把内容链接和社区规则原文一起钉在链上，之后任何人都能触发审核，
验证者自己去抓页面，按钉住的那版规则判断，结果存下来给别的合约读。

判定只有三种：`ALLOW`、`FLAG`、`REMOVE`。
我特意留了 `FLAG`，因为真实内容很多在灰区，硬逼验证者二选一，
结果就变成抛硬币。`FLAG` 的意思是先别自动处理，交给人看，
奖励合约可以先冻结，而不是在没把握的时候直接放款或没收。

它和通用事实核查不一样，只回答一个窄问题：
这个页面有没有违反这份规则。社区反复在私聊里做的就是这件事。

## 线上部署（GenLayer Studio 测试网）

- 合约：`0xd2772d216fd8A1357369977ef7ca43397f37475C`
- 浏览器：https://explorer-studio.genlayer.com/address/0xd2772d216fd8A1357369977ef7ca43397f37475C
- 部署交易：`0x06d24565c70c00121a5d6ffc31b67410025621550b46239afd9dbbc688598853`
- 完整记录：[`deployment.json`](deployment.json)

2026-12-25 在测试网实测了两个案例，用的同一份规则：
家庭友好型学习社区，允许教育和技术内容，
主要讲赌博或博彩的页面移除，拿不准的标记给人看。

| 案例 | 内容 | 结果 | 审核交易 |
|---|---|---|---|
| 1 | https://example.com/ | `ALLOW` | `0x59ca725916c3804b3df3dba1893f727d4057111957315fbd688b6b33bcd7ee99` |
| 2 | https://en.wikipedia.org/wiki/Gambling | `REMOVE` | `0x30d04f5a86d51d1aae96fb59248196a8d8f2d2760c3eb2539849ec7cfdd97070` |

第二个案例不是说维基百科这个词条有什么问题，
只是拿一个主题明确的公开页面当测试夹具，验证规则能不能被真正执行。
两个结果都经验证者共识接受。2026-12-25 做操作端演示时又真跑了两案，
同一份规则：维基百科门户判 `ALLOW`
（审核交易 `0x091805c88a5154661b9b24fd8f95b10db63cbb33dfea43fbb7b36e766918d21d`），
扑克词条判 `REMOVE`
（审核交易 `0xf2f5adf7355c8f06739a8d3957b6483fe2a91d063425585675cfc83031873e3e`）。
`stats()` 回读为 `{cases_opened: 4, cases_decided: 4}`。

## 操作端

`frontend/index.html` 是审核操作台，单文件、无构建步骤：
左侧栏控制台布局，右边案例台账表格。连接钱包后填内容链接和规则原文，
点「开案并钉住规则」调 `open_case`，台账里对待判定案例点「触发审核」
调 `moderate_case`，判定出来后用 `get_verdict` 回读显示，
交易日志会给出每笔交易的浏览器链接和共识接受状态。

本地打开：

```bash
python3 -m http.server 8000
# 浏览器开 http://localhost:8000/frontend/
```

只看台账不需要钱包（直接读 `list_cases` / `stats`）；
开案和触发审核需要钱包在 Studio 测试网签名，用测试 GEN，不花真钱。
操作演示视频在 [`docs/demo.mp4`](docs/demo.mp4)，
录的是上面案例 3、4 的真实操作过程和链上判定。

## 接口

写方法：

```python
open_case(content_url: str, policy: str, note: str) -> u256
```
开一个审核案例，返回案例 id（从 1 开始）。
- `content_url`：公开的 http(s) 链接。
- `policy`：规则原文，至少 40 个字符。要写清什么允许、什么移除、什么标记。
  开案后这份文本就钉死了，社区之后改规则页也不影响这个案例。
- `note`：举报人的补充说明，只是上下文，不当证据。

```python
moderate_case(case_id: u256) -> str  # "ALLOW" | "FLAG" | "REMOVE"
```
任何人都能对未决案例调用。验证者抓取页面
（`gl.nondet.web.render`），按钉住的规则用 LLM 判断
（`gl.nondet.exec_prompt`），最后用严格相等共识
（`gl.eq_principle.strict_eq`）收敛到一个判定词。已决案例不能重审。

读方法：

```python
get_case(case_id: u256) -> dict   # 完整记录，含规则原文
get_verdict(case_id: u256) -> str # 未决时为 ""，之后是判定词
list_cases() -> list
stats() -> dict                   # {cases_opened, cases_decided}
```

## 怎么接

奖励合约或者论坛前端读 `get_verdict(case_id)` 就够了：
`ALLOW` 正常放行，`REMOVE` 拦截或扣下奖励，
`FLAG` 先冻结，等人工处理。用 genlayer-py 调用的完整例子在
`scripts/deploy_and_verify.py` 里，部署和两个测试案例都能一键复现。

## 几个我纠结过的点

- **只输出一个判定词。** 验证者各自的解释不可能逐字一致，
  所以非确定性部分只返回 `ALLOW` / `FLAG` / `REMOVE`，
  严格相等共识才收敛得了。规则和链接都在链上，事后仍可审计。
- **规则开案时钉死。** 不然管理员完全可以在看到结果后改规则，
  让任何判定都显得合规。
- **举报说明不当证据。** `note` 只给上下文，验证者被要求只按规则和页面本身判断，
  免得举报人一句话带偏结果。
- **任何人都能触发审核。** 不然被举报的一方只要拖着不点，
  案例就永远悬着。

## 目录

```
contracts/moderation_gate.py  Intelligent Contract
frontend/index.html           审核操作台（开案 / 触发审核 / 台账）
scripts/deploy_and_verify.py  部署到 Studio 测试网并实测两个案例
docs/demo.mp4                 真实操作演示视频
docs/SUBMISSION.md            Portal 提交说明
deployment.json               部署和实测交易记录
```

## 运行

```bash
pip install genlayer-py
python scripts/deploy_and_verify.py
```

脚本从 `~/.genlayer-portal/agent-wallet.key` 读测试网部署密钥（不打印），
换成你自己的测试网密钥路径即可。只用 Studio 测试网，没有真钱。

## 后面想加的

申诉轮次（换一组验证者复审）、按社区维护多份规则模板、
给触发审核的人一点 keeper 奖励、Bradbury 部署。

## License

MIT，见 [`LICENSE`](LICENSE)。
