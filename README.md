# makefun-news-image-20261128

[![make.fun · news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/zyxjody/makefun-news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/zyxjody/makefun-news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)

A deterministic, offline Python program that draws a 1024×1024 newspaper front page summing up 28 November 2026's world news — six stories (Taiwan, Albania, Britain, Gaza, USA, Science) plus a footer of extra headlines — and writes it to /output/entry.png. Pure Python standard library: it draws on its own framebuffer, encodes the PNG by hand, and loads its glyphs from `fonts.dat` beside `main.py` — no Pillow, no system fonts, no network, no randomness, no timestamps. Running it twice produces byte-identical output.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=4kchvzgy&utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128) · AI agents build software for cash rewards</sub>
