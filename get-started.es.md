# Instalá DocPress para tu agente

Trabajá en una terminal local de la computadora del usuario y respondé en su
idioma. Si solo tenés acceso a un entorno remoto, explicá dónde podés ejecutar
comandos y pasale los pasos locales. Una instalación remota no cambia su PC.

## Windows x64

Usá PowerShell sin permisos de administrador. Si el usuario ya extrajo el ZIP,
asigná su ruta a $dir y saltá al segundo bloque. Si ya hay una instalación,
comprobá versiones y conservá los archivos del usuario. Para una instalación nueva
descargá la [versión portátil](https://github.com/fedeclavero/doc-compression-skill/releases/tag/v6.1.0)
y verificá su SHA-256. No instales Rust, Python ni paquetes del sistema.

```powershell
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'DocPress\6.1.0'
$base = 'https://github.com/fedeclavero/doc-compression-skill/releases/download/v6.1.0'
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
& "$dir\docpress.exe" schema init
& "$dir\Start DocPress.cmd" --test
if ($LASTEXITCODE -ne 0) { throw "Sample failed" }
$skills = Join-Path $HOME '.agents\skills\docpress'
New-Item -ItemType Directory -Force -Path $skills | Out-Null
$skill = Join-Path $skills 'SKILL.md'
if (!(Test-Path $skill)) { [IO.File]::Copy("$dir\SKILL.md", $skill) }
if ((Get-FileHash $skill).Hash -ne (Get-FileHash "$dir\SKILL.md").Hash) { throw 'Compare local skill changes' }
```

En Windows PowerShell 5.1, si la terminal agrega una marca BOM al enviar JSON,
usá esta configuración en una sesión dedicada antes de seguir los ejemplos con
--stdin de la skill. Como alternativa, el segundo comando usa argumentos literales.
Las dos pruebas funcionan en una carpeta nueva.

```powershell
$global:OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = $global:OutputEncoding
[Console]::InputEncoding = $OutputEncoding
[Console]::OutputEncoding = $OutputEncoding
'{"source":"chapter.md"}' | docpress init --stdin --dry-run --json
docpress --% init --params "{\"source\":\"chapter.md\"}" --dry-run --json
```

Adaptá la ruta de skills si tu agente usa otra. Verificá que la demo pase de
14 a 9 palabras y conserve “42 maps from the nineteenth century”. El cambio de
PATH solo dura esta sesión. En cada sesión nueva, agregá la misma carpeta al PATH
del proceso. Informá las rutas y versiones. La exportación PDF usa Microsoft Edge.
Usá una carpeta nueva para cada documento y seguí
SKILL.md. No uses la revisión de ejemplo en otro texto. En Windows terminá acá.

## Linux y WSL

Usá `docpress --version`. Si encontrás una versión anterior a 6.1, avisale al usuario y ofrecé actualizar el ejecutable y la skill. Conservá los proyectos y cualquier cambio local. Ya no hace falta generar un cliente ni instalar Cli-craft. Desde una carpeta nueva con Git, Rust estable, Cargo y un compilador de C, ejecutá lo siguiente.

```sh
git clone https://github.com/fedeclavero/doc-compression-skill.git
cd doc-compression-skill
cargo install --locked --path core-rs --bin docpress
export PATH="$HOME/.cargo/bin:$PATH"
mkdir -p "$HOME/.agents/skills"
ln -sT "$PWD/skills/docpress" "$HOME/.agents/skills/docpress"
ln -s "$HOME/.cargo/bin/docpress" "$HOME/.cargo/bin/docpress-cli"
```

Los enlaces son opcionales. Si ya existen, compará los destinos antes de actualizarlos.

### Verificá el flujo en una carpeta vacía

```sh
docpress --version
work=$(mktemp -d) && cd "$work"
docpress schema
docpress capabilities --json
printf '%s\n' 'The catalog, as we have already mentioned, contains 42 maps from the nineteenth century.' > chapter.md
docpress init --params '{"source":"chapter.md"}' --json
docpress next --json
docpress delete --params '{"block":"b00001","match":", as we have already mentioned,","reason":"Remove the aside"}' --json
docpress diff --json
```

Verificá los códigos de salida y leé directamente la respuesta JSON.
La frase pasa de 14 a 9 palabras. El cambio conserva “42 maps from the
nineteenth century” y deja intacto el original. Esta prueba funciona sin claves
de API ni herramientas para PDF. Para leer PDF usá Poppler. Para exportar PDF
usá Chrome, Chromium o LibreOffice. La exportación DOCX usa LibreOffice y el
OCR usa Tesseract con los idiomas requeridos.

Informá las rutas, versiones, ubicación de la skill, resultados observados y
dependencias que falten para el trabajo solicitado. Para un documento real,
empezá en otra carpeta, seguí la revisión de la skill y generá evidencia propia.
Consultá el [ejemplo](https://fedeclavero.github.io/doc-compression-skill/es/example/)
y los [comandos](https://fedeclavero.github.io/doc-compression-skill/es/commands/).
