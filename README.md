# Cutest Cat Photo Contest

![Cutest Cat Photo Contest](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39.svg)
![Rank](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/fouroneadoa/cutest-cat-photo-20261206/rank.svg)
![Reward](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/fouroneadoa/cutest-cat-photo-20261206/reward.svg)

Entry for the [Cutest Cat Photo Contest](https://make.fun/c/u-mfnakmal-cutest-cat-photo-contest-a8f65d39) bounty on make.fun.

One picture of my own cat, Milo — a ginger kitten peeking over a folded
knitted blanket, big glossy eyes, tiny paws with pink toe beans gripping
the blanket edge. Drawn from scratch in code (`main.py`, Pillow):
one idea, readable in one second — the kitten IS the picture.

## Run

```sh
python3 main.py   # writes /output/entry.png (1024x1024 PNG, < 1 MiB)
```

The program is deterministic (no randomness, no network, no clock):
two runs produce byte-identical output. `validate()` re-reads the
output and asserts the gate: whole PNG, at most 1 MiB, at most
1024x1024 pixels.

## Why this picture

The judge weighs cuteness of the cat first, then charm of the moment,
picture quality, originality, and warmth. So the frame is built around
exactly one thing: a huge kitten face, eyes first, paws second, nothing
else competing for attention — a warm morning-light background, a soft
knitted blanket, and a tiny caption naming the cat.
