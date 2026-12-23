# -*- coding: utf-8 -*-
# usage: db.py <sqlfile-or-sql> [charset]   (reads map_server_* from 開服 inter_athena.conf; never prints credentials)
import os, sys, subprocess, re
conf = r'C:\Users\adi\Desktop\開服\conf\inter_athena.conf'
cfg = {}
for line in open(conf, encoding='utf-8', errors='replace'):
    m = re.match(r'\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)', line)
    if m: cfg[m.group(1)] = m.group(2)
arg = sys.argv[1]
sql = open(arg, encoding='utf-8').read() if os.path.isfile(arg) else arg
cs = sys.argv[2] if len(sys.argv) > 2 else 'utf8mb4'
env = dict(os.environ); env['MYSQL_PWD'] = cfg['map_server_pw']
cmd = [r'C:\xampp\mysql\bin\mysql.exe', '-h', cfg['map_server_ip'], '-P', cfg['map_server_port'], '-u', cfg['map_server_id'],
       '--default-character-set=' + cs, '-B', '--table' if '--table' in sys.argv else '-B', cfg['map_server_db']]
p = subprocess.run(cmd, input=sql.encode('utf-8'), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
out = p.stdout.decode('utf-8', errors='replace'); err = p.stderr.decode('utf-8', errors='replace')
for k in ('map_server_pw', 'map_server_id'):
    if cfg.get(k): out = out.replace(cfg[k], '<hidden>'); err = err.replace(cfg[k], '<hidden>')
sys.stdout.reconfigure(encoding='utf-8')
print(out, end='')
if err.strip(): print('STDERR:', err)
print('[exit %d]' % p.returncode)