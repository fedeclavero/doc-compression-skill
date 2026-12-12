"""Build the eight public pages from the same contract as docpress.exe."""
from html import escape
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
OUT = ROOT / "_site"
BASE = "/doc-compression-skill/"
URL = "https://fedeclavero.github.io" + BASE
REPO = "https://github.com/fedeclavero/doc-compression-skill"
RELEASE = REPO + "/releases/download/v6.0.0/"
ZIP = RELEASE + "DocPress-Windows-x64.zip"
ASSETS = BASE + "assets/"
COMMANDS = json.loads((ROOT / "core-rs/docpress.json").read_text())["commands"]
for directory in ["assets", "example"]:
    shutil.copytree(SITE / directory, OUT / directory, dirs_exist_ok=True)
for path in ["site/style.css", "site/site.js"]:
    shutil.copy(ROOT / path, OUT / "assets")
for path in ["get-started.md", "get-started.es.md", "core-rs/docpress.json", "llms.txt", "skills/docpress/SKILL.md"]:
    shutil.copy(ROOT / path, OUT)

DOWNLOAD = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v13m-6-6 6 6 6-6M3 15v6h18v-6"/></svg>'
COPY = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V3H3v12h2"/></svg>'
GITHUB = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 15 19 5M8 5h11v11M15 13v7H4V9h7"/></svg>'
PAGES = ["", "install/", "example/", "commands/"]
ES = dict(zip(COMMANDS, [
    "Mostrá las herramientas de lectura, OCR y exportación disponibles.",
    "Extraé el documento en una carpeta de proyecto nueva.",
    "Consultá el estado, las métricas y los hashes de la revisión.",
    "Listá las páginas y su cantidad de palabras.",
    "Leé el primer pasaje pendiente en contexto.",
    "Leé una página con su contexto.", "Leé un bloque con su contexto.",
    "Guardá el inventario de bloques y fragmentos protegidos en JSON.",
    "Marcá un bloque como leído sin modificarlo.",
    "Eliminá un fragmento exacto. Si se repite, indicá la aparición contando desde 1.",
    "Aplicá una lista o plan de edición. Al combinar, se reemplazan los cambios en los bloques incluidos.",
    "Indicá en un JSON qué fragmentos conservar y cómo conectarlos.",
    "Descartá las decisiones de edición de un bloque.", "Compará los cambios con el original.",
    "Agregá o actualizá una definición.", "Buscá términos y definiciones.", "Eliminá un término.",
    "Deshacé el último cambio.", "Rehacé el último cambio.", "Consultá las acciones recientes.",
    "Creá una plantilla de revisión para este plan.", "Validá las evidencias, comprobaciones y hashes de la revisión.",
    "Guardá el informe de auditoría en un archivo nuevo.",
    *[f"Exportá a {fmt} con su auditoría. La versión abreviada con cambios requiere revisión." for fmt in ["PDF","DOCX","HTML","Markdown"]],
    "Generá un PDF de prueba para revisar los cambios."
], strict=True))


def t(en, spanish):
    return spanish if lang == "es" else en


def image(name, alt):
    width, height = {"press": (1296,864), "workflow": (1410,470), "review": (900,600)}[name]
    loading = 'loading="lazy"' if name == 'workflow' else 'fetchpriority="high"'
    return f'<img class="plate" src="{ASSETS}{name}.webp" width="{width}" height="{height}" {loading} alt="{alt}">'


def button():
    return f'<a class="btn" href="{ZIP}">{DOWNLOAD}{t("Download for Windows x64","Descargar para Windows x64")}</a>'


def prompt():
    guide = t("get-started.md", "get-started.es.md")
    message = t(f"Read {URL}{guide} and set up DocPress with Cli-craft on my computer. Run the sample and reply in English.",
                f"Leé {URL}{guide} y configurá DocPress con Cli-craft en mi computadora. Probá el ejemplo y respondé en español.")
    return f"""<section class="prompt"><div class="row"><h2>{t("Paste this into your agent’s chat","Pegá esto en el chat de tu agente")}</h2>
<a href="{BASE}{guide}">{t("Read the setup guide","Leer la guía de instalación")} ↗</a></div>
<div class="row"><p id="message">{message}</p><button type="button" hidden class="btn" id="copy">{COPY}<span aria-live="polite">{t("Copy prompt","Copiar prompt")}</span></button></div></section>"""


def sample():
    return f"""<section class="sample"><div><p class="eyebrow">{t("An edit in context","Una edición en contexto")}</p>
<h2>{t("Five words the reader can skip","Cinco palabras que sobran")}</h2>
<p>{t("The aside interrupts the sentence. Remove it and the reader still knows how many maps the catalog lists and when they’re from.",
"El inciso interrumpe la oración. Si lo quitás, el lector sigue sabiendo cuántos mapas hay en el catálogo y de qué siglo son.")}</p>
<a href="{prefix}example/#files">{t("Inspect the edit and review","Ver el cambio y su revisión")} →</a></div>
<div class="sheet" lang="en"><p lang="{lang}" class="eyebrow">{t("Original · 14 words","Original · 14 palabras")}</p>
<blockquote>The catalog<del>, as we have already mentioned,</del> contains 42 maps from the nineteenth century.</blockquote><hr>
<p lang="{lang}" class="eyebrow">{t("Edited · 9 words","Edición · 9 palabras")}</p>
<blockquote>The catalog contains 42 maps from the nineteenth century.</blockquote></div></section>"""


def home():
    steps = [
        (t("Read the source","Leé el original"), t("DocPress extracts each passage. Your agent checks the text against the page.", "DocPress extrae los pasajes. Tu agente compara el texto con la página.")),
        (t("Choose the cuts","Elegí los recortes"), t("Your agent marks exact phrases to remove and records why each one can go.", "Tu agente marca frases exactas y explica por qué puede quitarlas.")),
        (t("Check the result","Revisá el resultado"), t("Compare both versions and export a new file with a record of the edits.", "Compará ambas versiones y exportá un archivo nuevo con el registro de cambios."))
    ]
    faq = [
        (t("Does DocPress shrink the file size?", "¿DocPress reduce el peso del archivo?"), t("It reduces the word count. A shorter PDF can take up more disk space if its fonts or images change.", "Reduce la cantidad de palabras. Un PDF más corto puede pesar más si cambian las fuentes o las imágenes.")),
        (t("Which documents can I use?", "¿Qué documentos puedo usar?"), t("Open PDF, DOCX, EPUB, HTML, Markdown or plain text. Export PDF, DOCX, HTML or Markdown. Check page breaks, tables and figures after export.", "Podés leer PDF, DOCX, EPUB, HTML, Markdown o texto plano. Exportá a PDF, DOCX, HTML o Markdown y revisá los saltos de página, las tablas y las figuras.")),
        (t("Who decides what to remove?", "¿Quién decide qué sacar?"), t("You and your agent do. DocPress checks the exact edits, protected spans and review evidence. Read the comparison to catch missing context or changes in meaning.", "Vos y tu agente. DocPress comprueba los cambios exactos, los fragmentos protegidos y la evidencia de revisión. Leé la comparación para detectar pérdidas de contexto o cambios de sentido.")),
        (t("Where does my text go?", "¿Dónde queda mi texto?"), t("DocPress works locally without an API key. An agent connected to a cloud model may send passages to its provider. Check its settings before sharing private documents.", "DocPress trabaja en tu equipo sin clave de API. Un agente conectado a un modelo en la nube puede enviar fragmentos a su proveedor. Revisá la configuración antes de compartir material privado."))
    ]
    return f"""<section class="hero"><div><p class="eyebrow">{t("DocPress 6 · Agent skill","DocPress 6 · Skill para agentes")}</p>
<h1>{t("Shorten a chapter without rewriting it.","Acortá un capítulo sin reescribirlo.")}</h1>
<p class="lede">{t("Give your AI agent a PDF or Word document. DocPress shows what it cuts and saves the shorter version alongside the original.", "Pasale un PDF o un archivo de Word a tu agente de IA. DocPress te muestra qué sacó y guarda la versión corta en otro archivo.")}</p>
<div class="actions">{button()}<a href="{prefix}example/">{t("See an example","Ver un ejemplo")} →</a></div></div>
{image("press",t("A hand press compressing a stack of printed pages","Prensa manual sobre una pila de páginas impresas"))}</section>
{prompt()}<section class="band"><h2>{t("From source to study copy","Del original a la copia de estudio")}</h2>
{image("workflow",t("Source pages, pencil edits and a checked book","Páginas originales, correcciones a lápiz y libro revisado"))}
<div class="steps">{''.join(f'<div><h3>{a}</h3><p>{b}</p></div>' for a,b in steps)}</div></section>
{sample()}<section class="split">{image("review","")}<div><h2>{t("Before you start","Antes de empezar")}</h2>
{''.join(f'<details><summary>{a}</summary><p>{b}</p></details>' for a,b in faq)}</div></section>"""


def install():
    return f"""<section class="intro"><div><p class="eyebrow">Windows x64 · Linux</p>
<h1>{t("Set up DocPress","Instalá DocPress")}</h1><p class="lede">{t("Use an agent with terminal access on your computer. On Windows, you can also try the sample yourself with a double-click.", "Usá un agente con acceso a la terminal de tu computadora. En Windows también podés probar el ejemplo con doble clic.")}</p></div>
{image("press","")}</section>{prompt()}<section class="manual"><h2>{t("Try the Windows sample","Probá el ejemplo en Windows")}</h2>
<div class="actions">{button()}<a href="{RELEASE}SHA256SUMS.txt">SHA-256</a></div>
<ol><li>{t("Right-click the ZIP and choose <b>Extract All</b>. Keep the tools folder next to both executables.", "Hacé clic derecho en el ZIP y elegí <b>Extraer todo</b>. Dejá la carpeta tools junto a los dos ejecutables.")}</li>
<li>{t("Open <b>Start DocPress.cmd</b>. The demo edits a temporary copy of a sample sentence. You should see 14 words become 9.", "Abrí <b>Start DocPress.cmd</b>. La demo edita una copia temporal de una oración. Vas a ver cómo pasa de 14 palabras a 9.")}</li>
<li>{t("Paste the prompt above into your agent’s chat and tell it where you extracted the ZIP. It can reuse that folder.", "Pegá el prompt de arriba en el chat de tu agente e indicá dónde extrajiste el ZIP para que use esa carpeta.")}</li></ol>
<p>{t("The portable download includes DocPress, Cli-craft, Poppler, Pandoc and Tesseract with English and Spanish OCR. PDF export uses Microsoft Edge. You don’t need Rust, Python or Word. Windows may warn you about the unsigned download.", "El ZIP portátil incluye DocPress, Cli-craft, Poppler, Pandoc y Tesseract con OCR en español e inglés. Para crear PDF usa Microsoft Edge. No necesitás Rust, Python ni Word. Windows puede mostrar un aviso porque el paquete no tiene firma digital.")}</p>
<h2>{t("Ask for a shorter copy","Pedí una copia más corta")}</h2><p>{t("Put a copy of your document in a new folder your agent can access. Try this request.", "Guardá una copia del documento en una carpeta nueva a la que pueda acceder tu agente. Probá con este pedido.")}</p>
<pre>{t("Use DocPress on chapter.pdf. Cut repetition, keep every definition and citation, and show me the changes before you export a new PDF.", "Usá DocPress con capitulo.pdf. Sacá las repeticiones, conservá las definiciones y citas, y mostrame los cambios antes de exportar un PDF nuevo.")}</pre>
<h2>Linux / WSL</h2>
<p>{t("The same agent prompt works on Linux. Building from source requires Git, Cargo, stable Rust and a linker. Check the guide for optional PDF and OCR tools.", "El mismo prompt sirve para Linux. Para compilar necesitás Git, Cargo, Rust estable y un enlazador. La guía detalla los programas opcionales para PDF y OCR.")}</p>
<a href="{BASE}{t('get-started.md','get-started.es.md')}">{t("Read the full installation guide","Leer la guía completa")} →</a></section>"""


def example():
    files = "".join(f'<a download href="{BASE}example/{f}">{f}</a>' for f in ["chapter.md","plan.json","review.json"])
    return f"""<section class="intro"><div><p class="eyebrow">{t("Worked example","Ejemplo paso a paso")}</p>
<h1>{t("What changed in the catalog?","¿Qué cambió en el catálogo?")}</h1><p class="lede">{t("An editor wants a shorter sentence. A reader still needs to know which collection it describes, how many maps it contains and their date.", "Se busca una frase más corta. El lector necesita saber de qué colección se habla, cuántos mapas contiene y de qué época son.")}</p></div>{image("review","")}</section>
{sample()}
<section class="manual" id="files"><h2>{t("Reproduce the edit","Reproducí la edición")}</h2>
<p>{t("After setup, save these three files in a new folder. Keep the original line endings. Open a terminal in that folder with DocPress and Cli-craft on PATH.", "Tras la instalación, guardá los tres archivos en una carpeta nueva. Conservá los saltos de línea. Abrí una terminal ahí con DocPress y Cli-craft en el PATH.")}</p>
<div class="files">{files}</div>
<pre>docpress setup
cli-craft app validate --manifest docpress.json --json
docpress init --source chapter.md
docpress apply --plan plan.json
docpress diff</pre>
<h3>{t("Check the reader’s answer","Comprobá la respuesta del lector")}</h3>
<p>{t("Ask how many maps the catalog contains and when they’re from. Both versions say “42 maps from the nineteenth century”. The review records this evidence. It applies only to these exact files.", "Preguntá cuántos mapas contiene el catálogo y de qué época son. Ambas versiones dicen “42 maps from the nineteenth century”. La revisión registra esa evidencia y solo sirve para estos archivos exactos.")}</p>
<pre>docpress review-submit --review review.json
docpress export-md --output short.md</pre>
<p>{t("Read short.md and short.md.audit.json. The result is specific to one sentence. Dense material may need every word. For another document, inspect the diff and fill out a fresh review template.", "Abrí short.md y short.md.audit.json. El resultado corresponde a una sola oración. Un texto denso podría necesitar cada palabra. Para otro documento, compará las versiones y completá una revisión nueva.")}</p>
<a href="{prefix}commands/#review-template">{t("Review commands","Comandos de revisión")} →</a></section>"""


def commands():
    rows = []
    for name, spec in COMMANDS.items():
        params = []
        for key, param in spec["params"].items():
            value = " | ".join(param.get("allowed", [])) or param["type"]
            if "default" in param:
                value += " = " + param["default"]
            params.append(f'<code>{key}{"*" if param.get("required") else ""} ({value})</code>')
        rows.append(f"""<article id="{name}" class="command"><h2><a href="#{name}">{name}</a></h2>
<div><p>{t(spec["summary"],ES[name])}</p>{" · ".join(params)}</div></article>""")
    return f"""<section class="reference"><p class="eyebrow">DocPress 6 · Cli-craft</p>
<h1>{t("Command reference","Referencia de comandos")}</h1>
<p class="lede">{t("Run docpress setup in an empty workspace to write the manifest. Each of its 28 commands accepts a JSON object through Cli-craft. An asterisk marks a required parameter.", "Ejecutá docpress setup en una carpeta vacía para crear el manifiesto. Cada uno de sus 28 comandos acepta un objeto JSON mediante Cli-craft. El asterisco indica un parámetro obligatorio.")}</p>
<pre>docpress setup
cli-craft app run --manifest docpress.json --command capabilities --json</pre>
<p>{t("Use relative paths. Pass arguments with --stdin or --params. Check the exit code and parse the JSON string in stdout. Add --dry-run to inspect the command before execution.", "Usá rutas relativas. Pasá los argumentos con --stdin o --params. Comprobá el código de salida e interpretá la cadena JSON de stdout. Agregá --dry-run para inspeccionar el comando antes de ejecutarlo.")}</p>
<div class="files"><a href="{BASE}docpress.json">docpress.json</a><a href="{BASE}SKILL.md">SKILL.md</a></div><br>
<label hidden>{t("Filter commands","Filtrar comandos")}<input type="search" id="filter" placeholder="export-pdf"></label>
<p hidden id="empty" role="status">{t("No matches. Try another command or parameter.","Sin resultados. Probá con otro comando o parámetro.")}</p>
{"".join(rows)}</section>"""


def page(path, name, title, desc, body):
    route = prefix + path
    url = URL + route[len(BASE):]
    english, spanish = URL + path, URL + "es/" + path
    target = OUT / route[len(BASE):] / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    urls.append(url)
    brand = f'<a class="brand" href="{prefix}"><img src="{ASSETS}favicon.svg" alt="">DocPress</a>'
    current = 'aria-current="page"'
    nav = "".join(f'<a href="{prefix}{p}" {current if p == path else ""}>{label}</a>' for p,label in zip(PAGES[1:],names[1:]))
    links = "".join(f'<a lang="{l}" href="{BASE}{sub}{path}" {current if lang==l else ""}>{l.upper()}</a>' for l,sub in [('en',''),('es','es/')])
    schema = {"@context":"https://schema.org","@graph":[
        {"@type":"TechArticle" if path else "WebPage","url":url,"name":title,"headline":title,"description":desc,
         "inLanguage":lang,"about":{"@id":URL+"#app"},"author":{"@type":"Person","name":"fedeclavero","url":"https://github.com/fedeclavero"}},
        {"@type":"SoftwareApplication","@id":URL+"#app","name":"DocPress","softwareVersion":"6.0.0",
         "applicationCategory":"UtilitiesApplication","operatingSystem":["Windows x64","Linux"],"url":URL,
         "downloadUrl":ZIP,"isAccessibleForFree":True,"offers":{"@type":"Offer","price":"0","priceCurrency":"USD"}},
        {"@type":"SoftwareSourceCode","name":"DocPress","codeRepository":REPO,"programmingLanguage":"Rust",
         "license":REPO+"/blob/master/LICENSE","targetProduct":{"@id":URL+"#app"}}]}
    target.write_text(f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{url}"><link rel="alternate" hreflang="en" href="{english}">
<link rel="alternate" hreflang="es" href="{spanish}"><link rel="alternate" hreflang="x-default" href="{english}">
<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{url}">
<meta property="og:locale" content="{t("en_US","es_AR")}"><meta property="og:site_name" content="DocPress">
<meta name="twitter:card" content="summary_large_image"><meta property="og:image" content="{URL}assets/share-{lang}.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{t('DocPress book press','Prensa de libros de DocPress')}">
<link rel="icon" href="{ASSETS}favicon.svg"><link rel="stylesheet" href="{ASSETS}style.css">
<script type="application/ld+json">{json.dumps(schema,ensure_ascii=False)}</script><script defer src="{ASSETS}site.js"></script></head>
<body><div class="wrap"><header>{brand}<div class="nav"><nav>{nav}</nav><div class="langs">{links}</div>
<a class="github" aria-label="GitHub" href="{REPO}"><span>GitHub</span>{GITHUB}</a></div></header>
<main>{body}</main><footer>{brand}<a href="{REPO}">GitHub</a><a href="{REPO}/releases/tag/v6.0.0">v6.0.0</a>
<a href="{BASE}SKILL.md">SKILL.md</a><a href="{BASE}llms.txt">llms.txt</a><a href="{REPO}/blob/master/LICENSE">MIT</a></footer></div></body></html>""",encoding="utf-8")


urls = []
for lang in ["en", "es"]:
    prefix = BASE + t("", "es/")
    names = t(["Home","Install","Example","Commands"], ["Inicio","Instalación","Ejemplo","Comandos"])
    metadata = [
        (t("DocPress | Shorten PDFs and Word documents with an AI agent","DocPress | Acortá documentos PDF y Word con tu agente de IA"),
         t("Use DocPress with Cli-craft to remove repeated passages, compare edits and export a shorter PDF, DOCX or Markdown file. Download the Windows x64 ZIP.", "Usá DocPress con Cli-craft para eliminar repeticiones, comparar cambios y exportar una versión breve en PDF, DOCX o Markdown. Descargá el ZIP para Windows x64.")),
        (t("Install DocPress on Windows x64 or Linux | Agent setup","Instalá DocPress en Windows x64 o Linux | Guía para agentes"),
         t("Copy the DocPress agent setup prompt or download the portable Windows ZIP. Run the included demo without installing Python, Rust or Microsoft Word.", "Copiá el prompt para instalar DocPress con tu agente o descargá el ZIP portátil de Windows. Probá el ejemplo sin instalar Python, Rust ni Word.")),
        (t("DocPress example | Review an extractive edit from 14 to 9 words","Ejemplo de DocPress | Revisá una edición de 14 a 9 palabras"),
         t("Reproduce one DocPress edit with the source, plan and review files. Check that the shortened sentence preserves the number of maps and their date.", "Reproducí una edición con el original, el plan y la revisión. Comprobá que el texto breve conserva la cantidad de mapas y la fecha.")),
        (t("DocPress CLI reference | Cli-craft commands and parameters","CLI de DocPress | Comandos y parámetros de Cli-craft"),
         t("Search 28 DocPress commands for extraction, OCR, exact edits, review and export. See required parameters and defaults from the Cli-craft manifest.", "Consultá los 28 comandos de DocPress para extracción, OCR, edición, revisión y exportación. Buscá parámetros y valores predeterminados del manifiesto de Cli-craft."))
    ]
    for path, label, (title, desc), content in zip(PAGES,names,metadata,[home,install,example,commands],strict=True):
        page(path,label,title,desc,content())

(OUT / "sitemap.xml").write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
    "".join(f"<url><loc>{url}</loc></url>" for url in urls) + "</urlset>")
(OUT / "llms-full.txt").write_text("\n\n".join((OUT / f).read_text() for f in ["llms.txt","get-started.md","SKILL.md","docpress.json"]))
(OUT / ".nojekyll").touch()
