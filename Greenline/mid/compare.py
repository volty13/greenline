"""Offline matched-camera viewer, using the existing Greenline visual design."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
# Filename, short name, accessible image description
MAP=[
    ('mid','Courtyard','The full courtyard from the original Greenline camera'),
    ('midmirror','Other side','The reverse angle from the opposite observatory'),
    ('playmid','First person','The playable view of mid with the Soldier HUD'),
    ('glazing','Bamboo','The glazed garden above the walkway'),
    ('bamboo','Corner bay','The wraparound glass and planting on the corner'),
    ('north','Tree line','Limestone and trees beyond the grass'),
    ('bluhut','Small window','A recessed planted window at the capture point'),
    ('south','Lawn','Grass around the boulders and the southern approach'),
    ('capture','Capture pad','The route through the center of the containers'),
]
# Earlier local builds used only for the matched before and after comparisons.
FIXES=[
    ('atrium','Observatory','Curved window with the projecting fins removed','mid05'),
    ('atriumblue','Other dome','The second dome and its planted bay','mid05'),
    ('strip','Lime stripe','The continuous stripe beneath the gallery','mid06'),
    ('balcony','Walkway','The white supports end clear of the glass','mid05'),
    ('deck','Landing','Sunlight from the canopy and handrail on the landing','mid06'),
    ('point','Point shadows','The capture pad and the shadow from the containers','mid05'),
    ('mid','First preview','The mid preview in the public README and the current courtyard','mid04'),
]
RECENT=[
    ('freight','Cargo','The leaf emblem and the continuous stripe across the stacked containers','freight09'),
    ('endcap','Cargo doors','The numbered doors and locking hardware facing the main approach','freight09'),
    ('center','Dome light','The centered light and bamboo planter looking straight through the glass','freight09'),
    ('atrium','Dome','A single recessed light over a bamboo planter inside the tower','mid09'),
    ('glazing','Long gallery','A deeper room with one row of three ceiling lights','mid09'),
    ('bamboo','Corner bay','The continuous room around the corner of the building','mid09'),
    ('runred','Paving','Matte paving between the stairs and the exit to second','midwalk09'),
    ('lipred','RED ramp','The alignment of the paving on the RED slope','midwalk09'),
    ('lipblu','BLU ramp','The BLU slope and passing shadow at the foot of the ramp','midwalk09'),
    ('tipblu','Roof corner','The seam at the right corner of the overhang and its shadow','midwalk09'),
    ('eaveblu','Long shutter','The canopy and railing shadows on the long metal roof','midwalk09'),
    ('north','Point hut','The underside of the overhang beside the point','mid09'),
]

def page():
    source=(ROOT/'proof/Compare.html').read_text(encoding='utf-8')
    top=source[:source.index('      <div class="compare" id="shadows" hidden>')]
    top=top.replace('Greenline · Process F12','Greenline · Process F12 mid')
    top=top.replace('<span>Last point</span>','<span>Mid</span>')
    top=top.replace('>Map views<','>Courtyard<').replace('>Latest fixes<','>Earlier fixes<')
    top=top.replace('<button id="latest"','''<button id="recent" aria-pressed="false" aria-controls="shots">Latest changes</button>
      <button id="latest"''')
    top=top.replace('views/wideview.png','views/mid.png')
    top=top.replace('Greenline in TF2 seen from the entrance to last','Greenline at Process mid in Team Fortress 2')
    top=top.replace('views/stock.png','views/mid_stock.png')
    top=top.replace('</style>', '''
  .actions { flex-wrap: wrap }
  #reference, #shot { object-fit: cover }
  #stage[data-repair] .grip { top: 72% }
  @media (max-width: 965px) { .sections button { padding-inline: .62em } }
  @media (max-width: 860px) {
    header { flex-wrap: wrap; row-gap: 8px }
    .sections { order: 3; width: 100%; margin: 0 }
    .sections button { flex: 1 }
  }
  @media (min-width:701px) and (max-width:860px), (min-width:701px) and (max-height:520px) {
    #shots { grid-template-columns: repeat(auto-fit,minmax(94px,1fr)) }
  }
  @media (max-width: 700px) {
    .switch button { padding-inline: .62em }
    .actions { font-size: 12px }
    .actions .open span { font-size: 0 }
    .actions .open span::after { content: "Open"; font-size: 12px }
  }
  @media (max-width: 389px) {
    .sections { font-size:12px }
    .switch button { padding-inline:.36em }
  }
</style>''')
    end=source[source.index('      <a class="open" id="open"'):source.index('<script>')]
    end=end.replace('views/wideview.png','views/mid.png')
    script=r'''<script>
"use strict";
const mapShots=MAP_VALUES, fixes=FIX_VALUES, recent=RECENT_VALUES;
const $=id=>document.getElementById(id);
const pos=$("position"), stage=$("stage"), cover=$("cover"), main=$("shot"), ref=$("reference");
const active=(control,on)=>control.setAttribute("aria-pressed",String(on));
const pair=(n)=>String(n).padStart(2,"0");
let group=mapShots, index=0, solo=false, buttons=[];
const last=new Map([[mapShots,0],[fixes,0],[recent,0]]);
function divide(){
  const pct=Number(pos.value), width=stage.clientWidth;
  stage.style.setProperty("--split",pct+"%");
  stage.dataset.end=pct===0?"start":pct===100?"end":"";
  $("left").style.visibility=width*pct/100<$("left").offsetWidth+24?"hidden":"visible";
  $("right").style.visibility=width*(100-pct)/100<$("right").offsetWidth+24?"hidden":"visible";
  pos.setAttribute("aria-valuetext",pct+"% "+$("left").textContent+", "+(100-pct)+"% in game");
}
function check(){
  const missing=main.complete&&!main.naturalWidth;
  $("notice").hidden=!missing;
  $("notice").textContent=missing?"This capture is missing from the views folder.":"";
  $("open").hidden=missing;
  cover.hidden=missing||solo||(ref.complete&&!ref.naturalWidth);
  divide();
}
function render(remember=true){
  const [key,name,desc]=group[index], update=group!==mapShots;
  const reference=group===recent?key+"_prior":update?key+"_before":key+"_stock";
  const label=group===recent?"Previous":update?"Earlier build":"Original map";
  $("left").textContent=label;
  $("right").textContent=update?"Updated":"In game";
  $("stock").textContent=update?"Before and after":"Original map";
  $("openText").textContent="Full-size capture";
  active($("stock"),!solo);
  active($("solo"),solo);
  active($("latest"),group===fixes);
  active($("recent"),group===recent);
  active($("mapViews"),!update);
  stage.toggleAttribute("data-repair",update);
  if (main.getAttribute("src")!=="views/"+key+".png")main.src="views/"+key+".png";
  if (ref.getAttribute("src")!=="views/"+reference+".png")ref.src="views/"+reference+".png";
  main.alt=desc; ref.alt=label+" from the same camera";
  $("open").href=main.src;
  $("index").textContent=pair(index+1);
  $("total").textContent=pair(group.length);
  $("current").textContent=name+". "+desc+".";
  buttons.forEach((b,i)=>{active(b,i===index);b.tabIndex=i===index?0:-1;});
  if(remember)try{history.replaceState(null,"","#"+(group===recent?"update-":update?"fix-":"")+key)}catch{}
  check();
}
function select(i,focus=false,remember=true){
  index=(group.length+i)%group.length;
  last.set(group,index);
  pos.value=group===mapShots&&index===0?45:50;
  render(remember);
  if(focus)buttons[index].focus();
}
function show(next,i=last.get(next),remember=true){
  group=next;solo=false;
  buttons=group.map(([key,name],j)=>{
    const b=document.createElement("button"),img=document.createElement("img");
    img.alt="";img.src="views/"+key+".png";
    b.className="photo"; b.append(img,document.createTextNode(name));
    b.onclick=()=>select(j);return b;
  });
  $("shots").replaceChildren(...buttons);
  $("shots").style.setProperty("--count",group.length);
  select(i,false,remember);
}
$("stock").onclick=()=>{solo=false;render()};
$("solo").onclick=()=>{solo=true;render()};
$("latest").onclick=()=>show(fixes);
$("recent").onclick=()=>show(recent);
$("mapViews").onclick=()=>show(mapShots);
$("prev").onclick=()=>select(index-1);
$("next").onclick=()=>select(index+1);
$("shots").onkeydown=e=>{
  const n={ArrowLeft:index-1,ArrowRight:index+1,ArrowUp:index-1,ArrowDown:index+1,Home:0,End:group.length-1}[e.key];
  if(typeof n==="number"){e.preventDefault();select(n,true)}
};
pos.oninput=divide;
stage.ondblclick=()=>{pos.value=50;divide()};
main.onload=main.onerror=ref.onload=ref.onerror=check;
window.addEventListener("resize",divide);
function fromLink(){
  const name=location.hash.slice(1);
  const collection=name.startsWith("update-")?recent:name==="fixes"||name.startsWith("fix-")?fixes:mapShots;
  show(collection,Math.max(0,collection.findIndex(v=>v[0]===name.replace(/^(fix|update)-/,""))),false);
}
window.addEventListener("hashchange",fromLink);
fromLink();
</script>
</body>
</html>
'''
    return (top+end+script.replace('MAP_VALUES',json.dumps(MAP))
            .replace('RECENT_VALUES',json.dumps([r[:3] for r in RECENT]))
            .replace('FIX_VALUES',json.dumps([r[:3] for r in FIXES])))
