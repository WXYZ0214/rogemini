# -*- coding: utf-8 -*-
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import sys, glob, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import decode_bytes
terms = sys.argv[1:]
root = __import__('os').environ.get('RO_ROOT', __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__)))))
for f in sorted(glob.glob(root + '/npc/**/*.txt', recursive=True)):
    raw = open(f, 'rb').read()
    text, enc = decode_bytes(raw)
    for t in terms:
        for i, line in enumerate(text.split('\n'), 1):
            if t in line:
                print('%s:%d: %s' % (f[len(root)+1:], i, line.strip()[:140]))
