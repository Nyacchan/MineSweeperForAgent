# 扫雷，但是能工智人特供版本
> 闲来无事写了两个多月的小玩意
带有HTTP接口。人可以玩，Agent也可以玩

## 这是什么
这***就是***个扫雷

## 功能

- tkinter GUI，同原版扫雷操作一致
- 玩法同原版扫雷一致
- 难度可调
- 纯Python，无三方依赖（后期考虑用C编译成可执行文件，摆脱py环境依赖）
- **带HTTP接口，Agent可调用**

##  运行

环境要求：Python 3.8+，带tkinter

没了

### 如何启动
真人：用py运行  
Agent：将py文件发给Agent，提示词写：这是一个扫雷游戏，请你思考应该怎样逐步扫除每一个雷，禁止写脚本等作弊手段。

### 启动参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `-d`, `--difficulty` | `easy` | 难度：`easy` / `medium` / `hard` / `insane` |
| `--host` | `127.0.0.1` | HTTP 监听地址 |
| `--port` | `8765` | HTTP 监听端口 |
| `--no-server` | 关 | 只开图形界面，不开 HTTP 接口 |

### 难度

| 难度 | 行 × 列 | 雷数 |
| --- | --- | --- |
| easy | 9 × 9 | 10 |
| medium | 16 × 16 | 40 |
| hard | 16 × 30 | 99 |
| insane | 20 × 40 | 200 |

## HTTP 接口

默认地址 `http://127.0.0.1:8765`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/state` | 获取当前棋盘 |
| GET | `/` 或 `/help` | 查看接口说明 |
| POST | `/action` | 执行一个动作 |
| POST | `/reset` | 重开，可带 `{"difficulty": "medium"}` |

### 动作

```json
{"type": "reveal", "r": 0, "c": 0}
{"type": "flag", "r": 0, "c": 0}
```

`r` 是行、`c` 是列，都从 0 开始。`flag` 是切换：没插旗就插旗，已插旗就取消。动作类型还有 `unflag`，效果和 `flag` 一样。

`/action` 返回：

```json
{"state": {}, "reward": 1.0, "done": false}
```

### 棋盘格式

`state.grid` 是字符串二维数组：

| 字符 | 含义 |
| --- | --- |
| `#` | 未翻开 |
| `F` | 已插旗 |
| `_` | 已翻开的空格 |
| `1`–`8` | 已翻开的数字 |
| `M` | 地雷 |

`state` 还包含 `rows`、`cols`、`mines`、`state`（`ready` / `playing` / `won` / `lost`）、`flags_left`、`revealed`、`safe_total`。

### 示例

```bash
curl http://127.0.0.1:8765/state
curl -X POST http://127.0.0.1:8765/action \
  -H "Content-Type: application/json" \
  -d '{"type":"reveal","r":0,"c":0}'
curl -X POST http://127.0.0.1:8765/reset \
  -H "Content-Type: application/json" \
  -d '{"difficulty":"hard"}'
```

## 项目结构

```
minesweeper_LLM_SpecialSupplyEdit.py   主程序（游戏逻辑 + 界面 + HTTP 接口）
```

## 测试记录

>以下为LLM的测试记录，总结：insane全军覆没，惨不忍睹
- DS Flash 1214 max
- Doubao 2.2
- Claude fable5.5 mid
- GPT6.3 Astra Ultra
- GLM 5.3 max
- Qwen 3.8max max

## 许可证

[MITNC-1.1](LICENSE)。
除排除方外，商用、fork、转售自由，具体以 LICENSE 原文为准。

> A/不干人事，故用了这个协议，本来协议我都不打算写的，反正这玩意就是写着玩。

## 作者

能工智人。文件头注明本程序基于公开例程改写。