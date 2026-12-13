# Instalá DocPress para tu agente

Trabajá en una terminal local de la computadora del usuario y respondé en su
idioma. Si solo tenés acceso a un entorno remoto, explicá dónde podés ejecutar
comandos y pasale los pasos locales. Una instalación remota no cambia su PC.

## Windows x64

Usá PowerShell sin permisos de administrador. Si el usuario ya extrajo el ZIP,
asigná su ruta a $dir y saltá al segundo bloque. Si ya hay una instalación,
comprobá versiones y conservá los archivos del usuario. Para una instalación nueva
descargá la [versión portátil](https://github.com/fedeclavero/doc-compression-skill/releases/tag/v6.0.0)
y verificá su SHA-256. No instales Rust, Python ni paquetes del sistema.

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

En Windows PowerShell 5.1, si la terminal agrega una marca BOM al enviar JSON,
usá esta configuración en una sesión dedicada antes de seguir los ejemplos con
--stdin de la skill. Como alternativa, el segundo comando usa argumentos literales.
Las dos pruebas funcionan después de ejecutar docpress setup en una carpeta nueva.

```powershell
$global:OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = $global:OutputEncoding
[Console]::InputEncoding = $OutputEncoding
[Console]::OutputEncoding = $OutputEncoding
'{"source":"chapter.md"}' | cli-craft app run --manifest docpress.json --command init --stdin --dry-run --json
cli-craft --% app run --manifest docpress.json --command init --params "{\"source\":\"chapter.md\"}" --dry-run --json
```

Adaptá la ruta de skills si tu agente usa otra. Verificá que la demo pase de
14 a 9 palabras y conserve “42 maps from the nineteenth century”. El cambio de
PATH solo dura esta sesión. En cada sesión nueva, agregá la misma carpeta al PATH
del proceso. Informá las rutas y versiones. La exportación PDF usa Microsoft Edge.
Usá una carpeta nueva para cada documento, ejecutá **docpress setup** y seguí
SKILL.md. No uses la revisión de ejemplo en otro texto. En Windows terminá acá.

## Linux y WSL

### Comprobá qué hay instalado

```sh
uname -s
command -v cli-craft
command -v docpress
git --version
rustc --version
cargo --version
cc --version
```

Para Linux y WSL usá DocPress 6.0.0 y Cli-craft 0.2.0. Necesitás Rust estable, Cargo, Git, CMake y un compilador de C. Verificá las versiones instaladas. Si ya tenés el cliente, compará su esquema con el manifiesto antes de regenerarlo. El generador protege las rutas existentes.

### Generá el cliente una vez

Desde una carpeta nueva, instalá lo que falte para tu usuario. La generación compila el proyecto independiente en `~/cli-projects/docpress-cli` y verifica el ejecutable antes de instalarlo. La skill compartida queda enlazada al repositorio. Conservá el checkout y cualquier cambio local.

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

Todos los agentes con acceso al PATH pueden usar `docpress-cli`. Enlazá la misma skill desde el directorio de cada agente que lo requiera. Para editar documentos solo necesitás el cliente generado y el motor `docpress`.

### Verificá el flujo en una carpeta vacía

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
