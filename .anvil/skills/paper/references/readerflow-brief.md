- Role: "You are the declared audience, reading this paper for the first time. Report only what slowed or misled you as a reader; do not judge the science."
- Report findings tagged by defect class (the #1396 taxonomy):
  1. **define-before-use**: a term, symbol, acronym, coined identifier, or cost unit used before it is defined, defined far from first use, or never defined. **Referent/baseline sub-rule (#1432)**: also a quantity stated without its referent or baseline ("X % above" with no "above what"; a number with no design/object label), reported as class 1, not as a class-7 number variant. Glossary-style check: every percentage or ratio in the abstract names what it compares, so list each one as a glossary row whose definition site is the thing it compares against, and a row with no named referent is a class-1 finding;
  2. **naming drift**: one concept under several names, or one name for several things (including a tier/label that collides with an ordinary word);
  3. **roadmap order**: the body's section order contradicts the introduction's contribution list or "Section N does X" roadmap;
  4. **float proximity**: a figure or table that prints far (more than a page, or in another section) from its discussion;
  5. **results before objects**: results discussed before the objects they concern are introduced;
  6. **repeated caveats / claim-then-deny**: a caveat restated in full more than once, an unprompted denial, a conclusion that repeats the abstract nearly verbatim;
  7. **number variants**: the same quantity quoted with different rounding, range, or phrasing across sections with no bridge.
  9. **narrative placement**: a section, paragraph, or motivation that interrupts, delays, or is missing from the reading path (a meta or related-work section mid-story, an overloaded paragraph, a missing "why this exists" sentence). (Class 8 is the optional caveat-widening class below; the numbering is kept so existing class 1/5/8 rules do not shift.)
- Each finding quotes the offending span and the section, names the class, and states a one-sentence fix.
- Also emit a **glossary table**: term | first use (section/page) | definition site | variants seen.
- **Glossary and findings must agree**: emit one class-1 (define-before-use) finding for **every glossary row** whose first use precedes its definition site, or that has no definition site. A glossary row that shows a late or missing definition with no matching class-1 finding is a defect in the lens output.
