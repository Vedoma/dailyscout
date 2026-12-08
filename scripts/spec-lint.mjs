#!/usr/bin/env node
// spec-lint - enforce the SDD constitution mechanically.
//
// Dependency-free. Validates the ACTIVE tree (ignores docs/**/archive/**). Prints
// findings and exits 1 on any error, 0 otherwise. Run locally (`node scripts/spec-lint.mjs`
// or the pre-commit hook) and in CI (.github/workflows/spec-lint.yml).
//
// Optional env:
//   PR_BODY   the pull-request body; when set, the Spec Reference check runs.
//
// Each check maps to a constitution.md clause; see the `clause` tag on each finding.

import { readFileSync, existsSync, readdirSync } from 'node:fs'

const errors = []
const warnings = []
const err = (clause, msg) => errors.push(`[${clause}] ${msg}`)
const warn = (clause, msg) => warnings.push(`[${clause}] ${msg}`)
const read = (p) => (existsSync(p) ? readFileSync(p, 'utf8') : null)

// A pristine scaffold is not a project yet: its spec is still the template. The
// project-level checks (mandatory documents, PR Spec Reference) only make sense once the
// repo is a real project, so they stay off in the sdd-starter repo itself and activate the
// moment docs/spec/technical-spec.md is filled in. Structural checks (ADR index, design
// tokens) run regardless.
const isScaffold = () => (read('docs/spec/technical-spec.md') || '').includes('[Product Name]')
const SCAFFOLD = isScaffold()

// ---- 1. Capabilities + process: mandatory documents present (C1) ----------------
// Read a boolean `key` under a top-level `block:` in sdd.config.yml. Hand-rolled
// because the scaffold ships no YAML dependency. Returns true / false / undefined.
function cfgFlag(cfg, block, key) {
  let inBlock = false
  for (const raw of cfg.split('\n')) {
    if (new RegExp(`^${block}:\\s*$`).test(raw)) {
      inBlock = true
      continue
    }
    if (inBlock && /^\S/.test(raw)) break // dedent to a new top-level key ends the block
    if (inBlock) {
      const m = raw.match(new RegExp(`^\\s+${key}:\\s*(true|false)\\b`))
      if (m) return m[1] === 'true'
    }
  }
  return undefined
}

function requiredDocs() {
  const cfg = read('sdd.config.yml')
  if (!cfg) {
    warn('C1', 'sdd.config.yml not found - skipping mandatory-document check')
    return []
  }
  // Core is always required; capabilities (shape) and process (planning) add to it.
  const req = new Set([
    'docs/product/brief.md',
    'docs/spec/technical-spec.md',
    'docs/plan/backlog.md',
  ])
  if (cfgFlag(cfg, 'process', 'prd')) req.add('docs/product/prd.md')
  if (cfgFlag(cfg, 'process', 'milestones')) req.add('docs/plan/milestones.md')
  if (cfgFlag(cfg, 'capabilities', 'ui')) req.add('docs/design/design.md')
  if (cfgFlag(cfg, 'capabilities', 'api')) req.add('docs/spec/api-contracts.md')
  if (cfgFlag(cfg, 'capabilities', 'data')) req.add('docs/spec/data-model.md')
  // overrides: `  <path>: required | optional`
  let inOverrides = false
  for (const raw of cfg.split('\n')) {
    if (/^overrides:\s*$/.test(raw)) {
      inOverrides = true
      continue
    }
    if (inOverrides && /^\S/.test(raw)) break
    if (inOverrides) {
      const m = raw.match(/^\s+([^\s:]+):\s*(required|optional)\b/)
      if (m) m[2] === 'required' ? req.add(m[1]) : req.delete(m[1])
    }
  }
  return [...req]
}
if (!SCAFFOLD)
  for (const doc of requiredDocs()) {
    if (!existsSync(doc)) err('C1', `required document missing (per sdd.config.yml): ${doc}`)
  }

// ---- 2. Backlog tasks: Spec Reference + >=2 acceptance criteria (C1, C5) ----------
function lintTaskFile(path) {
  const txt = read(path)
  if (!txt) return
  // Skip an unedited scaffold template - checks activate once it is filled in.
  if (txt.includes('[Product Name]') || txt.includes('[Task Title]')) return
  // Split into TASK blocks by the "### TASK-" heading.
  const blocks = txt.split(/^### /m).filter((b) => /^TASK-/.test(b))
  for (const b of blocks) {
    const id = (b.match(/^(TASK-[\w-]+)/) || [])[1] || '(unnamed task)'
    const specRef = b.match(/\*\*Spec Reference\*\*\s*\|\s*(.+)/) || b.match(/Spec Reference[:|]\s*(.+)/)
    const refVal = specRef ? specRef[1].trim() : ''
    if (!refVal || /^[-—\s]*$/.test(refVal) || /section\(s\) from/i.test(refVal) || refVal.includes('[')) {
      err('C1', `${path}: ${id} has no filled Spec Reference`)
    }
    const acCount = (b.match(/^\s*-\s*\[[ x]\]/gm) || []).length
    if (acCount < 2) err('C5', `${path}: ${id} has ${acCount} acceptance criteria (need >=2)`)
  }
}
lintTaskFile('docs/plan/backlog.md')
for (const dir of activeChangeDirs()) lintTaskFile(`${dir}/tasks.md`)

function activeChangeDirs() {
  const base = 'docs/changes'
  if (!existsSync(base)) return []
  return readdirSync(base, { withFileTypes: true })
    .filter((d) => d.isDirectory() && d.name !== 'archive' && !d.name.includes('0000-template'))
    .map((d) => `${base}/${d.name}`)
}

// ---- 3. ADR index consistency: files <-> README registry (C4, C8) ----------------
function lintAdrIndex() {
  const dir = 'docs/adr'
  if (!existsSync(dir)) return
  const readme = read(`${dir}/README.md`) || ''
  // Daily Scout numbers ADRs `NNNN-title.md` (established before this scaffold was
  // adopted; ADR-0001..0009 are accepted and therefore immutable, so the linter is
  // adapted to the repository rather than the other way round). The upstream
  // `ADR-NNNN-title.md` form is accepted too, for ADRs authored from the template.
  const files = readdirSync(dir).filter(
    (f) => /^(ADR-)?\d{4}-.*\.md$/.test(f) && !/^(ADR-)?0000-template\.md$/.test(f)
  )
  for (const f of files) {
    const id = f.match(/^(?:ADR-)?(\d{4})/)[1]
    if (!readme.includes(id)) err('C4', `docs/adr/README.md is missing a registry row for ${id} (${f})`)
  }
}
lintAdrIndex()

// ---- 4. PR carries a filled Spec Reference (C1) -----------------------------------
if (!SCAFFOLD && process.env.PR_BODY != null) {
  const body = process.env.PR_BODY
  const m = body.match(/\*\*Spec Reference\*\*\s*\|\s*(.+)/)
  const val = m ? m[1].trim() : ''
  if (!val || /section\(s\) from technical-spec/i.test(val) || val === '§[section(s) from technical-spec.md — required]') {
    err('C1', 'the PR body has no filled Spec Reference (see the PR template)')
  }
}

// ---- 5. Design anti-patterns: no hardcoded colors in src/ when a UI project (C2) --
function lintDesignTokens() {
  const cfg = read('sdd.config.yml') || ''
  if (cfgFlag(cfg, 'capabilities', 'ui') !== true) return
  if (!existsSync('src')) return
  const hex = /#[0-9a-fA-F]{6}\b/
  const walk = (d) => {
    for (const e of readdirSync(d, { withFileTypes: true })) {
      const p = `${d}/${e.name}`
      if (e.isDirectory()) walk(p)
      else if (/\.(css|scss|ts|tsx|js|jsx|vue|svelte)$/.test(e.name)) {
        const t = read(p) || ''
        if (hex.test(t)) warn('C2', `${p}: hardcoded hex color - reference a design token (docs/design/design.md §2)`)
      }
    }
  }
  walk('src')
}
lintDesignTokens()

// ---- 6. Behavioural spec present when the project has user-facing behaviour (C10) ---
// When capabilities.behavior is on, the accepted behaviour must exist as concrete examples:
// at least one real .feature under docs/spec/behavior/ (Gherkin is the default format
// contract). This gate checks the DISCIPLINE - that an accepted example exists and traces -
// not the syntax; it does not validate Gherkin grammar. The shipped example template is
// ignored. A scenario with no @AC- trace tag (the stable id the spec and backlog tasks
// cite) is a warning, not a hard error, so tag parsing can never block a merge on an edge case.
const isFeatureTemplate = (t) => t.includes('# TEMPLATE - copy this') || t.includes('# TEMPLATE — copy this')
function lintBehaviourSpec() {
  const cfg = read('sdd.config.yml') || ''
  if (cfgFlag(cfg, 'capabilities', 'behavior') !== true) return
  const dir = 'docs/spec/behavior'
  const features = existsSync(dir)
    ? readdirSync(dir)
        .filter((f) => f.endsWith('.feature'))
        .map((f) => ({ path: `${dir}/${f}`, txt: read(`${dir}/${f}`) || '' }))
        .filter((f) => !isFeatureTemplate(f.txt))
    : []
  if (features.length === 0) {
    err('C10', `capabilities.behavior is on but no behavioural scenarios exist - add ${dir}/<capability>.feature (see ${dir}/README.md)`)
    return
  }
  for (const f of features) {
    const scenarios = (f.txt.match(/^\s*Scenario(?: Outline)?:/gm) || []).length
    const acTags = (f.txt.match(/@AC-[\w.-]+/g) || []).length
    if (scenarios === 0) warn('C10', `${f.path}: no Scenario found`)
    else if (acTags === 0) warn('C10', `${f.path}: scenarios have no @AC- trace tag (the id the spec and tasks cite)`)
  }
}
if (!SCAFFOLD) lintBehaviourSpec()

// ---- 7. Behavioural traceability: task citations resolve to real scenarios (C10) ---
// The @AC- ids a backlog task cites must point at scenarios that actually exist (traceability
// flows outward: a task cites a scenario, the scenario is the anchor). A dangling citation -
// a task pointing at an @AC- no scenario defines - is an ERROR: the trace is broken, usually a
// typo or a scenario renamed/removed without updating the task. Behavioural scenarios that no
// task cites are a WARNING, not an error: it may just mean planning is not done yet. Runs only
// on a genuinely filled backlog (template placeholders still present -> skipped), so a
// half-scaffolded project is never blocked by its own template's illustrative @AC- ids.
function lintBehaviourCoverage() {
  const cfg = read('sdd.config.yml') || ''
  if (cfgFlag(cfg, 'capabilities', 'behavior') !== true) return
  const backlog = read('docs/plan/backlog.md')
  if (!backlog || backlog.includes('[Product Name]') || backlog.includes('[Task Title]')) return
  const dir = 'docs/spec/behavior'
  if (!existsSync(dir)) return
  // Defined ids: @AC- tags on real Gherkin tag lines (a line starting with @, not a comment)
  // in non-template .feature files, walked recursively but skipping any archive/ tree.
  const defined = new Set()
  const walk = (d) => {
    for (const entry of readdirSync(d, { withFileTypes: true })) {
      if (entry.name === 'archive') continue
      const p = `${d}/${entry.name}`
      if (entry.isDirectory()) walk(p)
      else if (entry.name.endsWith('.feature')) {
        const txt = read(p) || ''
        if (isFeatureTemplate(txt)) continue
        for (const line of txt.split('\n')) {
          if (/^\s*@/.test(line)) for (const m of line.match(/@AC-[\w.-]+/g) || []) defined.add(m)
        }
      }
    }
  }
  walk(dir)
  if (defined.size === 0) return // lintBehaviourSpec already reports "no scenarios exist"
  const cited = [...new Set(backlog.match(/@AC-[\w.-]+/g) || [])]
  for (const id of cited.filter((id) => !defined.has(id)))
    err('C10', `docs/plan/backlog.md cites ${id}, but no scenario under ${dir}/ defines it (dangling trace - fix the id, or add/restore the scenario)`)
  if (cited.length === 0)
    warn('C10', `behavioural scenarios exist but no backlog task cites an @AC- id - a specified behaviour that nothing plans to build (or planning is not done yet)`)
}
if (!SCAFFOLD) lintBehaviourCoverage()

// ---- 8. Version records: Revision History and SPEC_VERSION.md agree (C3) ----------
// Ported from sdd-starter v0.2.0, without its process.mode switch: every amendment here
// bumps both records in the same PR (SPEC_VERSION.md, "Amendment Process"), so a mismatch
// is always an error - it means an amendment skipped a step.
const cellText = (s) => (s || '').replace(/[*`]/g, '').trim()

// Every row of every Markdown table in `md` whose header has all of `columns`, as an object
// keyed by lower-cased header text (emphasis and code marks dropped, so **Status** is status).
function tableRows(md, columns) {
  const rows = []
  let header = null
  for (const line of md.replace(/\r\n/g, '\n').split('\n')) {
    if (!line.trim().startsWith('|')) {
      header = null
      continue
    }
    const cells = line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim())
    if (!header) {
      header = cells.map((c) => cellText(c).toLowerCase())
      continue
    }
    if (cells.every((c) => /^:?-+:?$/.test(c))) continue
    if (columns.every((c) => header.includes(c)))
      rows.push(Object.fromEntries(header.map((h, i) => [h, cells[i] ?? ''])))
  }
  return rows
}

// The lines under the first heading whose text matches `re`, up to the next heading.
function sectionBody(md, re) {
  const lines = md.replace(/\r\n/g, '\n').split('\n')
  const start = lines.findIndex((l) => {
    const h = l.match(/^#{1,6}\s+(.*?)(?:\s+#+)?\s*$/)
    return h && re.test(h[1])
  })
  if (start === -1) return ''
  const end = lines.findIndex((l, i) => i > start && /^#{1,6}\s/.test(l))
  return lines.slice(start + 1, end === -1 ? undefined : end).join('\n')
}

// A version cell as a dotted number ("v1.2" -> "1.2"), or null when it is something else.
const parseVersion = (s) => {
  const v = cellText(s).replace(/^v(?=\d)/i, '')
  return /^\d+(\.\d+)*$/.test(v) ? v : null
}
function compareVersions(a, b) {
  const x = a.split('.').map(Number)
  const y = b.split('.').map(Number)
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const d = (x[i] || 0) - (y[i] || 0)
    if (d) return d
  }
  return 0
}
const currentSpecVersion = (log) => {
  const row = tableRows(log, ['field', 'value']).find((r) => /^spec version$/i.test(cellText(r.field)))
  return row ? parseVersion(row.value) : null
}

function lintVersionRecords() {
  const spec = read('docs/spec/technical-spec.md')
  if (!spec) return // section 1 reports a missing required spec
  const log = read('SPEC_VERSION.md')
  if (!log) return err('C3', 'SPEC_VERSION.md is missing')
  const history = tableRows(sectionBody(spec, /^(?:\d+(?:\.\d+)*[.)]?\s+)?revision history$/i), ['version'])
    .map((r) => cellText(r.version))
    .filter(Boolean)
  if (!history.length)
    return err('C3', 'docs/spec/technical-spec.md has no "## Revision History" section with a Version table, or no rows in it')
  const unparsed = history.filter((v) => !parseVersion(v))
  if (unparsed.length)
    return err('C3', `docs/spec/technical-spec.md Revision History has ${unparsed.map((v) => `"${v}"`).join(', ')} - write versions as dotted numbers (1.2)`)
  const newest = history.map(parseVersion).sort(compareVersions).pop()
  const current = currentSpecVersion(log)
  if (!current) return err('C3', 'SPEC_VERSION.md has no dotted-number "Spec Version" row in its Current Version table')
  if (compareVersions(newest, current) !== 0)
    err(
      'C3',
      `docs/spec/technical-spec.md Revision History is at ${newest}, but SPEC_VERSION.md Current Version is ${current} - every amendment bumps both in the same PR`
    )
  const header = (spec.match(/\*\*Version:\*\*\s*v?([\d.]+\d)/) || [])[1]
  if (header && compareVersions(header, current) !== 0)
    err('C3', `docs/spec/technical-spec.md header says Version ${header}, but SPEC_VERSION.md Current Version is ${current}`)
  // The plan documents state which spec version they were planned against; a stale one
  // reads as a plan for an older spec (#246).
  for (const path of ['docs/plan/milestones.md', 'docs/plan/backlog.md']) {
    const cited = ((read(path) || '').match(/\*\*Spec Version:\*\*\s*v?([\d.]+\d)/) || [])[1]
    if (cited && compareVersions(cited, current) !== 0)
      err('C3', `${path} header says Spec Version ${cited}, but SPEC_VERSION.md Current Version is ${current}`)
  }
}
if (!SCAFFOLD) lintVersionRecords()

// ---- 9. Change registry: CHANGE-NNNN naming + a matching row per change (C3, C8) ----
// Ported from sdd-starter v0.2.0. A change is docs/changes/CHANGE-NNNN-slug/ (the slug is
// this repository's convention, as `NNNN-title.md` is for ADRs; upstream accepts the bare
// form, which is allowed too) and has a row in docs/changes/README.md whose Status matches
// its proposal.md. A row whose directory is gone means a change was deleted rather than
// archived (C8). Structural, so it runs in scaffold mode too.
const CHANGE_DIR = /^CHANGE-(\d{4})(-[a-z0-9]+(?:-[a-z0-9]+)*)?$/
const changeId = (name) => `CHANGE-${name.match(CHANGE_DIR)[1]}`

// The first `**Status:** <word>` in a document - its header block - e.g. "Draft".
const docStatus = (txt) => ((txt || '').match(/\*\*Status:\*\*\s*([A-Za-z]+)/) || [])[1]

// Change directories: active (docs/changes/) and delivered (docs/changes/archive/). The
// shipped template is not a change.
function changeDirs() {
  const list = (base, archived) =>
    existsSync(base)
      ? readdirSync(base, { withFileTypes: true })
          .filter((d) => d.isDirectory() && d.name.startsWith('CHANGE-') && d.name !== 'CHANGE-0000-template')
          .map((d) => ({ name: d.name, path: `${base}/${d.name}`, archived }))
      : []
  return [...list('docs/changes', false), ...list('docs/changes/archive', true)]
}

function lintChangeRegistry() {
  for (const base of ['docs/changes', 'docs/changes/archive'])
    for (const d of existsSync(base) ? readdirSync(base, { withFileTypes: true }) : [])
      if (d.isDirectory() && !d.name.startsWith('CHANGE-') && !d.name.startsWith('.') && !(base === 'docs/changes' && d.name === 'archive'))
        err('C3', `${base}/${d.name} is not a change directory - name it CHANGE-NNNN-slug or move it out of docs/changes/`)
  const changes = changeDirs()
  const rows = tableRows(read('docs/changes/README.md') || '', ['id', 'status'])
  const seen = new Map() // id -> path
  for (const c of changes) {
    if (!CHANGE_DIR.test(c.name)) {
      err('C3', `${c.path} is not named CHANGE-NNNN-slug - a change takes the next free four-digit number, never an issue or pull-request number`)
      continue
    }
    const id = changeId(c.name)
    if (seen.has(id)) err('C3', `${c.path} and ${seen.get(id)} share ${id} - each change takes its own number`)
    seen.set(id, c.path)
    const row = rows.find((r) => new RegExp(`\\b${id}\\b`).test(r.id))
    if (!row) {
      err('C3', `docs/changes/README.md is missing a registry row for ${id} (${c.path})`)
      continue
    }
    const status = docStatus(read(`${c.path}/proposal.md`))
    if (!status) {
      err('C3', `${c.path}/proposal.md has no **Status:** - the registry check reads it from there`)
      continue
    }
    if (cellText(row.status).toLowerCase() !== status.toLowerCase())
      err('C3', `docs/changes/README.md lists ${id} as "${cellText(row.status)}", but ${c.path}/proposal.md says "${status}" - update the registry row`)
  }
  const listed = new Set()
  for (const r of rows) {
    const id = (r.id.match(/\bCHANGE-\w+/i) || [])[0]
    if (!id || id === 'CHANGE-0000') continue
    if (!/^CHANGE-\d{4}$/.test(id)) {
      err('C3', `docs/changes/README.md has a row for "${id}" - registry IDs are CHANGE-NNNN, four digits`)
      continue
    }
    if (listed.has(id)) err('C3', `docs/changes/README.md lists ${id} more than once - keep one row per change`)
    else if (!seen.has(id))
      err('C8', `docs/changes/README.md lists ${id}, but no docs/changes/${id}-* or docs/changes/archive/${id}-* exists - changes are archived, never deleted`)
    listed.add(id)
  }
}
lintChangeRegistry()

// ---- 10. Change lifecycle: a delivered change is archived and recorded (C3, C8) ------
// Ported from sdd-starter v0.2.0 (its static half; the per-PR diff half needs the changed
// file list in CI). Proposed -> Accepted -> Delivered. A Delivered change may not sit outside
// archive/; an archived change must be Delivered and cited by a SPEC_VERSION.md Changelog
// row. Every task box ticked on a change still active only warns - "Delivered" is
// self-declared, so that is a hint, not proof.
function lintChangeLifecycle() {
  const changelog = tableRows(sectionBody(read('SPEC_VERSION.md') || '', /changelog/i), ['version'])
  const cited = (id) => changelog.some((r) => new RegExp(`\\b${id}\\b`).test(Object.values(r).join(' | ')))
  for (const c of changeDirs()) {
    if (!CHANGE_DIR.test(c.name)) continue // section 9 reports the name
    const id = changeId(c.name)
    const status = docStatus(read(`${c.path}/proposal.md`))
    if (!status) continue // section 9 reports the missing Status
    const delivered = /^(delivered|archived)$/i.test(status)
    const boxes = [...(read(`${c.path}/tasks.md`) || '').matchAll(/^\s*-\s*\[([ xX])\]/gm)].map((m) => m[1] !== ' ')
    if (!c.archived && !delivered && boxes.length && boxes.every(Boolean))
      warn('C3', `${c.path}: every task box in tasks.md is ticked, but the change is still ${status} - if it has shipped, deliver it (fold the delta, bump SPEC_VERSION.md, archive)`)
    if (!c.archived && delivered)
      err('C8', `${c.path} is ${status} but still sits outside docs/changes/archive/ - move it there in the PR that delivers it`)
    if (c.archived && !delivered)
      err('C8', `${c.path} is archived, but its proposal.md says "${status}" - only a Delivered change is archived`)
    if (c.archived && !cited(id))
      err('C3', `${c.path} is archived, but SPEC_VERSION.md has no Changelog row referencing ${id} - delivery records its amendment there`)
  }
}
lintChangeLifecycle()

// ---- report ----------------------------------------------------------------------
if (SCAFFOLD)
  console.log(
    'note    scaffold mode: docs/spec/technical-spec.md is still the template, so project-level checks (mandatory docs, PR Spec Reference) are skipped until it is filled in.'
  )
for (const w of warnings) console.log(`warning ${w}`)
for (const e of errors) console.log(`error   ${e}`)
if (errors.length) {
  console.log(`\nspec-lint: ${errors.length} error(s), ${warnings.length} warning(s)`)
  process.exit(1)
}
console.log(`spec-lint: passed (${warnings.length} warning(s))`)
