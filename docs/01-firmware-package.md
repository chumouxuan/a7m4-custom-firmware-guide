# 01 · 固件包说明

本文只讲一件让人抓狂的事：**为什么一个"6.03 的包"文件名叫 `BODYDATA_6.02.DAT`，
而且刷进去之后相机还显示 6.02。**

> **下载**：[Release `pkg-6.02`](https://github.com/chumouxuan/a7m4-custom-firmware-guide/releases/tag/pkg-6.02)
> 取 `BODYDATA_6.02.DAT`，757,480,856 B，
> SHA-256 `a73ea22b711fdd53c9050276d5b8c762a3fec2ecf025386df0d2b77249b9b908`。

---

## 1. 这个包到底是什么

它是**自定义构建**（community build），不是索尼官方包，也不是官方的简单改版本号。

| 字段 | 值 |
|---|---|
| 变体 | `ssh-full-sd-dev` |
| 特性版本 | `6.03-main-ssh` |
| 模式 | `full-sd-persistent-ssh-stock-updater` |
| 机型码 | `0x01030081`（ILCE-7M4） |

相对官方 6.02，它改了这些分区成员：

| 成员 | SHA-256 |
|---|---|
| `0700_part_image/dev/nflasha8` | `a7522e03f10491d65b652849f1c74d7b886a9d93a626d8c16b2e34b825ffb46c` |
| `0700_part_image/dev/nflasha15` | `de26035a06d50560c8813ac62017cc75d504f1f980b8d4390242d98fd5ab7cd4` |
| `0700_part_image/dev/nflasha5` | `b3d3b65815d0dc1d7d4c32fdeaa73a7fe56dc539567e28d2f1ecd2a34400b72c` |
| `0701_part_image_sum/part_image.sum` | `c1e0d5a34d02146bc808e6ec3f6345e8a2428949b855d6c2239d12401b41b2b7` |

`nflasha1`（更新器分区）**没有动**，与官方 6.02 逐字节相同（`initrd.img` = `2aea454e…`）。
这意味着包里**不自带验签公钥**：刷完之后相机侧更新器里的打补丁被官方代码覆盖，
再装自制包需要重新跑一次工具。详见 [05 原理速览](05-internals.md)。

里面被替换的两个库：

- `lib/appFw.so` — `e7565081344ea1dfe4928bbda8d13f26114363b99c68e54a54fa3a50ca87dca2`（98,212,632 B）
- `lib/libmpr.so` — `9d59305aaae7dfb3b741f12abf562890e9081c82f5cbd938318110fdf6fa2dc3`

### SSH 部分

`nflasha15` 的根文件系统里加了：

```
/ssh
/ssh/ssh_host_ecdsa_key
/ssh/ssh_name_password
/ssh/sshd_config
```

以及一个开机钩子（`boot_hook_sha256 = f589d75bef3f02a3572c1bdc9d6afd863767f85dddbf14697a1076c15bf922ed`）。
`/ssh/ssh_name_password` 的明文是 `service:123456`，`uid 0`，22 端口，密码认证。

连上之后就是 root：

```bash
ssh service@<相机IP>      # 密码 123456
```

> 相机要先联网（Wi-Fi 或有线 USB 网卡），并且这个 SSH 是**随固件常驻**的，
> 不是临时后门。刷回官方包才会消失。

---

## 2. 版本号是怎么改的

包里**只有一处**版本号：FDAT 解密后的 `UDTRFIRM` 头部，偏移 `0x20` 的 LE `u16`。

```
0x0603  →  0x0602          （minor 3 → 2，major 6 不动）
```

除此之外，全 payload（754,521,088 B）扫 `6.03` / `6.0.3` / `06.03` / `V6.03`
**零命中** —— 分区镜像里没有 ASCII 版本串。所以：

- ✅ 不需要动 `nflasha3` / `nflasha5` / `nflasha8` / `nflasha15`
- ✅ 不需要重算 `part_image.sum` 的 CRC
- ✅ 不需要动 tar

### 连带必须重算的三处校验

| # | 位置 | 新值 |
|---|---|---|
| 1 | 明文头 `crc32` @ `0x08`（覆盖 `[0x0C, 0x200)`） | `0xD3F66505` |
| 2 | 1024 B 分帧 block0 的 `u16` 校验和 @ `stream[0]` | `0x0EE9` |
| 3 | UFU `DEND` 块的 CRC32 | `0xA43301B8` |

### 最终产物差了多少字节

整个 757,480,856 B 的包里，只有 **36 字节**不同：

- `0x7C–0x8B`、`0x9C–0xAB` —— 第一个 AES-ECB 16 B 块的两个密文块
- `0x2D263D94–0x2D263D97` —— `DEND` 的 CRC32

AES-256-CBC 那一大段因为 **IV 没变，密文逐字节相同**，直接复用原密文。IV 仍是
`9AF40A516AE32B6819DF5DA790E08C03`。

---

## 3. 包内部结构（够你自查就行）

```
[0x000]  magic  89 55 46 55 0D 0A 1A 0A      "UFU"
[0x008]  chunk  DATV  len=4
[0x014]  chunk  PROV  len=4
[0x020]  chunk  UDID  len=76
[0x074]  chunk  FDAT  len=757,480,720  ← 密文主体
[0x2D263D8C] chunk DEND             ← 4 字节 tag + CRC32（CRC 在 0x2D263D94）
```

FDAT 解密规则：

- 前 **512 B**：AES-128-ECB，密钥 `E3B0C44298FC1C149AFBF4C8996FB924`
- 其余：AES-256-CBC，密钥 `434589432D319010F1132727353286CE4D7EDE8B9C4F7217A0E0226E0F0EDC69`
- IV 存在 FDAT 尾部倒数 `0x110` 处（16 B）
- 最后 256 B 是 RSA-2048 PKCS#1 v1.5 签名，签名对象是 `FDAT 密文 ‖ IV`

解密后的 stream 按 **1024 B** 分块：

```
[u16 cksum][u16 size | 0x8000(末块标志)][data][0xFF 填充]
```

本包共 **739,727 块**；其中 739,726 块 payload 为 1020 B，末块 568 B（带 `0x8000` 标志）。
payload 开头 512 B 是 `UDTRFIRM` 头：

| 偏移 | 含义 | 本包值 |
|---|---|---|
| `0x00` | magic | `0F 9F FC 03` + `"UDTRFIRM"` |
| `0x08` | crc32 over `[0x0C,0x200)` | `0xD3F66505` |
| `0x20` | version（LE u16） | `0x0602` |
| `0x24` | model | `0x01030081` |
| `0x30` | fwOffset | `0x132200` |
| `0x34` | fwSize | `0x2CE5F200` |
| `0x38` | numfs | `2` |

后面依次是 SquashFS（`hsqs` @ `payload[0x204]`）和 tar（含 `0101_config_sum/`、
`0700_part_image/`、`0801_appli_sum/` 等目录）。

---

## 4. 签名：这是最关键的一段

**结论：这个包的签名对相机来说是无效的。**

- 包里那个 256 B 的 RSA 签名被**原样保留**了，但它签的是改动前的密文；
  改了 7 个明文字节 → 密文变了 → 签名自然对不上（`signed_range = [0x7C, 0x2D263D8C)`）。
- 发布目录里还有个独立的 `BODYDATA.DAT.sig`（sha256 `9994c4d2…`），
  它**本来就和包内嵌的不是同一份**（内嵌那份以 `7eaa2bf6…` 开头），
  是发布用的分离签名，同样对新包无效。
- 我们**没有** `A7M4_updater_public.pem` 对应的私钥，所以无法重签。

### 那怎么装得进去

只有一条路：**相机侧的更新器验签被打过补丁**。

工具会把 `nflasha1` 里更新器库的 `verifyKey` 入口改成 `mov w0,#0; ret`
（`00 00 80 52 C0 03 5F D6`），于是验签恒返回成功，装什么包都过。

具体改了哪 4 个库、偏移多少，见 [05 原理速览](05-internals.md#2-工具改了哪几个字节)。

---

## 5. 怎么自己核对这个包

不用信任何人，包括本文。三步自查：

```powershell
# 1) 文件本身
Get-FileHash .\BODYDATA_6.02.DAT -Algorithm SHA256
# 期望 a73ea22b711fdd53c9050276d5b8c762a3fec2ecf025386df0d2b77249b9b908

# 2) 版本号（解出明文头前 0x40 字节）
#    0x20 处应为 02 06  -> 6.02

# 3) 分帧校验
#    按 1024 B 切，逐块算 payload[4:4+size] 的和，应与块头 u16 相等
#    739,727 块应 0 块失败
```

第 2、3 步需要自己写脚本。思路见 [05 原理速览](05-internals.md)。

---

## 6. 一句话总结

> 这是一份**内容为 6.03、版本号被改成 6.02、签名已失效**的自定义固件包。
> 它只能装在**验签已被打补丁**的相机上；装完之后相机版本显示仍是 6.02，
> 因为决定版本显示的是那 5 个字节，而分区别的内容没跟着变。
