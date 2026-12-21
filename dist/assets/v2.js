(()=>{
// доли рамки на рендере [x0,y0,x1,y1] по id файла на Диске (work/crops: поиск края рамки)
const C=window.kkFrames||{};
const idOf=src=>(String(src).match(/\/d\/([\w-]{20,})/)||[])[1];
function frame(img){
  if(img.dataset.fr)return;img.dataset.fr=1;
  const c=C[idOf(img.getAttribute('src'))];if(!c)return;
  const [x0,y0,x1,y1]=c,fw=x1-x0,fh=y1-y0;
  const slide=document.createElement('div');slide.className='fr';
  const box=document.createElement('div');box.className='fr-box';
  const orig=img.cloneNode();orig.className='fr-orig';orig.removeAttribute('data-fr');
  img.replaceWith(slide);slide.append(box,orig);box.append(img);
  Object.assign(img.style,{width:100/fw+'%',height:100/fh+'%',left:-x0/fw*100+'%',top:-y0/fh*100+'%'});
  const fit=()=>{const a=img.naturalWidth*fw/(img.naturalHeight*fh);box.style.aspectRatio=a;box.classList.add(a>=1?'w':'h','ok')};
  img.complete&&img.naturalWidth?fit():img.addEventListener('load',fit,{once:true});
}
const run=()=>{document.querySelectorAll('.product-image').forEach(p=>{const i=p.querySelector(':scope>.product-slides>img:first-child,:scope>img');if(i)frame(i)});document.querySelectorAll('.thumb>img').forEach(frame)};
const list=document.querySelector('#products');
if(list)new MutationObserver(run).observe(list,{childList:true,subtree:true});
run();
// большое фото на карточке товара: рама без фона, другие фото — как есть
const app=document.querySelector('#app');
if(app){const sync=()=>{const mw=app.querySelector('.main-image'),mi=mw&&mw.querySelector(':scope>img');if(!mi)return;const c=C[idOf(mi.getAttribute('src'))];let box=mw.querySelector('.fr-box');
  if(!c){mw.classList.remove('framed');return}
  if(!box){box=document.createElement('div');box.className='fr-box';box.innerHTML='<img alt="">';mw.append(box)}
  const im=box.firstChild,[x0,y0,x1,y1]=c,fw=x1-x0,fh=y1-y0;
  Object.assign(im.style,{position:'absolute',maxWidth:'none',width:100/fw+'%',height:100/fh+'%',left:-x0/fw*100+'%',top:-y0/fh*100+'%'});
  const fit=()=>{const a=im.naturalWidth*fw/(im.naturalHeight*fh);box.style.aspectRatio=a;box.classList.remove('w','h');box.classList.add(a>=1?'w':'h','ok');mw.classList.add('framed')};
  if(im.getAttribute('src')!==mi.getAttribute('src')){im.src=mi.getAttribute('src');im.addEventListener('load',fit,{once:true})}else fit()};
 new MutationObserver(()=>{sync();run()}).observe(app,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});sync()}
})();
// без висящих предлогов: неразрывный пробел после слов из 1–2 букв и «что/для/без/под/над/при/про»
(()=>{const re=/(^|[\s(«"—])([а-яёА-ЯЁa-zA-Z]{1,2}|для|без|под|над|при|про|что|как|или|от|до)\s+(?=\S)/g;
const fix=root=>{const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:n=>/^(SCRIPT|STYLE|TEXTAREA)$/.test(n.parentNode.nodeName)?2:1});let n;while(n=w.nextNode()){const t=n.nodeValue,v=t.replace(re,(m,a,b)=>a+b+'\u00a0').replace(re,(m,a,b)=>a+b+'\u00a0');if(v!==t)n.nodeValue=v}};
fix(document.body);const l=document.querySelector('#products');if(l)new MutationObserver(()=>fix(l)).observe(l,{childList:true,subtree:true})})();
// «Почему нас выбирают»: автопереключение по линии-таймеру, пока блок на экране
(()=>{const why=document.querySelector('.why'),list=why&&why.querySelector('.reason-list');if(!list||matchMedia('(prefers-reduced-motion:reduce)').matches)return;
const items=[...list.querySelectorAll('.reason-item')];if(!items.some(i=>i.classList.contains('active')))items[0].click();
new IntersectionObserver(e=>why.classList.toggle('play',e[0].isIntersecting),{threshold:.35}).observe(why);
list.addEventListener('animationend',e=>{if(e.animationName!=='rbar')return;const k=items.findIndex(i=>i.classList.contains('active'));items[(k+1)%items.length].click()})})();
