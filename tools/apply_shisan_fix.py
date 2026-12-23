# -*- coding: utf-8 -*-
"""Apply 十三支_修正版.txt with known bugfixes -> tools/shisan_npc_src.txt + CP950 npc."""
from pathlib import Path
import re

src_path = Path(r"C:/Users/adi/Desktop/十三支_修正版.txt")
t = src_path.read_bytes().decode("utf-8-sig")

t2, n1 = re.subn(r"if \(\.@left\[\.@t\] > 0\)", "if (.left[.@t] > 0)", t)
print("fix .@left -> .left:", n1)

old_force = """OnForceArrange:
	// NPC timer 觸發（無 RID）：逐桌、逐位在線玩家 attachrid 後開排墩選單
	for (.@t = 0; .@t < .max_table; .@t++) {
		if (.state[.@t] != 2)
			continue;
		.@hum = .need[.@t];
		for (.@s = 0; .@s < .@hum; .@s++) {
			if (.ready[.@t * 4 + .@s])
				continue;
			.@aid = .aid[.@t * 4 + .@s];
			if (!.@aid)
				continue;
			// 玩家若正在跟 NPC 對話（例如已自己點開選單），attachrid 會失敗，跳過即可
			if (!attachrid(.@aid))
				continue;
			if (.state[.@t] != 2 || .ready[.@t * 4 + .@s])
				continue;
			for (.@i = 0; .@i < 13; .@i++)
				@13_hand[.@i] = .hand[.@t * 52 + .@s * 13 + .@i];
			callsub S_ShowHand;
			dispbottom "[十三支] 開局排墩（剩餘約 " + .left[.@t] + " 秒），產生推薦中…";
			callfunc "F_13_Suggest";
			callsub S_BuildSugMenu;
			@13_flow = 2;
			@13_table = .@t;
			@13_seat = .@s;
			@13_need_pick = 1;
			sleep2 300;
			callsub S_FinishArrPick;
			sleep2 300;
		}
	}
	end;"""

new_force = """OnForceArrange:
	// NPC timer 觸發（無 RID）：逐位 attachrid 後掛玩家自己的 addtimer，並行開選單（勿串行 FinishArrPick）
	for (.@t = 0; .@t < .max_table; .@t++) {
		if (.state[.@t] != 2)
			continue;
		.@hum = .need[.@t];
		for (.@s = 0; .@s < .@hum; .@s++) {
			if (.ready[.@t * 4 + .@s])
				continue;
			.@aid = .aid[.@t * 4 + .@s];
			if (!.@aid)
				continue;
			// 玩家若正在跟 NPC 對話，attachrid 會失敗，跳過即可
			if (!attachrid(.@aid))
				continue;
			if (.state[.@t] != 2 || .ready[.@t * 4 + .@s])
				continue;
			for (.@i = 0; .@i < 13; .@i++)
				@13_hand[.@i] = .hand[.@t * 52 + .@s * 13 + .@i];
			callsub S_ShowHand;
			dispbottom "[十三支] 開局排墩（剩餘約 " + .left[.@t] + " 秒），產生推薦中…";
			callfunc "F_13_Suggest";
			callsub S_BuildSugMenu;
			@13_flow = 2;
			@13_table = .@t;
			@13_seat = .@s;
			@13_need_pick = 1;
			// timer 記在「目前 attach 的玩家」身上，多人可同時彈窗
			addtimer 200 + .@s * 150, strnpcinfo(3) + "::OnArrPick";
		}
	}
	end;"""

if old_force not in t2:
    raise SystemExit("OnForceArrange block not found exact match")
t2 = t2.replace(old_force, new_force, 1)
print("fix OnForceArrange: ok")

t2, n3 = re.subn(r"close;\r?\n\tend;", "close;", t2)
print("remove close;end:", n3)

t2 = t2.replace(
    'mes "底注 ^FF0000" + callfunc("F_InsertComma", .bet) + "^000000 Zeny（開局後不退，作為場費）";',
    'mes "底注 ^FF0000" + callfunc("F_InsertComma", .bet) + "^000000 Zeny（單人排墩前取消可退；多人入桌開局後不退）";',
    1,
)
print("fee text: ok")

if "OnArrPick:" not in t2:
    raise SystemExit("missing OnArrPick")

root = Path(__file__).resolve().parents[1]
out_utf8 = root / "tools" / "shisan_npc_src.txt"
out_utf8.write_text(t2, encoding="utf-8")
print("wrote", out_utf8)

data = t2.encode("cp950")
npc = root / "npc" / "custom" / "十三支.txt"
npc.write_bytes(data)
print("wrote", npc, len(data))

prod = Path(r"C:/Users/adi/Desktop/開服/npc/custom/十三支.txt")
prod.write_bytes(data)
print("synced", prod)

gen = root / "tools" / "gen_shisan_npc.py"
gen.write_text(
    '''# -*- coding: utf-8 -*-
"""Emit npc/custom/十三支.txt as CP950 from tools/shisan_npc_src.txt."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "shisan_npc_src.txt"
OUT = ROOT / "npc" / "custom" / "十三支.txt"

def main():
    text = SRC.read_text(encoding="utf-8")
    OUT.write_bytes(text.encode("cp950"))
    print("OK", OUT, OUT.stat().st_size)

if __name__ == "__main__":
    main()
''',
    encoding="utf-8",
)
print("updated gen_shisan_npc.py")

vt = data.decode("cp950")
assert "if (.left[.@t] > 0)" in vt
assert ".@left" not in vt
assert "addtimer 200 + .@s * 150" in vt
print("verify OK")
