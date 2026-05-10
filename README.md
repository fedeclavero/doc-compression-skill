# Doc Compression — Academic Text Compression Skill

[![skills.sh](https://skills.sh/b/fedeclavero/doc-compression-skill)](https://skills.sh/fedeclavero/doc-compression-skill)

**Compresión textual especializada para textos académicos.** Reduce la longitud del texto eliminando redundancias, transiciones decorativas y repeticiones — preservando intactos la estructura, terminología técnica, definiciones, citas textuales, datos factuales y secuencia argumentativa del autor.

> **Compresión ≠ resumen.** Esta skill no reescribe ni parafrasea. Elimina lo sobrante. El output se lee como una versión más densa escrita por el mismo autor.

---

## 🚀 Install

```bash
npx skills add fedeclavero/doc-compression-skill
```

## ✨ What it does

- **Compresses by elimination**, not by rewriting — preserves the author's exact words
- **Specialized for academic texts**: papers, book chapters, essays, course materials, research documents
- **Smart ratio targeting**: default 70% (configurable to 50% or 30%)
- **Structure-preserving**: all headings, sections, and hierarchy stay intact
- **Citation-safe**: textual quotes, bibliographic references, and factual data are never removed
- **Batch-safe**: when processing multiple files, verifies the first result before continuing
- **Self-verifying**: counts words before and after, reports compression ratio

## 📋 Supported text types

| Type | Strategy |
|------|----------|
| **Academic-technical** | Preserves all definitions and taxonomies. Reduces illustrative examples. |
| **Academic-essayistic** | Preserves argumentative thread. Summarizes secondary quotes. |
| **Scientific divulgation** | Preserves key concepts + one example each. Removes redundant anecdotes. |
| **Mixed** | Identifies technical vs. divulgative sections, applies the right strategy to each. |

## 🔧 How it works

The skill follows a strict **6-step workflow**:

1. **Read** the full text and count words
2. **Calculate** target word count based on compression ratio
3. **Map** the conceptual structure (core ideas vs. decorative content)
4. **Compress** by elimination following a priority order — stop when ratio is reached
5. **Verify** word count, ratio, and fidelity (definitions, citations, structure)
6. **Deliver** with a compression report

### Deletion priority order

Content is removed in this strict order, stopping when the target ratio is reached:

1. Exact repetitions
2. Near-repetitions (same idea restated)
3. Redundant transitions ("as we mentioned above…")
4. Decorative intensifiers ("incredibly important")
5. Meta-commentary ("this section covers…")
6. Secondary examples (when a primary example already exists)
7. Motivational/rhetorical prose
8. Background context not needed for current section
9. Minor qualifications
10. Secondary arguments (only at ≤40% ratio)

### What is NEVER removed

- Section titles and heading hierarchy
- Main thesis of the text or chapter
- Technical definitions (exact terminology, no synonyms)
- Textual quotes from the original
- Factual data: numbers, statistics, dates, names
- Cause-effect relationships
- Author's explicit conclusions
- Code blocks, formulas, equations
- Tables and charts (structure preserved)
- Numbered steps in procedures

## 📌 Example

### ❌ Wrong — this is an abstract/rewrite:
> Education is a pillar of democratic society. According to Piaget, its goal is to form creative people. This idea remains relevant.

### ✅ Correct — this is compression by elimination:
> Education, understood as a comprehensive and permanent process, is one of the pillars on which a democratic, just and equitable society is built. Education is not limited to the transmission of formal knowledge in the classroom, but encompasses all dimensions of human development. Piaget (1970) maintained that "the main goal of education is to create people capable of doing new things and not simply repeating what other generations did." This concept remains relevant in current educational debates.

*What was removed: "without a doubt", "absolutely essential", "as we mentioned previously in earlier sections of this same document", "extraordinarily broad", "incredibly powerful", "and contemporary". What was preserved: the definition, Piaget's textual quote, the argumentative structure, the terminology.*

## 🤝 Compatibility

This skill works with any AI agent that supports the Agent Skills standard:

- ✅ Claude Code
- ✅ Antigravity
- ✅ Cursor
- ✅ Windsurf
- ✅ GitHub Copilot
- ✅ Cline
- ✅ Any agent supporting `SKILL.md`

## 📂 PDF handling

This skill operates on **extracted text**. If the input is a PDF, the agent should use its own tools or other installed skills (e.g., `pdf`, `ocr-document-processor`) to extract the text first. Text extraction is **not** this skill's responsibility — it is 100% specialized in compression.

## 📝 Language

- Output language matches input language (default)
- Respects technical terminology in any language
- If the text mixes languages, each language is preserved in context

## 📄 License

MIT — see [LICENSE](LICENSE)
