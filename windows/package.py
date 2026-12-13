"""Assemble and exercise the portable archive on a Windows x64 build host."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BIN = Path("target/x86_64-pc-windows-msvc/release")
work = Path(tempfile.mkdtemp(prefix="docpress-build-"))
stage = work / "DocPress"
tools = stage / "tools"
tools.mkdir(parents=True)
sources = []


def download(url, sha):
    file = work / url.split("/")[-1]
    print("Checking", url, flush=True)
    subprocess.run(["curl.exe", "-fLsS", "--retry", "3", "-o", file, url], check=True)
    if hashlib.sha256(file.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Checksum mismatch for {url}")
    sources.append(f"{sha}  {url}")
    return file


shutil.copy(ROOT / "core-rs" / BIN / "docpress.exe", stage)
shutil.copy(stage / "docpress.exe",stage / "docpress-cli.exe")
for path in ("LICENSE", "skills/docpress/SKILL.md", "core-rs/docpress.json",
             "windows/Start DocPress.cmd", "windows/START.txt", "windows/NOTICE.txt",
             "get-started.md", "get-started.es.md"):
    shutil.copy(ROOT / path, stage)
shutil.copy(ROOT / "core-rs/LICENSE-Cli-craft", stage / "LICENSE-cli-craft.txt")
shutil.copytree(ROOT / "site/example", stage / "example")

for folder, archive in [
    ("poppler", download("https://github.com/oschwartz10612/poppler-windows/releases/download/v26.09.0-0/Release-26.09.0-0.zip",
                         "7a6f256a0ddf7536182246a5733331bf4677cbcc34f4663774947ad34556c8d0")),
    ("pandoc", download("https://github.com/jgm/pandoc/releases/download/3.14/pandoc-3.14-windows-x86_64.zip",
                        "0144b96e8c7b023fd382ec5ef5bdc475e873f1019d6fa72502492df2c9a94a3b")),
]:
    with zipfile.ZipFile(archive) as z:
        subdir = work / folder
        z.extractall(subdir)
        shutil.copytree(next(subdir.iterdir()), tools / folder)

ocr = tools / "ocr"
tess = download("https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe",
                "bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4")
subprocess.run(["7z", "x", "-y", "-o" + str(ocr), tess, "*.dll", "tesseract.exe", "doc/*"], check=True)
(ocr / "tessdata").mkdir()
for lang, sha in [("eng", "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"),
                  ("spa", "6f2e04d02774a18f01bed44b1111f2cd7f3ba7ac9dc4373cd3f898a40ea6b464")]:
    shutil.copy(download(f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/{lang}.traineddata", sha),
                ocr / "tessdata")
(stage / "dependencies.txt").write_text("\n".join(sources), encoding="utf-8")

out = ROOT / "dist"
out.mkdir(exist_ok=True)
archive = Path(shutil.make_archive(str(out / "DocPress-Windows-x64"), "zip", stage))
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(out / "SHA256SUMS.txt").write_bytes(f"{digest}  {archive.name}\n".encode())
print(digest, archive, flush=True)

# Run the extracted release with no developer tools on PATH.
dest = work / "Extracted folder"
with zipfile.ZipFile(archive) as z:
    z.extractall(dest)
env = os.environ.copy()
env["PATH"] = str(dest) + ";" + os.environ["SystemRoot"] + r"\System32"
for key in ("TESSDATA_PREFIX", "PYTHONPATH", "CARGO_HOME", "RUSTUP_HOME"):
    env.pop(key, None)


def run(*argv, **kwargs):
    print(*argv, flush=True)
    return subprocess.run(argv, env=env, cwd=dest, check=True, **kwargs)


def check_demo():
    demo = subprocess.run(["cmd.exe", "/d", "/c", "call", "Start DocPress.cmd", "--test"],
                          env=env, cwd=dest, stdout=subprocess.PIPE)
    print(demo.stdout, flush=True)
    return demo.returncode == 0 and b"The catalog contains 42 maps" in demo.stdout


demo_ok = check_demo()
suite = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", ROOT / "tests", "-v"],
                       env=env, cwd=dest)

exe = dest / "docpress.exe"
run(exe, "--version")
run(dest / "docpress-cli.exe", "schema", "init")
caps = json.loads(run(exe, "capabilities", stdout=subprocess.PIPE).stdout)
print(caps, flush=True)
assert all(caps["extract"].values()) and all(caps["render"].values())
run(exe, "init", "--source", "example/chapter.md")
run(exe, "export-docx", "--output", "word.docx")
run(exe, "export-pdf", "--output", "chapter.pdf")
run(exe, "init", "--source", "word.docx", "--project", "word.docpress")
run(exe, "init", "--source", "chapter.pdf", "--project", "pdf.docpress")
for kind in ["word", "pdf"]:
    assert "42 maps" in (dest / f"{kind}.docpress/canonical.md").read_text(encoding="utf-8")
run(caps["engines"]["pdftoppm"], "-png", "-r", "250", "-singlefile", "chapter.pdf", "page")
ocr_result = run(caps["engines"]["tesseract"], "page.png", "stdout", "-l", "spa+eng", stdout=subprocess.PIPE)
print(ocr_result.stdout)
assert b"42 maps" in ocr_result.stdout
suite.check_returncode()
assert demo_ok
