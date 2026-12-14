# NOTICE —— BIG6 相关内容的出处与许可

本仓库的 `docs/08-big6.md`、`tools/big6/` 涉及 Sony ILCE-7M4 的 **Big 6 Home Screen**
（Big 6 主画面）解锁。这部分内容建立在他人的公开逆向工作之上，条款如下。

## Arcane Lantern · `a7iv-open-gate-test`

- 项目：https://github.com/ArcaneLantern
- 贡献：**Big 6 功能的最初发现、三条补丁坐标（`0x3F92F7C / 0x3F92F7D / 0x3F92F81`）、
  `big6_v1` 设计文档、以及 USB kit 的实机验证。**
- 许可：**GPL-3.0-only**，并附 LICENSE 中的 Section 7 附加条款（见其 NOTICE 文件）。
- 本仓库的处理方式：
  - 我们**没有复制**其代码文件（`open_gate_apply.py`、`one_session.py`、`ct6_level1_run.py`、
    `libJit_*.so` 等均未收录）；
  - 坐标与结论以事实形式引用，均标注来源；
  - `tools/big6/patch/big6_v1.json` 是本仓库按同一组坐标重写的机器可读描述，
    不是其原文件的拷贝；
  - `tools/big6/usb/` 里的脚本是本仓库自写的 **Windows 封装**，运行时调用你自行下载的
    kit，不包含 kit 的任何代码。

依据其 AGENTS.md 的要求：阅读、引用、改写或移植该项目的内容时应保留
LICENSE / NOTICE / 版权头，并在源码、README 和程序的版权信息中署名 **Arcane Lantern**
（附链接）。本仓库照此署名；若你再次分发基于本仓库的衍生作品，请保留本声明与其中链接。

> 如果你希望删除对本项目的引用，请先阅读上面链接仓库里的 NOTICE —— 其中的条款
> 要求保留署名，不能"脱名"后再分发。

## xcsilent · `a7iv-video-extensions`

- 项目：https://github.com/xcsilent/a7iv-video-extensions
- 贡献：字节补丁方法论（`patch/*.json` + `apply.py`）、6.03 视频扩展功能、`appFw.so` 坐标核对思路。
- 许可：Apache-2.0。

## Erlla · `sony-a7m4-custom-firmware`

- 项目：https://github.com/Erlla/sony-a7m4-custom-firmware
- 贡献：免签名安装、更新器与分区结构、SSH / shell 访问的整体逆向。
- 许可：GPL-3.0（另有 `LICENSE-MIT-LEGACY`）。

## 本仓库自写部分

- `docs/08-big6.md`：CC BY-NC-SA 4.0（与其它文档一致）。
- `tools/big6/**`：MIT（与 README 中的代码约定一致）。
- 上述许可**仅覆盖本仓库自写内容**；引用的第三方结论仍归原作者，按其许可使用。
- 任何索尼固件、`BODYDATA.DAT`、驱动 INF/CAT、kit 二进制都**不在**本仓库许可范围内，
  也不随本仓库分发。
