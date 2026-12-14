# analysis —— 从 `BODYDATA.DAT` 走到 BIG6 三字节的分析链路

这个目录记录"三个字节到底藏在哪一层"的可复现分析，以及一个可以直接跑的定位脚本。
整条链路是：

```
BODYDATA.DAT
 └─ UFU 容器（magic 89 55 46 55 0D 0A 1A 0A）
     └─ FDAT：512 B AES-128-ECB 头 + AES-256-CBC 正文 + 272 B 尾部（IV + RSA 签名）
         └─ 解密 → 1024 B 分帧（u16 校验和 + u16 长度|0x8000 + ≤1020 B 载荷）
             └─ 拼出 payload.bin（754,521,088 B，开头是 UDTRFIRM 头）
                 └─ @0x132200 起是 tar（169 个成员）
                     └─ 0700_part_image/dev/nflasha15（378,580,992 B，ext2，块 1024）
                         └─ /lib/appFw.so（98,212,632 B）
                             └─ 0x3F92F7C / 0x3F92F7D / 0x3F92F81  ← BIG6 三字节
```

## 关键常数（自己核对时可以直接对）

| 项 | 值 |
|---|---|
| AES-ECB 头密钥 | `E3B0C44298FC1C149AFBF4C8996FB924`（16 B，只用于 FDAT 前 512 B） |
| AES-CBC 正文密钥 | `434589432D319010F1132727353286CE4D7EDE8B9C4F7217A0E0226E0F0EDC69`（32 B） |
| IV | 尾部 272 B 的前 16 B；本包为 `9AF40A516AE32B6819DF5DA790E08C03` |
| 分帧 | 1024 B/条，载荷 1020 B；校验和 = 该条 512 个 `u16` 中第 1–511 个之和的低 16 位 |
| tar 起点 | payload 内 `0x132200` |
| nflasha15 大小 | 378,580,992 B（`0x1690B000`） |
| ext2 布局 | 块 1024、inode 128 B、`inodes_per_group=2016`、`first_data_block=1`、无 extent |
| appFw.so | inode 34478、size 98,212,632、95,911 块（物理块不连续） |
| 三字节 | 文件内 `0x3F92F7C / 0x3F92F7D / 0x3F92F81` → 镜像内 `0x1193977C / 0x1193977D / 0x11939781` |

## 脚本

### `locate_in_image.py`

在 `nflasha15` 镜像里按 inode 走 ext2（直接块 + 一/二/三级间接块），把 `/lib/appFw.so`
整份重算 SHA-256，并打印"文件偏移 → 镜像偏移"的映射与第 19 行矩阵：

```powershell
python tools\big6\analysis\locate_in_image.py --image nflasha15.img
```

实测输出（官方 6.02 镜像）：

```
ext2      : bs=1024 inodes=92736 inode_size=128 first_data=1
file      : /lib/appFw.so inode=34478 size=98212632 blocks=95911
sha256    : e7565081...dca2  (官方未改动)
0x03F92F7C -> img 0x1193977C  cur=00
0x03F92F7D -> img 0x1193977D  cur=00
0x03F92F81 -> img 0x11939781  cur=00
state     : STOCK (BIG6 未开)
record    : img 0x11939668  id=8a 05 00 00
  row19   : 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

加 `--patch-out nflasha15_big6.img` 会写一份打过三字节的副本（原图不动），并复算
`appFw.so` 哈希，期望是 `3724002…1edea`。

### 怎么先得到 `nflasha15.img`

偷懒可以直接用现成工具；或者按上面的链路自己写：

1. 读 `BODYDATA.DAT`，取 `FDAT` 段，解密（ECB 512 B + CBC 其余）；
2. 去掉每条 1024 B 的 4 B 帧头，拼成 payload；
3. 跳过 `UDTRFIRM` 头，从 `0x132200` 解析 tar，取 `0700_part_image/dev/nflasha15` 的数据区。

封装方向（改完再写回去）用 `tools/big6/firmware/build_big6_pkg.py`，它把上面
全部步骤 + 所有校验重算都实现了。

## 注意

- 这里只做**离线分析**：不连相机、不写相机。
- 分析产物（`*.img`、`payload.bin`、`*.DAT`）都很大，且是索尼的代码，**不要提交进仓库**。
- 坐标与结论的来源与许可见仓库根目录 [`NOTICE-BIG6.md`](../../../NOTICE-BIG6.md)。
