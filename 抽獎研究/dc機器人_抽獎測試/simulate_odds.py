# -*- coding: utf-8 -*-
import random, time
def roll(r):
    if 1 <= r <= 10: return "黃金卡冊"
    if r <= 20: return "女神頸鍊(7日)"
    if r <= 30: return "雷神腰帶(7日)"
    if r <= 130: return "100P"
    if r <= 187: return "雷神之錘(7日)"
    if r <= 244: return "史雷普尼爾之靴(7日)"
    if r <= 301: return "阿斯富力咖(7日)"
    if r <= 358: return "布林喜德(7日)"
    if r <= 415: return "海爾伯樂神盾(7日)"
    if r <= 472: return "耶夢加得法杖(7日)"
    if r <= 530: return "神器 三十二朔月(7日)"
    return "補給品"
N = 1000000
counts = {}
rng = random.SystemRandom()
t0 = time.perf_counter()
for _ in range(N):
    k = roll(rng.randint(1, 10000))
    counts[k] = counts.get(k, 0) + 1
print("N", N, "sec", round(time.perf_counter()-t0, 2))
for k, v in counts.items():
    print("{}\t{}\t{:.4f}%".format(k, v, v/N*100))
