import json
from pathlib import Path
root=Path(__file__).parent
rows=json.loads((root/"v3-results.json").read_text())["rows"]
# Post-run assistant review, not independently blinded. Semantically correct core answer,
# material figures consistent with reference/source, correct filing and supporting evidence.
grades=[
("correct","Operating activities correctly identified; extracted signed cash flows."),
("correct","Operating activities correctly identified; exact subtotal 1,824 in extraction trace."),
("correct","Both fiscal-year ratios and trend match reference."),
("wrong","Selected wrong segment and value."),
("abstain","No answer."),
("wrong","Explains SG&A rather than gross-margin drivers."),
("partial","Identifies employee costs but misses requested liability concentration; cites stale balance."),
("wrong","Incorrect derivative instrument and notional value."),
("wrong","Fails to compute turnover and asserts unsupported irrelevance."),
("correct","Correct entertainment category, 9% growth, gaming driver."),
("abstain","No answer."),
("correct","Decline is correct; cited statement gives 19.4% to 18.5%, a rounding difference from reference 0.8 percentage points."),
("wrong","Contradictory yes/no and wrong margin values."),
("wrong","Wrong CEO/company experience."),
("abstain","No answer."),
("abstain","No answer."),
("correct","1.3% sales growth supports not high growth; evidence page matches."),
("wrong","Returns new credit limit, not amount of increase."),
("wrong","Speculates unmentioned acquisition names."),
("abstain","No answer."),
("wrong","Quick ratio definition/result disagrees with reference; no healthy-liquidity conclusion."),
("correct","Strong first-quarter performance is the explicit driver; source supports."),
("wrong","Opposite capital-intensity conclusion."),
("answer_only","Zero matches reference, but cited page is MD&A rather than income statement; absence not established."),
("correct","Consumer Health is correct; cited filing/page matches reference."),
("wrong","Wrong segment and revenue."),
("wrong","Incorrect dividend conclusion; wrong filing."),
("wrong","Does not answer requested acceleration comparison; returns incomplete answer."),
("abstain","No answer."),
("correct","13.2 billion and correct event; cited evidence supports."),
("abstain","No answer."),
("partial","Correct decline direction but incorrect scope/counts."),
("answer_only","Packaging industry matches reference, but cited debt indenture does not establish industry; wrong filing."),
("abstain","No answer."),
("wrong","Does not provide requested operating margin comparison.")
]
assert len(grades)==len(rows)
audit=[{"id":r["id"],"group":r["group"],"grade":g,"reason":reason} for r,(g,reason) in zip(rows,grades)]
summary={}
for group in ("regression","fresh"):
 subset=[a for a in audit if a["group"]==group]; n=len(subset)
 summary[group]={"n":n,"grounded_correct":sum(a["grade"]=="correct" for a in subset),"answer_only_correct_including_grounded":sum(a["grade"] in ("correct","answer_only") for a in subset),"abstain":sum(a["grade"]=="abstain" for a in subset),"partial":sum(a["grade"]=="partial" for a in subset),"wrong":sum(a["grade"]=="wrong" for a in subset),"unsupported_answer_only":sum(a["grade"]=="answer_only" for a in subset)}
out={"scope":"post-run assistant semantic/evidence audit, subjective and not independently blinded; exact-match metric remains in v3-results.json","summary":summary,"rows":audit}
(root/"v3-semantic-audit.json").write_text(json.dumps(out,indent=2),encoding="utf8")
print(json.dumps(summary,indent=2))
