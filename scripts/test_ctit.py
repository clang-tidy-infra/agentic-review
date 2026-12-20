import hashlib
import io
import unittest
from unittest.mock import patch

import ctit


class PatchTest(unittest.TestCase):
    @patch('ctit.urlopen')
    def test_patch_uses_original_bytes(self, get):
        data = b'diff --git a/x b/x\r\n+\xff\r\n'
        get.return_value = io.BytesIO(data)
        get.return_value.status = 200
        self.assertEqual(ctit.patch_hash(42), hashlib.sha256(data).hexdigest())
        self.assertEqual(get.call_args.args[0], 'https://github.com/llvm/llvm-project/pull/42.diff')

    @patch('ctit.urlopen')
    def test_unavailable_does_not_match(self, get):
        get.return_value = io.BytesIO(b'<html>error</html>')
        get.return_value.status = 200
        self.assertIsNone(ctit.patch_hash(42))
        get.side_effect = TimeoutError
        self.assertEqual(ctit.fetch('42'), {})
        self.assertEqual(ctit.match({'patch': None}, ctit.patch_hash(42)), 'unverified')
