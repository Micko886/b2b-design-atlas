"""Review-only capture contract. Fixtures are synthetic test data, never case assets."""
import io
import json
import unittest
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from capture_intake import INTAKE, candidate_page, encode_capture, host, is_browser_error

class CaptureIntakeTests(unittest.TestCase):
    def test_all_intake_pages_are_reviewed_same_domain(self):
        rows=json.loads(INTAKE.read_text(encoding="utf-8"))["candidates"]
        self.assertEqual(len({row["id"] for row in rows}),len(rows))
        for row in rows:
            for i,page in enumerate(row["pages"],1):
                with self.subTest(candidate=row["id"],page=i):
                    self.assertEqual(candidate_page(row["id"],i),page)
                    self.assertEqual(host(page["url"]),host(row["url"]))
        self.assertRaises(ValueError,candidate_page,"unknown-candidate",1)
        self.assertRaises(ValueError,candidate_page,rows[0]["id"],0)
        self.assertRaises(ValueError,candidate_page,rows[0]["id"],999)

    def test_host_rejects_unsafe_navigation(self):
        for value in ("http://example.com","https://user@example.com","file:///tmp/image","https://"):
            with self.subTest(value=value):
                self.assertRaises(ValueError,host,value)

    def test_browser_error_with_domain_title_is_rejected(self):
        self.assertTrue(is_browser_error("www.molex.com","This site can’t be reached\nERR_HTTP2_PROTOCOL_ERROR"))
        self.assertTrue(is_browser_error("Access denied",""))
        self.assertFalse(is_browser_error("Instrumental | Manufacturing Acceleration Platform","Manufacturing acceleration for complex electronics"))

    @staticmethod
    def png(width,height):
        from PIL import Image
        buf=io.BytesIO()
        Image.new("RGB",(width,height),"#334455").save(buf,"PNG")
        return buf.getvalue()

    def test_native_dimensions_are_preserved(self):
        from PIL import Image
        result,size=encode_capture(self.png(1600,1000),1440,900)
        self.assertEqual(size,(1600,1000))
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.format,"WEBP")
            self.assertEqual(image.size,(1600,1000))
        for size in ((1439,1000),(1600,899)):
            with self.subTest(size=size):
                self.assertRaises(ValueError,encode_capture,self.png(*size),1440,900)

if __name__=="__main__":
    unittest.main()
