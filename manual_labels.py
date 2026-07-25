# -*- coding: utf-8 -*-
"""Expert (LLM/human) context-aware labels for all 374 user turns, produced by
reading each turn with its in-session neighbours. Serves two purposes:
  (1) the gold-standard labelled set for the paper's statistics, and
  (2) the validation reference for the automated classify_turns_llm.py.
Primary codes: feat fix refc test dsgn docs rel data clar meta other intr
Flags: cc(cross_cutting) ca(corrects_agent) ui(user_incorrect) rw(rework) sc(scope_change)
"""
import os, json, csv, datetime, re
from collections import Counter, defaultdict
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(RES, exist_ok=True)

PRIMARY_NAME = {"feat":"feature","fix":"fix","refc":"refactor","test":"test_qa",
    "dsgn":"design","docs":"docs","rel":"release_ops","data":"data_analysis",
    "clar":"clarification","meta":"meta_process","other":"other(image/skill)","intr":"interrupt"}

# gid -> "primary [flags...]"
L = """1 meta|2 intr|3 fix|4 feat|5 feat cc|6 fix|7 fix|8 rel|9 dsgn|10 fix|11 clar|12 feat|13 meta|
14 meta|15 data|16 fix cc|17 fix|18 feat|19 other|20 fix|21 fix|22 fix|23 intr|24 dsgn|25 clar|26 clar|
27 clar|28 fix|29 clar|30 clar|31 rel|32 clar|33 clar|34 rel|35 dsgn|36 dsgn|37 dsgn|38 feat|39 data|
40 fix ca|41 fix ca|42 fix ca|43 fix ca|44 fix ca|45 fix ca|46 fix ca|47 fix|48 feat cc|49 feat|50 dsgn|
51 clar|52 clar|53 fix ca|54 fix ca|55 feat|56 refc|57 rel|58 clar|59 fix ca|60 rel cc|61 meta|62 docs cc|
63 fix cc|64 feat|65 feat|66 clar|67 fix ca|68 clar|69 intr|70 clar|71 fix|72 feat|73 rel|74 feat|75 dsgn|
76 rel|77 feat|78 docs cc|79 docs cc|80 refc|81 meta|82 clar|83 intr|84 clar|85 clar|86 meta|87 meta|88 meta|
89 fix|90 fix|91 fix|92 fix|93 fix|94 clar|95 fix|96 fix|97 fix|98 clar|99 clar|100 fix|101 feat|102 fix ca|
103 fix ca|104 fix|105 fix ca|106 rel|107 feat cc|108 clar|109 fix cc|110 rel|111 fix ca rw|112 rel|
113 fix ca rw|114 fix|115 meta|116 fix|117 clar|118 clar|119 clar|120 rel|121 fix ca rw|122 fix ca|123 rel|
124 rel cc|125 dsgn sc|126 fix|127 feat|128 fix|129 fix ui rw|130 feat sc|131 feat|132 fix|133 fix|134 fix|
135 fix|136 fix|137 fix|138 feat|139 fix|140 fix ca|141 rel cc|142 intr|143 clar|144 rel|145 clar|146 clar|
147 feat|148 intr|149 clar|150 fix ca|151 docs|152 dsgn|153 fix|154 docs|155 other|156 clar|157 clar|158 fix|
159 clar|160 fix|161 docs cc|162 rel cc|163 docs|164 docs|165 clar|166 clar|167 docs|168 meta|169 test|
170 feat cc|171 clar|172 rel|173 rel|174 fix|175 intr|176 dsgn|177 feat|178 intr|179 clar|180 docs cc|
181 feat|182 feat|183 rel|184 fix ca|185 fix|186 dsgn|187 feat|188 dsgn|189 dsgn|190 clar|191 intr|192 clar|
193 other|194 fix|195 fix|196 fix ca|197 feat ca|198 fix ca|199 feat|200 fix|201 feat|202 other|203 fix ca|
204 other|205 fix ca|206 fix ca|207 rel cc|208 feat cc|209 meta|210 dsgn|211 meta|212 feat|213 fix ca|
214 other|215 fix|216 fix ca|217 rel cc|218 rel|219 rel|220 dsgn|221 feat|222 data|223 intr|224 clar|
225 fix ca|226 fix ca|227 feat|228 rel|229 rel|230 fix ca|231 meta|232 meta|233 dsgn|234 dsgn sc|
235 feat ca rw|236 feat|237 fix ca|238 fix ca|239 fix ca|240 fix|241 fix|242 fix ca|243 dsgn|244 rel|245 fix|
246 fix cc|247 rel cc|248 feat|249 fix ca ui|250 fix ca rw ui|251 meta|252 meta|253 data|254 fix cc|255 fix|
256 feat|257 other|258 fix|259 fix|260 fix ca|261 fix cc|262 docs cc|263 rel|264 dsgn|265 clar|266 other|
267 clar|268 intr|269 feat|270 clar|271 clar|272 fix ca|273 fix ca|274 clar|275 rel|276 feat|277 fix ca|
278 feat|279 meta|280 meta|281 intr|282 fix|283 feat|284 feat cc|285 fix|286 fix|287 rel|288 dsgn|289 fix|
290 intr|291 meta|292 dsgn|293 feat|294 feat ca|295 fix ca|296 clar|297 docs cc|298 intr|299 docs cc|
300 docs cc|301 docs cc|302 rel cc|303 meta|304 meta|305 dsgn|306 dsgn sc|307 feat ca rw|308 feat|309 fix ca|
310 fix ca|311 fix ca|312 intr|313 dsgn|314 clar|315 clar|316 clar|317 feat|318 fix sc rw|319 clar|320 fix ca|
321 fix ca|322 fix ca|323 intr|324 fix ca|325 fix ca|326 rel|327 docs|328 clar|329 fix ca|330 fix|331 docs|
332 docs cc|333 docs|334 other|335 fix|336 feat|337 feat|338 fix|339 clar|340 fix ca|341 docs|342 data|
343 docs|344 docs ca|345 clar|346 clar|347 clar|348 clar|349 rel|350 rel|351 clar|352 clar|353 clar|354 docs|
355 docs|356 docs|357 dsgn|358 docs|359 meta|360 fix ca|361 feat|362 feat cc|363 fix ca|364 fix ca rw|
365 rel cc|366 fix|367 dsgn|368 dsgn|369 feat|370 clar|371 feat|372 meta|373 meta|374 intr"""

labels = {}
for tok in re.split(r"[|\n]", L):
    tok = tok.strip()
    if not tok: continue
    parts = tok.split()
    gid = int(parts[0]); prim = parts[1]; flags = parts[2:]
    labels[gid] = (prim, flags)
assert len(labels) == 374, len(labels)

# join gid -> (session, ts, text) using same ordering as make_review (session, ts)
turns = [json.loads(l) for l in open(os.path.join(OUT, "user_turns.jsonl"), encoding="utf-8")]
turns.sort(key=lambda t: (t["session"], t["ts"]))
for gid, t in enumerate(turns, 1):
    t["gid"] = gid; t["prim"], t["flags"] = labels[gid]

def norm(s): return re.sub(r"\s+", " ", s.strip().lower())[:400]
def wk(ts):
    d = datetime.datetime.fromisoformat(ts.replace("Z","+00:00")); y,w,_ = d.isocalendar(); return f"{y}-W{w:02d}"

# dedup exact-duplicate turn text (resume copies); keep earliest ts
seen, dup = {}, 0
for t in sorted(turns, key=lambda x: x["ts"]):
    k = norm(t["text"])
    if k in seen: t["dup"] = True; dup += 1
    else: seen[k] = t["gid"]; t["dup"] = False

real = [t for t in turns if not t["dup"] and t["prim"] not in ("intr","other")]
prim_ct = Counter(t["prim"] for t in real)
flag_ct = Counter(f for t in real for f in t["flags"])
weekly = defaultdict(Counter)
for t in real:
    weekly[wk(t["ts"])][t["prim"]] += 1
    for f in t["flags"]: weekly[wk(t["ts"])]["#"+f] += 1

# prompt-free results (NO text): labelled turns
with open(os.path.join(RES, "turns_labeled.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["gid","session","ts","week","primary","flags","is_duplicate"])
    for t in turns:
        w.writerow([t["gid"], t["session"], t["ts"], wk(t["ts"]),
                    PRIMARY_NAME[t["prim"]], "|".join(t["flags"]), int(t["dup"])])
with open(os.path.join(RES, "intent_distribution.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["primary","count","pct"])
    for k,v in prim_ct.most_common(): w.writerow([PRIMARY_NAME[k], v, round(100*v/len(real),1)])
with open(os.path.join(RES, "flag_distribution.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["flag","count","pct_of_real_turns"])
    names={"cc":"cross_cutting","ca":"corrects_agent","ui":"user_incorrect","rw":"rework","sc":"scope_change"}
    for k,v in flag_ct.most_common(): w.writerow([names[k], v, round(100*v/len(real),1)])

N=len(real)
print(f"Total labelled turns: 374 | interrupts+image/skill: {sum(1 for t in turns if t['prim'] in ('intr','other'))} | exact duplicates removed: {dup}")
print(f"REAL substantive turns: {N}\n")
print("PRIMARY INTENT:")
for k,v in prim_ct.most_common(): print(f"  {PRIMARY_NAME[k]:<16}{v:>4}  {100*v/N:4.1f}%")
print("\nCROSS-CUTTING FLAGS (non-exclusive):")
names={"cc":"cross_cutting","ca":"corrects_agent","ui":"user_incorrect","rw":"rework","sc":"scope_change"}
for k,v in flag_ct.most_common(): print(f"  {names[k]:<16}{v:>4}  {100*v/N:4.1f}%")
fx=prim_ct['fix']; ft=prim_ct['feat']
print(f"\nfix:feature ratio = {fx}:{ft} = {fx/ft:.2f}")
print("\nWEEKLY feat/fix/cross_cutting/corrects_agent:")
for w_ in sorted(weekly):
    c=weekly[w_]; print(f"  {w_}: feat={c['feat']:>2} fix={c['fix']:>2} #cc={c['#cc']:>2} #ca={c['#ca']:>2}")
print(f"\nWrote prompt-free results to {RES}")
