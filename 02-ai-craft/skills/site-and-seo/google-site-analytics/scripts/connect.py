#!/usr/bin/env python3
import sys,getpass,json
from analytics import start,finish,Failure,verify,refresh
try:
    if not sys.stdin.isatty():raise Failure('Run in a private interactive terminal')
    if '--resume' not in sys.argv:print('Open the following URL in your browser:\n'+start())
    value=getpass.getpass('粘贴 Google 同意后地址栏里的完整 127.0.0.1 回调网址，按回车（输入隐藏）：')
    print(finish(value))
    del value
    print(json.dumps(verify(refresh()),indent=2,ensure_ascii=False))
except (Failure,OSError,ValueError,EOFError,KeyboardInterrupt) as e:
    sys.exit(str(e) if isinstance(e,Failure) else 'Authorization interrupted or invalid input.')
