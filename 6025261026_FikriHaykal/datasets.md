# Datasets

## Overview

The cover objects in this study are Telegram animated stickers, distributed as TGS files: gzip-compressed Lottie JSON documents of 512 × 512 pixels and at most 64 KB. No public benchmark of such stickers exists for data hiding, so the covers were collected directly from Telegram. On 5 November 2026 we downloaded seven public sticker sets through the Telegram Bot API (`getStickerSet`, then `getFile`), byte for byte as Telegram serves them. Only animated stickers were kept, and every file was checked to decompress and parse as valid Lottie JSON. This gave a pool of 464 stickers.

## Sticker sets

| Set | Link | Files | Description |
|---|---|---|---|
| UtyaDuck | <https://t.me/addstickers/UtyaDuck> | 40 | Telegram's official "Duck" pack |
| HotCherry | <https://t.me/addstickers/HotCherry> | 34 | Telegram's official "Hot Cherry" pack |
| MrCat | <https://t.me/addstickers/MrCat> | 26 | The "Cathbert" pack |
| TheVirus | <https://t.me/addstickers/TheVirus> | 30 | The "The Virus" pack |
| AnimatedStickers | <https://t.me/addstickers/AnimatedStickers> | 13 | "Animated Pack", author unknown |
| AnimatedEmojies | <https://t.me/addstickers/AnimatedEmojies> | 200 | The animations Telegram plays when a single emoji is sent; the first 200 of 599 |
| EmojiAnimations | <https://t.me/addstickers/EmojiAnimations> | 121 | The full-screen effects played when an animated emoji is tapped |

The four character packs (UtyaDuck, HotCherry, MrCat, TheVirus) are the most uniform, with one character per sticker and similar file sizes. AnimatedEmojies contributes simpler shapes with fewer layers. EmojiAnimations are mostly transparent particle effects whose files sit close to the 64 KB limit, which leaves almost no room for a payload. TheVirus and AnimatedStickers mix 30 and 60 fps.

## Cover set used in the experiments

Not every sticker can hold a payload. The method needs at least 128 slots that can be expanded at threshold 1 just to store its header, and only 251 of the 464 stickers meet that. We therefore selected a fixed set of 50 covers, so that every configuration in the experiment runs on the same stickers and no run loses covers to capacity failures. A sticker was kept only if:

1. it passes Telegram's sticker validation and has at least 128 expandable header slots under both embedding profiles;
2. its DE capacity at threshold 1 is at least 1,024 bits;
3. it does not come from EmojiAnimations, whose files are too close to the size limit;
4. it embeds, extracts, restores every keyframe value, and stays under 64 KB in each of the 200 combinations of method (PEE, DE), threshold (1, 2, 4, 8, 16), precision (0, 3, 4, 5, 6), slot-order key (with or without), and message length (16 or 128 bytes).

Ninety-six stickers passed. From those we kept every sticker from the character packs (35), then added AnimatedEmojies stickers that also work under the wider profile, and finally AnimatedEmojies stickers spread evenly over the capacity range, until there were 50. The selection was made on 11 November 2026. All 50 covers run at 60 fps, range from 8.7 to 53.3 KB, and carry at most three fractional digits in any keyframe number.

The covers are numbered 01–50. These numbers are the `NN` in the per-sticker files inside `results.zip` under [`results/`](results/). The source position is the sticker's index in the set, in the order `getStickerSet` returns it.

| Covers | Set | Source position in the set, in order |
|---|---|---|
| 01–15 | AnimatedEmojies | 4, 10, 21, 50, 61, 85, 89, 102, 138, 150, 164, 177, 183, 189, 198 |
| 16 | AnimatedStickers | 12 |
| 17–32 | HotCherry | 2, 3, 7, 8, 9, 13, 18, 20, 21, 23, 24, 25, 28, 29, 31, 32 |
| 33–44 | MrCat | 1, 5, 6, 7, 9, 10, 11, 16, 17, 19, 20, 26 |
| 45–46 | TheVirus | 13, 30 |
| 47–50 | UtyaDuck | 6, 26, 30, 39 |

## Why the stickers are not in this repository

The stickers belong to Telegram and to the artists who drew them. We used them only as test material for research, and we do not have the right to redistribute them. For that reason this repository contains no sticker files at all: not the covers, not the stego stickers produced from them, and not the restored copies, since each of those is a modified version of a copyrighted work. Rendered frames are left out for the same reason. Only the measurements are published, in [`results/`](results/).

## Rebuilding the cover set

All seven sets are public. To rebuild the covers:

1. Create a bot with @BotFather to get a token.
2. For each set, call `getStickerSet` with the set name from the table above as `name`.
3. Keep only the stickers with `is_animated: true`, and download each one with `getFile`, keeping its position in the list.
4. Take the stickers listed in the cover table, number them 01–50 in that order, and copy them into `src/data/batch/<run>/cover/`.

Telegram may update a sticker set over time, so a set downloaded later can differ from the one we used. For the code and the commands that run on these covers, see [`src/README.md`](src/README.md).
