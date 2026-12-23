# -*- coding: utf-8 -*-
"""十三支規則引擎原型（驗證用）；牌 0-51：suit=c//13, rank=c%13 (0=2..12=A)。"""
from itertools import combinations

RANK_NAME = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
SUIT_NAME = ["黑桃", "紅心", "方塊", "梅花"]


def rank(c):
    return c % 13


def suit(c):
    return c // 13


def card_name(c):
    return SUIT_NAME[suit(c)] + RANK_NAME[rank(c)]


def _straight_high(ranks_sorted_unique):
    """給 5 個已排序 unique ranks (0-12)，回傳順子高牌(0-12)或 -1。A-2-3-4-5 -> high=3(5)。"""
    r = sorted(ranks_sorted_unique)
    if len(r) != 5:
        return -1
    # wheel A,2,3,4,5
    if r == [0, 1, 2, 3, 12]:
        return 3  # 5-high
    if r[-1] - r[0] == 4 and len(set(r)) == 5:
        return r[-1]
    return -1


def eval5(cards):
    assert len(cards) == 5
    ranks = [rank(c) for c in cards]
    suits = [suit(c) for c in cards]
    cnt = [0] * 13
    for r in ranks:
        cnt[r] += 1
    is_flush = len(set(suits)) == 1
    uniq = sorted(set(ranks))
    sh = _straight_high(uniq) if len(uniq) == 5 else -1
    is_straight = sh >= 0

    # groups: (count, rank) desc
    groups = sorted([(cnt[r], r) for r in range(13) if cnt[r]], reverse=True)
    # type: 8 SF, 7 4k, 6 FH, 5 F, 4 S, 3 3k, 2 2p, 1 1p, 0 HC
    if is_straight and is_flush:
        t, primary = 8, sh
        kick = []
    elif groups[0][0] == 4:
        t, primary = 7, groups[0][1]
        kick = [groups[1][1]]
    elif groups[0][0] == 3 and groups[1][0] == 2:
        t, primary = 6, groups[0][1]
        kick = [groups[1][1]]
    elif is_flush:
        t, primary = 5, 0
        kick = sorted(ranks, reverse=True)
    elif is_straight:
        t, primary = 4, sh
        kick = []
    elif groups[0][0] == 3:
        t, primary = 3, groups[0][1]
        kick = sorted([g[1] for g in groups[1:]], reverse=True)
    elif groups[0][0] == 2 and groups[1][0] == 2:
        t = 2
        highs = sorted([groups[0][1], groups[1][1]], reverse=True)
        primary = highs[0]
        kick = [highs[1], groups[2][1]]
    elif groups[0][0] == 2:
        t, primary = 1, groups[0][1]
        kick = sorted([g[1] for g in groups[1:]], reverse=True)
    else:
        t, primary = 0, 0
        kick = sorted(ranks, reverse=True)

    # pack: type*1e8 + primary*1e6 + k0*1e4 + k1*100 + k2 (+ k3/k4 in lower — use secondary pack)
    # Fit in signed 32-bit: use type*10_000_000 + p*100_000 + k0*1000 + k1*30 + k2  (ranks 0-12)
    score = t * 10_000_000 + primary * 100_000
    for i, k in enumerate(kick[:4]):
        score += k * (30 ** (3 - i))
    return score


def eval3(cards):
    assert len(cards) == 3
    ranks = [rank(c) for c in cards]
    cnt = [0] * 13
    for r in ranks:
        cnt[r] += 1
    groups = sorted([(cnt[r], r) for r in range(13) if cnt[r]], reverse=True)
    if groups[0][0] == 3:
        t, primary = 2, groups[0][1]
        kick = []
    elif groups[0][0] == 2:
        t, primary = 1, groups[0][1]
        kick = [groups[1][1]]
    else:
        t, primary = 0, 0
        kick = sorted(ranks, reverse=True)
    score = t * 10_000_000 + primary * 100_000
    for i, k in enumerate(kick[:3]):
        score += k * (30 ** (2 - i))
    return score


def valid_arrange(front, mid, back):
    return eval3(front) <= eval5(mid) <= eval5(back)


def is_straight3(cards):
    r = sorted(rank(c) for c in cards)
    if r[2] - r[0] == 2 and len(set(r)) == 3:
        # QKA / KA2 excluded for 三順子 head per common TW rules
        if r == [10, 11, 12]:  # QKA
            return False
        if r == [0, 11, 12]:  # KA2? ranks 12,11,0
            return False
        if set(r) == {11, 12, 0}:
            return False
        return True
    # A23 wheel for 3? Usually A-2-3 allowed as consecutive in some rules; plan says QKA/KA2除外
    if set(r) == {12, 0, 1}:  # A23
        return True
    return False


def is_flush_n(cards):
    return len(set(suit(c) for c in cards)) == 1


def special_type(front, mid, back):
    """0=無 1=三同花 2=三順子 3=六對半 4=一條龍；回傳最高。"""
    allc = list(front) + list(mid) + list(back)
    ranks = [rank(c) for c in allc]
    if len(set(ranks)) == 13:
        return 4  # 龍
    cnt = [0] * 13
    for r in ranks:
        cnt[r] += 1
    pairs = sum(1 for c in cnt if c == 2)
    trips = sum(1 for c in cnt if c == 3)
    quads = sum(1 for c in cnt if c == 4)
    # 六對半: 6 pairs + 1 single; or 4pair+1quad+1 = still 6 "pair units"? Standard: exactly 6 pairs + 1
    if pairs == 6 and sum(1 for c in cnt if c == 1) == 1:
        return 3
    # 三分天下 not in v1
    mid5 = [rank(c) for c in mid]
    back5 = [rank(c) for c in back]
    if (
        is_flush_n(front)
        and is_flush_n(mid)
        and is_flush_n(back)
    ):
        # 三同花
        st = 1
    else:
        st = 0
    if (
        is_straight3(front)
        and _straight_high(sorted(set(mid5))) >= 0
        and len(set(mid5)) == 5
        and _straight_high(sorted(set(back5))) >= 0
        and len(set(back5)) == 5
    ):
        return 2
    return st


SPECIAL_WATER = {1: 3, 2: 4, 3: 4, 4: 36}


def compare_row(score_a, score_b):
    if score_a > score_b:
        return 1
    if score_a < score_b:
        return -1
    return 0


def bonus_front(front):
    return 3 if eval3(front) >= 2 * 10_000_000 else 0  # trips


def bonus_five(cards):
    s = eval5(cards)
    t = s // 10_000_000
    if t == 8:
        return 5
    if t == 7:
        return 4
    return 0


def score_vs(a_f, a_m, a_b, a_foul, b_f, b_m, b_b, b_foul, others_count):
    """回傳 A 對 B 的水數（A 視角）。others_count=桌上其他對手數（用於紅不讓判定由外層做）。"""
    sa = special_type(a_f, a_m, a_b) if not a_foul else 0
    sb = special_type(b_f, b_m, b_b) if not b_foul else 0
    if sa or sb:
        if sa > sb:
            return SPECIAL_WATER[sa]
        if sb > sa:
            return -SPECIAL_WATER[sb]
        if sa == sb and sa:
            return 0
        # one zero: fall through if only one? if sa and not sb already handled
    if a_foul and b_foul:
        return 0
    if a_foul:
        return -6  # 被打槍基礎
    if b_foul:
        return 6

    r1 = compare_row(eval3(a_f), eval3(b_f))
    r2 = compare_row(eval5(a_m), eval5(b_m))
    r3 = compare_row(eval5(a_b), eval5(b_b))
    wins = (1 if r1 > 0 else 0) + (1 if r2 > 0 else 0) + (1 if r3 > 0 else 0)
    loss = (1 if r1 < 0 else 0) + (1 if r2 < 0 else 0) + (1 if r3 < 0 else 0)
    if wins == 3:
        water = 6
    elif loss == 3:
        water = -6
    else:
        water = (r1 + r2 + r3)  # each +/-1 or 0
    # bonuses only on winning that row
    if r1 > 0:
        water += bonus_front(a_f)
    if r1 < 0:
        water -= bonus_front(b_f)
    if r2 > 0:
        water += bonus_five(a_m)
    if r2 < 0:
        water -= bonus_five(b_m)
    if r3 > 0:
        water += bonus_five(a_b)
    if r3 < 0:
        water -= bonus_five(b_b)
    return water


def ai_arrange(hand13):
    """暴力：選最佳合法尾，再中，頭；若無合法則盡量。"""
    best = None
    best_key = None
    cards = list(hand13)
    freeloop = 0
    for back in combinations(cards, 5):
        rem1 = [c for c in cards if c not in back]
        for mid in combinations(rem1, 5):
            front = [c for c in rem1 if c not in mid]
            freeloop += 1
            if not valid_arrange(front, mid, back):
                continue
            key = (eval5(back), eval5(mid), eval3(front))
            if best_key is None or key > best_key:
                best_key = key
                best = (list(front), list(mid), list(back))
    if best:
        return best
    # fallback: strongest back, then mid
    best_back = max(combinations(cards, 5), key=lambda x: eval5(x))
    rem1 = [c for c in cards if c not in best_back]
    best_mid = max(combinations(rem1, 5), key=lambda x: eval5(x))
    front = [c for c in rem1 if c not in best_mid]
    return (front, list(best_mid), list(best_back))


def deal(n_players):
    import random
    deck = list(range(52))
    random.shuffle(deck)
    hands = []
    for i in range(n_players):
        hands.append(deck[i * 13 : (i + 1) * 13])
    return hands


if __name__ == "__main__":
    # quick tests
    sf = [0 + 12, 0 + 11, 0 + 10, 0 + 9, 0 + 8]  # A K Q J 10 spades ranks 12,11,10,9,8 suit0
    assert eval5(sf) // 10_000_000 == 8
    wheel = [12, 0, 1, 2, 3]  # A2345 mixed
    assert eval5([0 * 13 + r for r in [12, 0, 1, 2, 3]]) // 10_000_000 == 4
    print("eval ok", card_name(12), ai_arrange(list(range(13)))[0])
