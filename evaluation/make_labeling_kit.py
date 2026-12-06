# ruff: noqa: E501  (the page below is one embedded HTML/JS string)
"""Build the one-file labeling tool a real person uses to make an independent reviewer file (US-37, REQ-AI-22).

    python -m evaluation.make_labeling_kit --output labeling-tool.html

The page holds only the 50 request prompts and the 200 listings (price, rating, size, amenities, neighborhood). It holds no
other reviewer's ranking, no adjudication, no system output and none of the generator's `synthetic_tags`, so the person
cannot be influenced by them. It works offline from a file, saves progress in the browser and exports
`reviewer_c.json` in the same format as `evaluation/templates/reviewer_*.template.json`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
SHOWN = (
    "property_id",
    "city",
    "state",
    "neighborhood",
    "property_type",
    "nightly_price",
    "rating",
    "review_count",
    "max_guests",
    "amenities",
    "outdoor_access",
)

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Benchmark labeling tool</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{font:14px/1.4 system-ui,sans-serif;margin:0;color:#222}header{padding:10px 16px;background:#f3f3f3;border-bottom:1px solid #ccc}
main{display:grid;grid-template-columns:150px 1fr 330px;gap:0;height:calc(100vh - 118px)}
aside,section{overflow:auto;padding:10px}aside{border-right:1px solid #ddd}section.rank{border-left:1px solid #ddd}
button{cursor:pointer}.req{display:block;width:100%;text-align:left;margin:2px 0;padding:4px;border:1px solid #ccc;background:#fff}
.req.on{background:#222;color:#fff}.req.done{border-left:6px solid #2a7}.prompt{font-size:16px;padding:8px;background:#fffbe6;border:1px solid #e6dc9a}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #eee;padding:3px 6px;text-align:left;vertical-align:top}
tr.pick{background:#e6f4ea}.rk li{margin:3px 0}.warn{color:#a30}.ok{color:#176}label{margin-right:12px}input[type=text]{width:180px}
</style></head><body>
<header><b>Benchmark labeling tool</b> &nbsp;
<label>Your name or id <input type="text" id="who" placeholder="e.g. your name"></label>
<label><input type="checkbox" id="own"> I am doing this myself, without an AI tool, and I have not seen anyone else's rankings</label>
<button id="exp">Export reviewer file</button> <span id="status"></span>
<div>For each request: choose exactly <b>10</b> listings and put them in order, best first. A listing that breaks something the guest
asked for (budget, guests, a named amenity, a minimum rating) belongs below one that does not. Progress is saved in this browser.</div></header>
<main><aside id="list"></aside><section id="mid"></section><section class="rank"><h3 id="rh"></h3><ol class="rk" id="rk"></ol><button id="clr">Clear this request</button></section></main>
<script>
const DATA=__DATA__;
const KEY="labeling-"+DATA.dataset_id;let st=JSON.parse(localStorage.getItem(KEY)||'{"who":"","own":false,"r":{}}');let cur=DATA.requests[0].request_id,allc=false;
const $=i=>document.getElementById(i),P=Object.fromEntries(DATA.properties.map(p=>[p.property_id,p]));
const save=()=>{st.who=$("who").value;st.own=$("own").checked;localStorage.setItem(KEY,JSON.stringify(st));status()};
const rk=id=>st.r[id]||(st.r[id]=[]),done=()=>DATA.requests.filter(r=>rk(r.request_id).length==10).length;
function status(){$("status").textContent=done()+" of "+DATA.requests.length+" requests done"}
function draw(){const q=DATA.requests.find(r=>r.request_id==cur),l=rk(cur);
$("list").innerHTML=DATA.requests.map(r=>`<button class="req ${r.request_id==cur?"on":""} ${rk(r.request_id).length==10?"done":""}" data-id="${r.request_id}">${r.request_id} (${rk(r.request_id).length}/10)</button>`).join("");
const city=DATA.requests.find(r=>r.request_id==cur).city;
const rows=DATA.properties.filter(p=>allc||p.city==city).map(p=>`<tr class="${l.includes(p.property_id)?"pick":""}"><td><button data-add="${p.property_id}" ${l.includes(p.property_id)||l.length>=10?"disabled":""}>Add</button></td><td>${p.property_id}</td><td>${p.city}</td><td>${p.neighborhood}</td><td>${p.property_type}</td><td>$${p.nightly_price}</td><td>${p.rating} (${p.review_count})</td><td>${p.max_guests}</td><td>${p.amenities.join(", ")}${p.outdoor_access?", outdoor access":""}</td></tr>`).join("");
$("mid").innerHTML=`<div class="prompt"><b>${q.request_id}</b> &middot; ${q.prompt}</div><p><label><input type="checkbox" id="allc" ${allc?"checked":""}> show listings from all cities</label></p><table><tr><th></th><th>id</th><th>city</th><th>area</th><th>type</th><th>price/night</th><th>rating (reviews)</th><th>max guests</th><th>amenities</th></tr>${rows}</table>`;
$("rh").innerHTML=`My ranking: <span class="${l.length==10?"ok":"warn"}">${l.length}/10</span>`;
$("rk").innerHTML=l.map((id,i)=>`<li>${id} <small>${P[id].neighborhood}, $${P[id].nightly_price}, ${P[id].rating}</small> <button data-up="${i}">&uarr;</button><button data-dn="${i}">&darr;</button><button data-rm="${i}">&times;</button></li>`).join("");status()}
document.addEventListener("click",e=>{const d=e.target.dataset,l=rk(cur);
if(d.id)cur=d.id;else if(d.add&&l.length<10)l.push(d.add);else if(d.rm)l.splice(+d.rm,1);
else if(d.up&&+d.up>0)[l[+d.up-1],l[+d.up]]=[l[+d.up],l[+d.up-1]];else if(d.dn&&+d.dn<l.length-1)[l[+d.dn+1],l[+d.dn]]=[l[+d.dn],l[+d.dn+1]];
else if(e.target.id=="clr"){st.r[cur]=[]}else if(e.target.id=="allc"){allc=e.target.checked}else if(e.target.id!="exp")return;
save();draw()});
$("who").addEventListener("input",save);$("own").addEventListener("change",save);
$("exp").onclick=()=>{save();const miss=DATA.requests.filter(r=>rk(r.request_id).length!=10).map(r=>r.request_id);
if(!st.who.trim())return alert("Enter your name or id first.");if(!st.own)return alert("Tick the box that says you did this yourself.");
if(miss.length)return alert("Not finished: "+miss.join(", "));
const out={schema_version:1,dataset_id:DATA.dataset_id,labeler_id:st.who.trim(),labeled_at:new Date().toISOString().replace(/\.\d+Z$/,"Z"),
labeling_method:"Independent human pass: ranked by hand in the labeling tool, no AI assistance, without seeing any other reviewer's rankings",rankings:Object.fromEntries(DATA.requests.map(r=>[r.request_id,rk(r.request_id)]))};
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:"application/json"}));a.download="reviewer_c.json";a.click()};
$("who").value=st.who;$("own").checked=st.own;draw();
</script></body></html>"""


def build() -> str:
    pool = json.loads((DATA / "property_pool.json").read_text())
    reqs = json.loads((DATA / "requests.json").read_text())
    if pool["dataset_id"] != reqs["dataset_id"]:
        raise SystemExit("property_pool.json and requests.json have different dataset ids")
    data = {
        "dataset_id": pool["dataset_id"],
        "properties": [{k: p[k] for k in SHOWN} for p in pool["properties"]],
        "requests": [
            {"request_id": r["request_id"], "prompt": r["prompt"], "city": r["constraints"]["city"]}
            for r in reqs["requests"]
        ],
    }
    return PAGE.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="where to write the HTML page")
    args = parser.parse_args()
    Path(args.output).write_text(build())
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
