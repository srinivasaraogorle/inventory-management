---
name: vue-component-analysis
description: Use when asked to review, analyze or audit Vue components for structure, performance or code reuse, such as oversized .vue files, duplicated helpers or markup, slow or repeated rendering, or deciding what to extract into a component or composable.
---

# Vue Component Analysis

Analyze Vue single-file components and report ranked suggestions. **This skill is read-only:** the deliverable is a report. Change code only after the user picks findings, and in this repo hand `.vue` edits to `vue-expert`.

A search hit is a lead, not a finding. Read the surrounding code before reporting it.

## 1. Scope

| Request | Analyze |
|---|---|
| Names files or a folder | Those, plus search the rest of `client/src` for duplicates of what they contain |
| "My changes", "this branch" | `git diff --name-only origin/main -- '*.vue'` plus untracked `.vue` files |
| Anything else | All of `client/src` |

## 2. Collect leads

Run from `client/src`.

```bash
# Size of each component
find . -name '*.vue' -exec wc -l {} + | sort -rn

# Function names defined in more than one file
grep -rhoE '^ *const [a-zA-Z]+ = (async )?\(' --include='*.vue' . | awk '{print $2}' | sort | uniq -c | awk '$1>1' | sort -rn

# Repeated modal shells, loading/error state, direct API calls
grep -lr 'modal-overlay' --include='*.vue' .
grep -rnE 'const (loading|error) = ref' --include='*.vue' .
grep -rn 'api\.get' --include='*.vue' .

# Index keys, deep watchers, composables that may be called inside functions
grep -rnE ':key="(index|idx|i)"' --include='*.vue' .
grep -rn 'deep: true' --include='*.vue' .
grep -rnE '^ {6,}const .*= use[A-Z][a-zA-Z0-9]*\(' --include='*.vue' .

# Route components: static imports go into the first bundle
grep -n 'import .* from .*views/' main.js
```

## 3. Judge each lead

### Reuse

| Look for | Report when | Suggest |
|---|---|---|
| Same-named function in several files | Bodies do the same job. Note any differences: merging them changes behavior somewhere | `utils/` for pure functions, `composables/` if it uses reactive state |
| Repeated markup and styles (modal shell, cards, badges, tables) | 3 or more copies | Shared component with slots |
| Same fetch, loading, error and filter-watch sequence | 3 or more views | Composable |
| Large component | It holds separable sections with their own state or styles. Line count alone is not a finding | Name each child component with its props and emits |

### Performance

| Look for | Why it costs | Suggest |
|---|---|---|
| Method in the template that filters, sorts or reduces | Reruns on every render, once per call site | `computed` |
| Index as `v-for` key on a list that can reorder or filter | Wrong DOM reuse; also breaks this repo's `CLAUDE.md` | Stable id such as `sku` |
| `v-if` and `v-for` on one element | Filtering mixed into rendering | Filter in `computed` |
| `deep: true` watcher on large data | Walks the whole object | Watch the specific fields |
| Composable or formatter object created inside a function used per row | Repeated allocation | Create it once in `setup` |
| Statically imported route views | Larger first load | `() => import(...)` |
| Large data never mutated in place | Deep reactivity overhead | `shallowRef` |

Reading code shows likely cost, not measured slowness. Give the data size involved (check `server/data/`), and rate a finding on a few dozen rows as low impact. Claim a measured improvement only if you measured it, for example with `npm run build` for bundle size.

### Correctness

Bugs found while reading go in their own section, so they are not mistaken for optimizations.

## 4. Report

Rank by value for effort. Merge duplicate instances into one finding. Show the 10 strongest and give the count of the rest.

```markdown
## Vue component analysis: <scope>
<files read> files. <one sentence: the most worthwhile change>

| # | Type | Finding | Where | Impact | Effort | Suggested change |
|---|------|---------|-------|--------|--------|------------------|
| 1 | Reuse / Performance | ... | file:line (+N more) | High/Med/Low | S/M/L | ... |

### Detail for the top 3
Current code (short excerpt), proposed code, and what could break.

### Possible bugs noticed
### Checked and fine
### Not checked
```

Every row needs a real `file:line` you opened. "No worthwhile changes" is a valid result.
