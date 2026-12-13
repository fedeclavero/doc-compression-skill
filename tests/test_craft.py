"""Black-box tests against the standalone DocPress executable and its alias."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "site/example"
SOURCE = {"source": "chapter.md"}
PLAN = {"plan": "plan.json"}
REVIEW = {"review": "review.json"}


class Craft(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for path in EXAMPLE.glob("*"):
            shutil.copy(path, self.dir)

    def invoke(self, *args, fail=False):
        proc = subprocess.run(args, cwd=self.dir, capture_output=True, text=True, timeout=150)
        if fail:
            self.assertNotEqual(proc.returncode, 0, args)
            return json.loads(proc.stderr)["error"]
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def app(self, command, params=None, *, fail=False, dry=False, envelope=False):
        result = self.invoke("docpress", command, "--params", json.dumps(params or {}),
                             "--json", *(["--dry-run"] if dry else []), fail=fail)
        if fail or dry or envelope:
            return result
        return result.get("result", result) if isinstance(result, dict) and "bytes" in result else result

    def test_standalone_with_empty_path(self):
        executable = shutil.which("docpress")
        env = {**os.environ, "PATH": str(self.dir)}
        result = subprocess.run([executable, "init", "--stdin"], input=json.dumps(SOURCE),
                                env=env, cwd=self.dir, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["words"], 14)
        self.assertFalse((self.dir/"docpress.json").exists())
        self.assertEqual(self.invoke("docpress-cli", "info", "--fields", "compressed_words"),
                         {"compressed_words": 14})
        self.app("init", {**SOURCE, "ocr": "false"}, dry=True, fail=True)

    def test_contract(self):
        self.invoke("docpress", "setup")
        manifest = self.dir / "docpress.json"
        self.assertEqual(manifest.read_bytes(), (ROOT/"core-rs/docpress.json").read_bytes())
        catalog = self.invoke("docpress", "schema")
        self.assertEqual(len(catalog),28)
        self.assertEqual(catalog,self.invoke("docpress-cli","schema"))
        self.assertEqual({c["command"] for c in catalog},set(json.loads(manifest.read_text())["commands"]))
        init = self.invoke("docpress", "schema", "init")["input_schema"]["properties"]
        self.assertIs(init["ocr"]["default"],False)
        self.assertEqual(init["max_words"]["default"],0)
        for item in catalog:
            name=item["command"]
            schema=self.invoke("docpress","schema",name)
            params={key: (1 if schema["input_schema"]["properties"][key]["type"]=="integer" else "sample") for key in schema["input_schema"]["required"]}
            plan=self.app(name,params,dry=True)
            self.assertTrue(plan["dry_run"])
            self.assertEqual(plan["backend"],"native")
        self.assertTrue(self.invoke("docpress","init","--source","chapter.md","--max-words","10","--dry-run")["dry_run"])
        self.assertEqual(self.invoke("docpress","init","--source","chapter.md","--max_words","10","--dry-run")["params"]["max_words"],10)
        self.assertEqual(self.app("capabilities")["status"], "ok")
        self.assertTrue(self.app("init", SOURCE, dry=True)["dry_run"])
        self.assertFalse((self.dir/"study.docpress").exists())
        for params in ({"source": "../chapter.md"}, {**SOURCE, "unknown": 1}):
            self.app("init", params, fail=True)
        self.app("export-pdf", {"output": "out.pdf", "mode": "other"}, fail=True)
        self.assertEqual(self.app("init", SOURCE)["words"], 14)
        self.app("init", SOURCE, fail=True)

    def test_edit_review_and_exact_output(self):
        self.app("init", {**SOURCE, "target": 40})
        self.assertEqual(self.app("next")["blocks"][0]["id"], "b00001")
        self.app("delete", {"block":"b00001","match":"42","reason":"test"}, fail=True)
        self.assertEqual(self.app("info")["edit_count"], 0)
        self.assertEqual(self.app("apply", PLAN)["compressed_words"], 9)
        self.app("export-md", {"output":"out.md"}, fail=True)
        self.assertFalse((self.dir/"out.md").exists())
        self.app("review-template", {"output":"blank.json"})
        self.app("review-submit", {"review":"blank.json"}, fail=True)
        self.app("review-submit", REVIEW)
        self.app("export-md", {"output":"out.md"})
        self.assertEqual((self.dir/"out.md").read_text(), "The catalog contains 42 maps from the nineteenth century.\n")
        audit = json.loads((self.dir/"out.md.audit.json").read_text())
        self.assertEqual(audit["review"]["constraint_status"], "unmet")
        self.assertEqual(audit["report"]["semantic_status"], "reviewed")
        self.app("export-md", {"output":"chapter.md"}, fail=True)
        self.app("export-md", {"output":"out.md"}, fail=True)
        self.assertEqual((self.dir/"chapter.md").read_bytes(), (EXAMPLE/"chapter.md").read_bytes())
        self.app("reset", {"block":"b00001"})
        self.app("review-submit", REVIEW, fail=True)
        self.assertTrue(self.app("undo")["reviewed"])
        self.assertFalse(self.app("redo")["reviewed"])
        self.app("audit", {"output":"audit.json"})
        self.assertEqual(self.app("history")["undo"], 3)
        (self.dir/"study.docpress/canonical.md").write_text("changed")
        self.app("info", fail=True)

    def test_glossary_keep_chunk_and_highlight(self):
        self.app("init", SOURCE)
        bid = {"block":"b00001"}
        self.app("glossary-add", {"term":"maps","definition":"Cartographic documents"})
        self.assertTrue(self.app("glossary", {"query":"carto"}))
        self.assertEqual(self.app("page", {"page":1})["relevant_glossary"][0]["term"],"maps")
        self.app("glossary-remove", {"term":"maps"})
        self.assertTrue(self.app("pages"))
        self.app("inspect", {"output":"inventory.json"})
        self.assertTrue(self.app("block",bid)["blocks"][0]["hard_protected_spans"])
        self.app("keep",bid)
        self.assertEqual(self.app("next")["remaining_uncompressed_blocks"],0)
        self.app("undo")
        (self.dir/"keep.json").write_text(json.dumps([{"block_id":"b00001",
            "keep_texts":["The catalog","contains 42 maps from the nineteenth century."],
            "bridges":[" "],"reason":"Remove the aside"}]))
        self.assertEqual(self.app("highlight", {"highlights":"keep.json"})["compressed_words"],9)
        self.assertTrue(self.app("diff")["blocks"][0]["changed"])

    def test_anchors_and_side_by_side(self):
        self.app("init",SOURCE)
        self.app("delete",{"block":"b00001","match":", as we have already mentioned,","reason":"Remove the aside"})
        self.app("review-submit",REVIEW)
        self.app("export-html",{"output":"out.html","mode":"side-by-side"})
        self.assertIn("dp-sbs-table",(self.dir/"out.html").read_text())

    @unittest.skipUnless(shutil.which("libreoffice"),"needs LibreOffice")
    def test_docx(self):
        self.app("init",SOURCE)
        result=self.app("export-docx",{"output":"out.docx"},envelope=True)
        if sys.platform != "win32":
            self.assertEqual(result["bytes"], (self.dir/result["path"]).stat().st_size)
        with zipfile.ZipFile(self.dir/"out.docx") as z:
            self.assertIn("word/document.xml",z.namelist())
        self.assertEqual(self.app("init",{"source":"out.docx","project":"second.docpress"})["format"],"docx")

    @unittest.skipUnless(shutil.which("pdftotext") and any(shutil.which(p) for p in
                         ("google-chrome","chromium","libreoffice")),"needs PDF tools")
    def test_pdf_preview_and_reimport(self):
        self.app("init",SOURCE)
        self.app("apply",PLAN)
        self.app("export-pdf",{"output":"final.pdf"},fail=True)
        self.assertTrue(self.app("draft-pdf",{"output":"draft.pdf"})["draft"])
        self.app("review-submit",REVIEW)
        result=self.app("export-pdf",{"output":"final.pdf"},envelope=True)
        if sys.platform != "win32":
            self.assertEqual(result["bytes"], (self.dir/result["path"]).stat().st_size)
        text=subprocess.check_output(["pdftotext",self.dir/"final.pdf","-"],text=True)
        self.assertIn("42 maps"," ".join(text.split()))
        self.assertNotIn("mentioned",text)
        self.assertTrue((self.dir/"final.pdf").read_bytes().startswith(b"%PDF-"))
        self.assertEqual(self.app("init",{"source":"final.pdf","project":"again.docpress"})["format"],"pdf")
