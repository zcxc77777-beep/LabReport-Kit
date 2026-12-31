import io
import json
from pathlib import Path
import unittest
import zipfile
from report import check, pack, validate, matrix, digest


class Reports(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path('sample.json').read_text(encoding='utf-8'))

    def test_bundle(self):
        self.assertEqual(check(pack(self.data)), 6)

    def test_duplicate(self):
        self.data['cases'] *= 2
        self.assertRaises(ValueError, validate, self.data)

    def test_missing(self):
        del self.data['objective']
        self.assertRaises(ValueError, validate, self.data)

    def test_bad_index(self):
        self.data['cases'][0][-1] = True
        self.assertRaises(ValueError, validate, self.data)

    def test_failed_case_is_retained(self):
        self.data['cases'][0][-1] = 233
        self.assertEqual(matrix(self.data)[1][-1], '不符')
        self.assertEqual(check(pack(self.data)), 6)

    def changed(self, kind):
        with zipfile.ZipFile(io.BytesIO(pack(self.data))) as z:
            files = {key: z.read(key) for key in z.namelist()}
        if kind == 'extra':
            files['notes.txt'] = b'extra'
        else:
            self.data['cases'][0][-1] = 17
            files['results.json'] = json.dumps(self.data).encode()
            if kind == 'mismatch':
                m = json.loads(files['manifest.json'])
                m['results.json'] = digest(files['results.json'])
                files['manifest.json'] = json.dumps(m).encode()
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w') as z:
            for k,v in files.items():
                z.writestr(k, v)
        return out.getvalue()

    def test_extra_file(self):
        self.assertRaisesRegex(ValueError, 'file list', check, self.changed('extra'))

    def test_content_change(self):
        self.assertRaisesRegex(ValueError, 'content changed', check, self.changed('change'))

    def test_mismatch(self):
        self.assertRaisesRegex(ValueError, 'Table differs', check, self.changed('mismatch'))
