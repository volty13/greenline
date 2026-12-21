"""Exercise the local viewer with all source files in a clean headless browser."""
import html
import re
import sys
import subprocess
import tempfile
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'kit')]
from mid.check_viewer import BROWSER
from passages.gallery import page,SHOTS,include_yards

TEST=r"""<script>
window.addEventListener('load',async()=>{
const test=(cond,text)=>{if(!cond)throw Error(text)};
try{
 const seen=new Set(), files=new Set([...document.querySelectorAll('img.test')].filter(k=>k.naturalWidth===2560&&k.naturalHeight===1440).map(k=>k.src));
 test(files.size===3*shots.length,'missing photographs');
 const verify=()=>{
    test(files.has($('fresh').src)&&files.has($('old').src),'wrong image pair');
    test($('old').src.endsWith(shots[current][1]+'_'+source+'.png'),'wrong reference');
    test($('reference').querySelector('[aria-pressed=true]').dataset.source===source,'active baseline');
    test($('fresh').src.endsWith('/'+shots[current][1]+'.png'),'wrong current');
    const base=source==='stock'?'Stock TF2':['Lighting','Second','Approaches','Details'].includes(shots[current][0])||shots[current][1].startsWith('drum')||revisions.has(shots[current][1])?'Previous':'v1.2.0';
    test(document.querySelector('.before').textContent===base,'incorrect reference label');
    test($('title').textContent===shots[current][2],'incorrect scene title');
    test(document.documentElement.scrollWidth<=innerWidth+1,'horizontal overflow');
    test($('choices').querySelector('[aria-pressed=true]').textContent===shots[current][2],'active thumbnail');
    if(innerWidth>=1250){
      const list=$('choices').getBoundingClientRect();
      const thumb=$('choices').querySelector('[aria-pressed=true]').getBoundingClientRect();
      test(thumb.top>=list.top&&thumb.bottom<=list.bottom,'thumbnail out of view '+shots[current][1]);
      test(list.bottom<=$('viewer').getBoundingClientRect().bottom+1,'gallery taller than photo and controls');
    }
    test($('areas').querySelector('[aria-pressed=true]').textContent===shots[current][0],'active route');
    const box=$('box').getBoundingClientRect();
    test(Math.abs(box.width*9-box.height*16)<2,'frame proportions');
    for(const b of document.querySelectorAll('button')){
      test(b.scrollWidth<=b.clientWidth+1,'cut off '+b.textContent);
    }
 };
 test(current===0&&mode==='mix'&&source==='before','unexpected default');
 // Exercise both clipboard paths without touching the workstation clipboard.
 let saved=null;
 Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{saved=text}}});
 verify();
 for(const group of $('areas').children){
    group.click();
    for(const button of $('choices').children){
       button.click();
       verify();
       $('camera').click();
       test($('pose').open&&$('cameraTitle').textContent===shots[current][2],'camera panel');
       const i=current, field=$('command'), cmd=field.value;
       test(cmd===cameras[shots[current][1]]&&/^setpos_exact (-?[\d.]+ ){2}-?[\d.]+; setang (-?[\d.]+ ){2}-?[\d.]+$/.test(cmd),'camera command');
       test(field.scrollHeight<=field.clientHeight+1&&$('pose').scrollWidth<=$('pose').clientWidth+1,'clipped camera '+cmd);
       document.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
       test(i===current,'moved scene while copying');
       saved=null;
       await $('copy').onclick();
       test(saved===cmd&&$('feedback').textContent.includes('copied'),'wrong clipboard value');
       if(i===0){
         const write=navigator.clipboard.writeText;
         navigator.clipboard.writeText=async()=>{throw Error('offline')};
         await $('copy').onclick();
         test(field.selectionStart===0&&field.selectionEnd===cmd.length,'manual copy fallback');
         navigator.clipboard.writeText=write;
       }
       $('dismiss').click();
       test(!$('pose').open,'camera did not close');
       for(const name of ['stock','before']){
         document.querySelector('[data-source='+name+']').click();
         test(source===name,'reference selection');
         verify();
       }
       seen.add(current);
       for(const m of ['stock','now','mix']){
         document.querySelector('[data-view='+m+']').click();
         test($('open').href===$(m==='stock'?'old':'fresh').src,'full size link');
         test((range.offsetWidth>0)===(m==='mix'),'bad slider state');
         test((getComputedStyle($('old')).display==='none')===(m==='now'),'bad after view');
       }
       range.value=72;
       range.dispatchEvent(new Event('input'));
       test(stage.style.getPropertyValue('--split')==='72%','divider');
    }
 }
 test(seen.size===shots.length,'unreachable photograph');
 $('next').click();test(current===0,'forward wrap');
 $('prev').click();test(current===shots.length-1,'backward wrap');
 document.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
 test(current===0,'keyboard');
 range.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
 test(current===0,'arrow key stolen from slider');
 parent.document.body.dataset.test='PASS';
}catch(e){parent.document.body.dataset.test='FAIL '+e.message}
parent.document.body.dataset.width=innerWidth;
})
</script>"""

def check(path):
    assert (path/'Corridors.html').read_text(encoding='utf8')==page()
    shots=ROOT/'build/passages/gallery_tests'
    shots.mkdir(exist_ok=True,parents=True)
    file=(path/'Corridors.html').as_uri()
    base='<base href="'+path.as_uri()+'/">'
    source=page().replace('<head>','<head>'+base)
    preload=''.join(f'<img hidden class="test" src="passages/{key}{suffix}.png">'
                    for group,key,name in SHOTS for suffix in ('','_stock','_before'))
    exercise=source.replace('</body>',preload+TEST+'</body>')
    def frame(w,h,doc):
        return ('<!doctype html><meta charset="utf-8"><body style="margin:0;overflow:hidden">'
                f'<iframe width="{w}" height="{h}" style="border:0" '
                f'srcdoc="{html.escape(doc,quote=True)}"></iframe></body>')
    for w,h in ((1440,900),(1920,1080),(1024,760),(820,780),(390,844),(320,620)):
        with tempfile.TemporaryDirectory(dir=ROOT/'build',ignore_cleanup_errors=True) as scratch:
            flags=[str(BROWSER),'--headless','--no-default-browser-check','--no-first-run',
                   '--disable-background-networking','--disable-sync','--disable-extensions',
                   '--disable-component-update','--disable-gpu','--hide-scrollbars',
                   '--user-data-dir='+scratch,'--window-size='+str(w)+','+str(h)]
            def browser(*args):
                proc=subprocess.run(flags+list(args),cwd=shots,timeout=125,
                                    creationflags=subprocess.CREATE_NO_WINDOW,
                                    capture_output=True,text=True,encoding='utf8',errors='replace')
                assert proc.returncode==0,(proc.returncode,proc.stderr[-500:])
                return proc.stdout
            test=shots/'exercise.html'
            test.write_text(frame(w,h,exercise),encoding='utf8')
            markup=browser('--dump-dom',test.as_uri())
            report=re.search(r'<body[^>]*data-test="([^"]+)"',markup)
            print(w,h,report[1] if report else markup[:300],flush=True)
            sample=shots/'sample.html'
            sample.write_text(frame(w,h,source),encoding='utf8')
            result=shots/f'{w}.png'
            browser('--screenshot='+str(result),sample.as_uri())
            with Image.open(result) as image:
                assert image.width>=w and image.height>=h
            assert report and report[1]=='PASS' and f'data-width="{w}"' in markup
            if w==1440:
                markup=browser('--dump-dom',file+'#readouts')
                assert '<title>Instrument panels · Greenline</title>' in markup
                assert 'src="passages/readouts_before.png"' in markup

if __name__=='__main__':
    run=sys.argv[1]
    assert re.fullmatch('[a-z0-9_]+',run)
    area='second' if '--second' in sys.argv else 'passages'
    if area=='second':include_yards()
    check(ROOT/'build'/area/'review'/run)
