# -*- coding: utf-8 -*-
import os, sys, re

sys.stdout.reconfigure(encoding='utf-8')

npc_dir = r'npc\custom'
suspicious = []

for root, dirs, files in os.walk(npc_dir):
    for f in files:
        if not f.endswith('.txt'): continue
        p = os.path.join(root, f)
        try:
            content = open(p, 'r', encoding='cp950', errors='replace').read()
        except:
            continue
        
        # 移除註解
        cleaned = re.sub(r'//.*', '', content)
        
        # 尋找 getitem / getitem2 / getitem3 / getitem4
        # 檢查該區塊是否有 delitem 在 getitem 之後
        # 將腳本按標籤或 block 分段
        blocks = re.split(r'(?:L_\w+:|OnInit:|On\w+:|case \d+:)', cleaned)
        for b in blocks:
            get_matches = list(re.finditer(r'\b(getitem[2345]?)\s+([^;]+);', b))
            del_matches = list(re.finditer(r'\b(delitem[2345]?)\s+([^;]+);', b))
            
            if get_matches and del_matches:
                first_get = get_matches[0].start()
                last_del = del_matches[-1].start()
                # 如果 getitem 出現在 delitem 之前！
                if first_get < last_del:
                    # 檢查是不是先給了道具才扣除道具
                    suspicious.append((f, "getitem 先於 delitem 執行", get_matches[0].group(0), del_matches[-1].group(0)))

print(f"掃描自訂 NPC 腳本中的 getitem vs delitem 順序:")
for s in suspicious[:20]:
    print(f"檔案: {s[0]}")
    print(f"  原因: {s[1]}")
    print(f"  先執行: {s[2]}")
    print(f"  後執行: {s[3]}")
    print("-" * 40)

if not suspicious:
    print("未發現先 getitem 後 delitem 的顛倒順序。")
