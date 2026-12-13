# Install DocPress for a terminal agent

Work on the user's own computer. Reply in the user's language. If you
can only run commands in a remote sandbox, explain that limitation and provide
the local steps. A sandbox installation won't install anything on their PC.

## Windows x64

Use a regular PowerShell session. If the user extracted the ZIP, set $dir to
that folder and skip to the second block. Check existing versions and preserve
local files. For a new installation download the [portable release](https://github.com/fedeclavero/doc-compression-skill/releases/tag/v6.0.0)
and verify its SHA-256. No Rust, Python or system package installation is needed.

```powershell
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'DocPress\6.0.0'
$base = 'https://github.com/fedeclavero/doc-compression-skill/releases/download/v6.0.0'
$zip = Join-Path $env:TEMP ("DocPress-" + [guid]::NewGuid() + ".zip")
if (Test-Path -LiteralPath $dir) { throw "Check the existing installation first" }
& { $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest "$base/DocPress-Windows-x64.zip" -UseBasicParsing -OutFile $zip }
$sum = Invoke-RestMethod "$base/SHA256SUMS.txt"
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne ($sum.Trim() -split '\s+')[0]) { throw 'Checksum mismatch' }
Expand-Archive -LiteralPath $zip -DestinationPath $dir
```

```powershell
$env:Path = "$dir;$env:Path"
& "$dir\docpress.exe" --version
& "$dir\cli-craft.exe" --version
& "$dir\Start DocPress.cmd" --test
if ($LASTEXITCODE -ne 0) { throw "Sample failed" }
$skills = Join-Path $HOME '.agents\skills\docpress'
New-Item -ItemType Directory -Force -Path $skills | Out-Null
$skill = Join-Path $skills 'SKILL.md'
if (!(Test-Path $skill)) { [IO.File]::Copy("$dir\SKILL.md", $skill) }
if ((Get-FileHash $skill).Hash -ne (Get-FileHash "$dir\SKILL.md").Hash) { throw 'Compare local skill changes' }
```

In Windows PowerShell 5.1, a terminal host can add a byte order mark (BOM)
to piped JSON. Use this configuration in a dedicated session before running the
skill's --stdin examples. The second invocation uses literal arguments as an
alternative. Run both checks after docpress setup in a fresh folder.

```powershell
$global:OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = $global:OutputEncoding
[Console]::InputEncoding = $OutputEncoding
[Console]::OutputEncoding = $OutputEncoding
'{"source":"chapter.md"}' | cli-craft app run --manifest docpress.json --command init --stdin --dry-run --json
cli-craft --% app run --manifest docpress.json --command init --params "{\"source\":\"chapter.md\"}" --dry-run --json
```

Adjust the skills folder for your agent. Verify the demo goes from 14 to 9 words
and keeps “42 maps from the nineteenth century”. This PATH change applies to
this session only. Add the same directory to the process PATH in new sessions.
Report versions and paths. PDF export uses Microsoft Edge. For real documents
use **docpress setup** in a fresh workspace and follow SKILL.md. Never reuse
the sample review on other text. Stop here on Windows.

## Linux and WSL

### Check first

```sh
uname -s
command -v cli-craft
command -v docpress
git --version
rustc --version
cargo --version
cc --version
```

Use DocPress 6.0.0 and Cli-craft 0.2.0 on Linux and WSL. You need stable Rust, Cargo, Git, CMake and a C toolchain. Check installed versions first. Compare the installed schema with the manifest before regenerating a client. The generator refuses to overwrite existing paths.

### Generate the client once

Start in a new folder and install missing components for your user. Generation compiles the independent project in `~/cli-projects/docpress-cli` and tests the executable before installation. The shared skill links to this checkout. Keep the checkout and preserve local edits.

```sh
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
cargo install --git https://github.com/fedeclavero/Cli-craft.git --tag v0.2.0 --locked cli-craft
git clone https://github.com/fedeclavero/doc-compression-skill.git
cd doc-compression-skill
cargo install --path core-rs --bin docpress --locked
cli-craft generate --app core-rs/docpress.json --name docpress-cli --install
mkdir -p "$HOME/.agents/skills"
ln -sT "$PWD/skills/docpress" "$HOME/.agents/skills/docpress"
```

Agents with access to this PATH can use `docpress-cli`. Link the same skill into agent-specific folders as needed. Document editing only requires the generated client and the `docpress` engine.

### Verify in an empty directory

```sh
cli-craft --version
docpress --version
work=$(mktemp -d) && cd "$work"
docpress-cli schema
docpress-cli capabilities --json
printf '%s\n' 'The catalog, as we have already mentioned, contains 42 maps from the nineteenth century.' > chapter.md
docpress-cli init --params '{"source":"chapter.md"}' --json
docpress-cli next --json
docpress-cli delete --params '{"block":"b00001","match":", as we have already mentioned,","reason":"Remove the aside"}' --json
docpress-cli diff --json
```

Check each exit code and read the JSON response directly. The sample
goes from 14 words to 9. Verify that the diff retains “42 maps from the
nineteenth century”. The original must remain unchanged. No API key or PDF
software is needed for this test. Use Poppler for PDF input, Chrome/Chromium
or LibreOffice for PDF output, LibreOffice for DOCX export and Tesseract with
the requested languages for OCR. Report missing tools relevant to the user's task.

Report the paths, versions, skill location and observed test result. For real
documents start a fresh workspace, use the skill's review process, and never
reuse this example's review. See the [worked example](https://fedeclavero.github.io/doc-compression-skill/example/)
and [command reference](https://fedeclavero.github.io/doc-compression-skill/commands/).
