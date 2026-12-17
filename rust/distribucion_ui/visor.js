async page => {
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 const cases=[];
 for (const [width,height] of [[1440,900],[390,844]]){
  await page.setViewportSize({width,height});
  let changes=0,details=0,fit=0;
  for(const system of ['windows','linux']) for(const size of ['1366x768','1280x700']) for (const kind of ['short','thin','wide','long']) for(const tab of ['1','0']){
   for (const [i,val] of [system,size,kind,tab].entries())await page.getByRole('combobox').nth(i).selectOption(val)
   changes++;
   for(const full of [false,true]){
    await page.getByRole('button',{name:full?'Ventana completa':'Detalle 1:1'}).click()
    await page.evaluate(async({system,size,kind,tab,full})=>{
      const photos=Array.from(document.images);await Promise.all(photos.map(x=>x.decode()));
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      const title=document.querySelector('[role=status]').textContent;
      const actual=title.match(/(\d+) × (\d+) px/);
      if(!actual||!title.includes('20/25')||photos.length!==3||document.documentElement.scrollWidth>innerWidth)throw Error([title,innerWidth,document.documentElement.scrollWidth])
      for (const [i,img] of photos.entries()){
        if(!img.complete||img.naturalWidth!=actual[1]||img.naturalHeight!=actual[2]||!img.alt.includes(tab=='1'?'Explorador':'Sesión')) throw Error('carga '+img.alt)
        if(full?img.width!==img.parentElement.clientWidth:img.width!==img.naturalWidth)throw Error('escala '+img.width)
        if(img.parentElement.scrollTop!== (full?0:125))throw Error('scroll '+img.parentElement.scrollTop)
      }
      if(tab=='0' && !document.querySelector('article:last-child h2').textContent.includes('idénticos'))throw Error('sesión');
    },{system,size,kind,tab,full})
    if(full)fit+=3;else details+=3;
   }
  }
  cases.push({width,height,changes,details,fit})
 }
 return {cases,errors}
}
