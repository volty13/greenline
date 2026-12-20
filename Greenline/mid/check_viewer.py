"""Test the local comparison page at desktop and phone sizes in a fresh browser profile."""
from pathlib import Path
import html as markup
import re,sys,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mid import compare

BROWSER=next(path for path in (Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),
                                Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')) if path.is_file())
checks="""<script>
window.addEventListener("load",()=>{
 const assert=(cond,message)=>{if(!cond)throw new Error(message)};
 const width=()=>document.documentElement.scrollWidth;
 const frame=()=>{
   const valid=el=>Array.from(document.querySelectorAll("img.preloaded")).some(i=>i.src===el.src&&i.naturalWidth>0);
   check();
   assert(valid(main)&&valid(ref),"image missing");
   assert(width()<=innerWidth+1,"horizontal overflow");
   assert($("open").href===main.src,"bad full photo link");
   for(const b of buttons)assert(b.scrollWidth<=b.clientWidth+1,"cut off "+b.innerText);
 };
 try{
   frame();
   $("stock").click();
   frame();
   assert(ref.src.endsWith("/mid_stock.png"),"wrong stock pic");
   $("solo").click();
   assert(cover.hidden,"solo comparison not hidden");
   $("stock").click();
   for(const tab of ["mapViews","recent","latest"]){
     $(tab).click();
     for(const b of buttons){
       b.click();
       frame();
       if(tab==="recent")assert(ref.src.endsWith("_prior.png"),"wrong previous pass");
       if(tab==="latest")assert(ref.src.endsWith("_before.png"),"wrong earlier build");
       assert(b.getAttribute("aria-pressed")==="true","incorrect thumbnail");
       pos.value=72;pos.dispatchEvent(new Event('input'));
       assert(stage.style.getPropertyValue("--split")==="72%","divider did not update");
     }
     $("next").click();assert(index===0,"wrap");
     $("prev").click();assert(index===buttons.length-1,"back");
   }
   $("mapViews").click();buttons[0].click();$("stock").click();
   frame();
   document.body.dataset.test="PASS";
 }catch(e){document.body.dataset.test="FAIL "+e.message}
 parent.document.body.dataset.test=document.body.dataset.test;
 parent.document.body.dataset.width=innerWidth;
})
</script>"""
def run(name):
    assert re.fullmatch('[a-z0-9_]+',name)
    profile=ROOT/'build'/('proof_'+name+'_qhd')
    html=profile/'Compare.html'
    assert html.read_text(encoding='utf-8')==compare.page()
    test=profile/'exercise.html'
    images=''.join('<img hidden class="preloaded" src="views/'+p.name+'">' for p in (profile/'views').glob('*.png'))
    instrumented=compare.page().replace('</body>',images+checks+'</body>')
    for w,h in ((1440,900),(912,720),(820,768),(390,844),(320,620)):
        # Chrome enforces a minimum outer window width on Windows. The
        # embedded document receives the requested viewport exactly.
        def frame(doc):
            return (f'<!doctype html><body style="margin:0;overflow:hidden">'
                    f'<iframe width="{w}" height="{h}" style="border:0" '
                    f'srcdoc="{markup.escape(doc,quote=True)}"></iframe></body>')
        test.write_text(frame(instrumented),encoding='utf-8')
        sample=profile/'sample.html'
        sample.write_text(frame(compare.page()),encoding='utf-8')
        with tempfile.TemporaryDirectory(dir=ROOT/'build',ignore_cleanup_errors=True) as scratch:
            shot=profile/(str(w)+'.png')
            cmd=[str(BROWSER),'--headless','--no-default-browser-check','--no-first-run',
                 '--disable-background-networking','--disable-sync','--disable-extensions',
                 '--disable-component-update','--disable-gpu','--hide-scrollbars',
                 '--user-data-dir='+scratch,'--window-size='+str(w)+','+str(h)]
            p=subprocess.run(cmd+['--dump-dom',test.as_uri()],cwd=profile,timeout=125,creationflags=subprocess.CREATE_NO_WINDOW,
                             capture_output=True,text=True,encoding='utf8',errors='replace')
            report=re.search(r'<body[^>]*data-test="([^"]+)"',p.stdout)
            print(w,h,'result',report[1] if report else (p.stdout[:350],p.stderr[-540:]),flush=True)
            subprocess.run(cmd+['--screenshot='+str(shot),sample.as_uri()],cwd=profile,timeout=125,
                           creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True,check=True)
            assert p.returncode==0 and report and report[1]=='PASS' and shot.is_file() and f'data-width="{w}"' in p.stdout
            if w==1440:
                # Exercise a real local deep link without an iframe and
                # confirm that it selects the updated cargo comparison.
                updated=profile/'cargo-comparison.png'
                result=subprocess.run(cmd+['--dump-dom','--screenshot='+str(updated),
                                           html.as_uri()+'#update-freight'],cwd=profile,timeout=125,
                                      creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True,check=True)
                assert updated.is_file() and b'views/freight_prior.png' in result.stdout
                assert b'data-repair' in result.stdout and b'views/freight.png' in result.stdout
if __name__=='__main__':run(sys.argv[1])
