# Stocl · A 股研究工作台

Stocl 是一个可在本机或云端运行的 A 股和 ETF 行情研究网页。全部 A 股列表覆盖沪、深、北交易所，提供沪市、深市主板、创业板和北交所筛选。总览展示上证指数、深证成指和创业板指。场内 ETF 有独立列表，也可用全局搜索按名称或代码查找。打开详情就能查看分时、日线、规则评分和价位计划。

## 启动

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

打开 [本机工作台](http://127.0.0.1:8765)。再次启动时只需最后一条命令。保持进程运行即可后台记录提醒，浏览器通知需要在自选页开启。

## 在线运行

### GitHub Codespaces

在 GitHub 仓库中打开「Code → Codespaces」，创建主分支的 Codespace。初始化完成后，在「Ports」面板打开 `8765` 端口的地址，保持端口可见性为 **Private**。GitHub 会用账号验证访问。服务日志位于 `.stocl/codespaces.log`。

Codespace 休眠后，网页和行情监控会暂停。重新启动同一个 Codespace 可继续使用，其 SQLite 数据保存在工作区的 `.stocl/`。删除 Codespace 会删除该实例的数据。[Codespaces 的运行与停止](https://docs.github.com/en/codespaces/developing-in-a-codespace/stopping-and-starting-a-codespace)

### 公开行情网页

在 Codespaces 终端执行 `bash .devcontainer/start-public.sh`。在「Ports」面板转发 **8766**，将这个端口的可见性设为 **Public**，然后分享它的 HTTPS 地址。访客无需 GitHub 账号即可查看行情、图表和规则分析。自选、提醒、复盘及 AI 设置继续使用 **8765** 的私有入口。

Codespace 重启后，重新执行启动命令，并将 8766 的可见性设为 Public。 [Codespaces 转发端口](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace)

### Docker 托管

使用仓库根目录的 `Dockerfile`，部署单实例 Web 服务，开启 HTTPS 和 WebSocket 转发。配置以下环境变量：

| 变量 | 用途 |
| --- | --- |
| `STOCL_PUBLIC_ORIGIN` | 网站的 HTTPS 地址，例如 `https://stocl.example.com`。Render 也可使用平台设置的 `RENDER_EXTERNAL_URL`。 |
| `STOCL_ACCESS_PASSWORD` | 至少 16 个字符的访问密码，保存在托管平台的密钥设置中。 |
| `STOCL_DATA_DIR` | 持久卷内的绝对路径，例如 `/var/data/stocl`。该目录包含 SQLite 数据和加密密钥。 |
| `PORT` | 托管平台提供的监听端口，镜像默认使用 `10000`。 |

健康检查路径为 `/healthz`。在没有持久卷的环境中，重新部署可能清空自选、提醒及已保存的 API Key。线上实例首次启动使用自己的数据库，可在页面设置中填写 AI API Key。

## 接入在线 AI

打开「设置 → AI 分析」，选择 OpenAI、Gemini、DeepSeek 或通义千问（Qwen）。选择建议模型或输入自己有权限使用的模型 ID。Qwen 还可选中国大陆（北京）或国际版（新加坡）。

填写 API Key 后可直接测试，再点保存。测试向所选服务发出一条简短请求，可能使用少量额度。保存后在个股详情请求 AI 解读，会把该股的最新报价、规则结果和最近日线发送到所选厂商，用于生成短期情景说明。模型权限和额度取决于厂商 API 账号。

API Key 由后端加密后写入实例数据库，浏览器只能读取配置状态。设置页可以清除该厂商的 Key。运行数据和实例生成的加密密钥默认存放在工作区的 `.stocl/`，该目录已加入 Git 忽略列表。

## 行情与复盘

- 全市场列表使用批量行情，盘中定时刷新。个股详情通过本机 WebSocket 接收行情，断开时改用 HTTP 轮询。行情源提供的交易时间与本地抓取时间含义独立。休市时保留并标注最近交易日，过时报价不会触发价格预警。
- ETF 支持报价、分时、日线、自选和到价提醒。ETF 计价和价位线精确到 0.001 元。 [上交所 ETF 问答](https://star.sse.com.cn/assortment/fund/etf/question/) · [深交所交易规则](https://docs.static.szse.cn/www/lawrules/rule/trade/W020260424690713155663.pdf)
- 当日分时使用已获得的分钟报价。日线分析和凯利估算按已完成交易日更新，盘中报价与日线分析分别显示。尚未取得足够日线的股票会显示待评估。
- 规则分由趋势、动量、波动与成交量组成。复盘按次日开盘模拟成交，目标持有五个交易日，计入约定的模拟交易成本。后台研究和历史回放采用有界样本，复盘页标明标的范围及撮合假设。
- 入场信号首次生成时会保存信号日期、时间、规则版本和依据。在下一交易日开盘前记录的真实行情信号进入前瞻记录，随新日线到齐更新模拟成交结果。
- 行情读取依赖外部接口的网络与可用性。对外展示前应核对数据授权与产品适用的业务要求。
- 云端实例会保留最近一次完整的 A 股和 ETF 列表。行情源暂时不可用时，以缓存列表维持搜索和浏览，并标注行情时间和过期状态。个股详情仍独立请求最新报价。

## 价位观察与凯利仓位

个股详情使用最近最多 60 根完整日线，从已确认的上升波段计算 38.2%、50% 和 61.8% 回撤位。符合条件时，图表显示现价附近的回调观察线、上方目标和下方失效线。图下显示波段起止日期、理论收益风险比和计算口径。失效或行情不足时显示原因。 [斐波那契回撤](https://www.tradingview.com/support/solutions/43000518158-fibonacci-retracement-drawing-tool/)

凯利仓位用同股的日线入场规则回放估算。样本从最近最多 500 个市场交易日取已完成、互不重叠的交易，并计入双边模拟成本。估算使用历史胜率和平均净盈亏，至少需要 20 笔非持平交易。通过样本检查后取四分之一凯利，最高为资金的 5%。这是工作台的默认参数。价位观察线的入场与退出条件需要单独回测。 [Kelly 原始论文](https://onlinelibrary.wiley.com/doi/10.1002/j.1538-7305.1956.tb03809.x)

运行验证

```sh
.venv/bin/python -m unittest discover -v
```
