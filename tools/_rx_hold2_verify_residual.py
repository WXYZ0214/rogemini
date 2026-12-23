# -*- coding: utf-8 -*-
import re
from pathlib import Path
import pymysql

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PURGE = ROOT / "backup" / "rx_hold2_flowb_20261216" / "purge_offline_20261216_004545"
aids = ",".join(PURGE.joinpath("aids.txt").read_text().split())
cin = PURGE.joinpath("cards.txt").read_text().strip()


def conf(p):
    cfg = {}
    for line in Path(p).read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
        if m:
            cfg[m.group(1)] = m.group(2)
    return cfg


def check(label, path):
    c = conf(path)
    conn = pymysql.connect(
        host=c["map_server_ip"],
        port=int(c["map_server_port"]),
        user=c["map_server_id"],
        password=c["map_server_pw"],
        database=c["map_server_db"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    cur = conn.cursor()
    cur.execute(
        f"SELECT COALESCE(SUM(i.amount),0) q FROM inventory i "
        f"INNER JOIN `char` ch ON ch.char_id=i.char_id "
        f"WHERE ch.account_id IN ({aids}) AND i.nameid IN ({cin})"
    )
    inv = int(cur.fetchone()["q"])
    cur.execute(
        f"SELECT COUNT(*) n FROM inventory i INNER JOIN `char` ch ON ch.char_id=i.char_id "
        f"WHERE ch.account_id IN ({aids}) AND ("
        f"i.card0 IN ({cin}) OR i.card1 IN ({cin}) OR i.card2 IN ({cin}) OR i.card3 IN ({cin}))"
    )
    invs = int(cur.fetchone()["n"])
    cur.execute(
        f"SELECT COALESCE(SUM(i.amount),0) q FROM cart_inventory i "
        f"INNER JOIN `char` ch ON ch.char_id=i.char_id "
        f"WHERE ch.account_id IN ({aids}) AND i.nameid IN ({cin})"
    )
    cart = int(cur.fetchone()["q"])
    stor = 0
    stors = 0
    for tbl in ("storage", "stor1", "stor2", "stor3"):
        cur.execute(
            f"SELECT COALESCE(SUM(amount),0) q FROM `{tbl}` "
            f"WHERE account_id IN ({aids}) AND nameid IN ({cin})"
        )
        stor += int(cur.fetchone()["q"])
        cur.execute(
            f"SELECT COUNT(*) n FROM `{tbl}` WHERE account_id IN ({aids}) AND ("
            f"card0 IN ({cin}) OR card1 IN ({cin}) OR card2 IN ({cin}) OR card3 IN ({cin}))"
        )
        stors += int(cur.fetchone()["n"])
    cur.execute("SELECT COUNT(*) n FROM mail_attachments WHERE nameid=4384")
    mail4384 = int(cur.fetchone()["n"])
    print(
        f"{label}: inv={inv} inv_slot_rows={invs} cart={cart} stor={stor} stor_slot_rows={stors} mail_att_4384={mail4384}"
    )
    conn.close()


check("3306", r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf")
check("3308", r"C:\Users\adi\Desktop\Pandas-1.2.4\conf\inter_athena.conf")
