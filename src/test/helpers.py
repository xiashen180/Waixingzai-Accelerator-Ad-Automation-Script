# -*- coding: utf-8 -*-
"""测试共用：导入路径与隔离环境。

所有用例都在临时目录上跑，绝不碰 output/ 里的正式文件。

临时目录刻意不用 tempfile.mkdtemp()：它在 Windows 上等价于 mkdir + chmod(0700)，
chmod 会把目录 DACL 整个换掉。在受限令牌/文件沙箱里跑测试时，那个目录之后连创建它的
进程自己都写不进去（DSH 的沙箱就是这么栽的）。这里只用 makedirs，不动权限。
"""
import os
import shutil
import sys
import unittest
import uuid
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from etalien import api                             # noqa: E402,F401  （供各用例直接取）
from etalien.adwatch import config as ad_config     # noqa: E402
from etalien.adwatch import state as ad_state       # noqa: E402
from etalien.api import creds                       # noqa: E402


def tmp_dir(prefix="eta-test-"):
    """在项目 .tmp/ 下造一个唯一目录（不用 mkdtemp，见模块头注释）。"""
    base = os.path.join(ROOT, ".tmp")
    os.makedirs(base, exist_ok=True)
    d = os.path.join(base, prefix + uuid.uuid4().hex[:8])
    os.makedirs(d, exist_ok=True)
    return d


class Isolated(unittest.TestCase):
    """把落盘路径全挪到临时目录，绝不写 output/ 里的正式文件。

    供其他用例继承；本类自己不要定义 test_*，否则那些用例会被跑两遍。
    """

    def setUp(self):
        self.tmp = tmp_dir()
        self._patches = [
            mock.patch.object(creds, "CRED_FILE", os.path.join(self.tmp, "cred.json")),
            mock.patch.object(creds, "DVC_FILE", os.path.join(self.tmp, "device.txt")),
            mock.patch.dict(ad_config.CONFIG, {
                "state_file": os.path.join(self.tmp, "adwatch_state.json"),
                "log_file": os.path.join(self.tmp, "adwatch.log"),
            }),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
