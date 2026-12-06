# ruff: noqa: E501  (the page below is one embedded HTML/JS string)
"""Build the one-file sheet the adjudicator uses to make `adjudication.json` from two reviewers' files.

    python -m evaluation.make_adjudication_sheet --reviewer-1 evaluation/labels/incoming/reviewer_c.json \
        --reviewer-2 evaluation/labels/reviewer_b.json --output adjudication-sheet.html

For each request the page shows both reviewers' top ten side by side with the listing facts, marks which reviewer chose
which listing, and lets the adjudicator tick the relevant listings (1 to 10), pick the top choice and write a note. It
exports `adjudication.json` in the format of `evaluation/templates/adjudication.template.json`. It decides nothing itself.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.make_labeling_kit import DATA, SHOWN

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Adjudication sheet</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{font:14px/1.4 system-ui,sans-serif;margin:0;color:#222}header{padding:10px 16px;background:#f3f3f3;border-bottom:1px solid #ccc}
main{display:grid;grid-template-columns:170px 1fr;height:calc(100vh - 120px)}aside,section{overflow:auto;padding:10px}aside{border-right:1px solid #ddd}
button{cursor:pointer}.req{display:block;width:100%;text-align:left;margin:2px 0;padding:4px;border:1px solid #ccc;background:#fff}
.req.on{background:#222;color:#fff}.req.done{border-left:6px solid #2a7}.prompt{font-size:16px;padding:8px;background:#fffbe6;border:1px solid #e6dc9a}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #eee;padding:3px 6px;text-align:left;vertical-align:top}
tr.rel{background:#e6f4ea}.both{color:#176}.one{color:#a30}textarea{width:100%;height:60px}.warn{color:#a30}
</style></head><body>
<header><b>Adjudication sheet</b> &nbsp; <label>Your name or id <input type="text" id="who" placeholder="e.g. your name"></label>
<button id="exp">Export adjudication.json</button> <span id="status"></span>
<div>For each request tick every listing that really is relevant (1 to 10), choose the one best choice, and explain where the two reviewers differ.
Both reviewers' picks are shown with their rank. You may add a listing neither chose. Progress is saved in this browser.</div></header>
<main><aside id="list"></aside><section id="mid"></section></main>
<script>
const DATA=__DATA__;const KEY="adjudication-"+DATA.dataset_id;
let st=JSON.parse(localStorage.getItem(KEY)||'{"who":"","r":{}}'),cur=DATA.requests[0].request_id,more=false;
const $=i=>document.getElementById(i),P=Object.fromEntries(DATA.properties.map(p=>[p.property_id,p])),R=DATA.reviewers;
const ent=id=>st.r[id]||(st.r[id]={rel:[],top:"",note:""}),ok=id=>{const e=ent(id);return e.rel.length>=1&&e.rel.length<=10&&e.rel.includes(e.top)&&(!differ(id)||e.note.trim())};
const differ=id=>{const a=R[0].rankings[id],b=R[1].rankings[id];return a.length!=b.length||a.some(x=>!b.includes(x))};
const save=()=>{st.who=$("who").value;localStorage.setItem(KEY,JSON.stringify(st));$("status").textContent=DATA.requests.filter(r=>ok(r.request_id)).length+" of "+DATA.requests.length+" requests done"};
function draw(){const q=DATA.requests.find(r=>r.request_id==cur),e=ent(cur);
$("list").innerHTML=DATA.requests.map(r=>`<button class="req ${r.request_id==cur?"on":""} ${ok(r.request_id)?"done":""}" data-id="${r.request_id}">${r.request_id}${differ(r.request_id)?" *":""}</button>`).join("")+"<p><small>* the two top tens differ</small></p>";
const ids=[...new Set([...R[0].rankings[cur],...R[1].rankings[cur],...e.rel,...(more?DATA.properties.filter(p=>p.city==q.city).map(p=>p.property_id):[])])];
const rows=ids.map(id=>{const p=P[id],a=R[0].rankings[cur].indexOf(id),b=R[1].rankings[cur].indexOf(id);
const by=[a>=0?R[0].labeler+" #"+(a+1):"",b>=0?R[1].labeler+" #"+(b+1):""].filter(Boolean);
return `<tr class="${e.rel.includes(id)?"rel":""}"><td><input type="checkbox" data-rel="${id}" ${e.rel.includes(id)?"checked":""}></td><td><input type="radio" name="top" data-top="${id}" ${e.top==id?"checked":""} ${e.rel.includes(id)?"":"disabled"}></td><td>${id}</td><td class="${by.length==2?"both":"one"}">${by.join(" · ")||"neither"}</td><td>${p.neighborhood}</td><td>${p.property_type}</td><td>$${p.nightly_price}</td><td>${p.rating} (${p.review_count})</td><td>${p.max_guests}</td><td>${p.amenities.join(", ")}${p.outdoor_access?", outdoor access":""}</td></tr>`}).join("");
$("mid").innerHTML=`<div class="prompt"><b>${q.request_id}</b> &middot; ${q.prompt}</div><p>Relevant: <b class="${e.rel.length>=1&&e.rel.length<=10?"":"warn"}">${e.rel.length}</b> (1 to 10). Top choice: <b>${e.top||"not chosen"}</b>. <label><input type="checkbox" id="more" ${more?"checked":""}> show every listing in ${q.city}</label></p>
<table><tr><th>relevant</th><th>top</th><th>id</th><th>chosen by</th><th>area</th><th>type</th><th>price</th><th>rating</th><th>guests</th><th>amenities</th></tr>${rows}</table>
<p>Note ${differ(cur)?"<b class='warn'>(required: the reviewers differ)</b>":"(optional)"}</p><textarea id="note">${e.note}</textarea>`;
$("note").oninput=ev=>{e.note=ev.target.value;save()};save()}
document.addEventListener("click",ev=>{const d=ev.target.dataset,e=ent(cur);
if(d.id)cur=d.id;else if(d.rel!==undefined){if(ev.target.checked){if(e.rel.length<10)e.rel.push(d.rel);else{ev.target.checked=false;return}}else{e.rel=e.rel.filter(x=>x!=d.rel);if(e.top==d.rel)e.top=""}}
else if(d.top!==undefined)e.top=d.top;else if(ev.target.id=="more")more=ev.target.checked;else return;save();draw()});
$("who").addEventListener("input",save);
$("exp").onclick=()=>{save();if(!st.who.trim())return alert("Enter your name or id first.");
const bad=DATA.requests.filter(r=>!ok(r.request_id)).map(r=>r.request_id);if(bad.length)return alert("Not finished: "+bad.join(", "));
const now=new Date().toISOString().replace(/\.\d+Z$/,"Z");if(now<=DATA.latest_label_at)return alert("This computer's clock is earlier than the reviewers' files; fix the clock.");
const out={schema_version:1,dataset_id:DATA.dataset_id,adjudicator_id:st.who.trim(),adjudicated_at:now,requests:Object.fromEntries(DATA.requests.map(r=>[r.request_id,{relevant_property_ids:ent(r.request_id).rel,top_choice_property_id:ent(r.request_id).top,note:ent(r.request_id).note.trim()}]))};
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:"application/json"}));a.download="adjudication.json";a.click()};
$("who").value=st.who;draw();
</script></body></html>"""


def build(reviewer_1: Path, reviewer_2: Path) -> str:
    pool = json.loads((DATA / "property_pool.json").read_text())
    reqs = json.loads((DATA / "requests.json").read_text())
    files = [json.loads(p.read_text()) for p in (reviewer_1, reviewer_2)]
    for f in files:
        if f["dataset_id"] != pool["dataset_id"]:
            raise SystemExit(f"{f['labeler_id']}: dataset id does not match the pool")
    if files[0]["labeler_id"] == files[1]["labeler_id"]:
        raise SystemExit("The two reviewers must have different labeler ids")
    data = {
        "dataset_id": pool["dataset_id"],
        "latest_label_at": max(f["labeled_at"] for f in files),
        "properties": [{k: p[k] for k in SHOWN} for p in pool["properties"]],
        "requests": [
            {"request_id": r["request_id"], "prompt": r["prompt"], "city": r["constraints"]["city"]}
            for r in reqs["requests"]
        ],
        "reviewers": [{"labeler": f["labeler_id"], "rankings": f["rankings"]} for f in files],
    }
    return PAGE.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewer-1", type=Path, required=True)
    parser.add_argument("--reviewer-2", type=Path, required=True)
    parser.add_argument("--output", required=True, help="where to write the HTML page")
    args = parser.parse_args()
    Path(args.output).write_text(build(args.reviewer_1, args.reviewer_2))
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
