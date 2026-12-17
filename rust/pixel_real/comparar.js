async page=>{
 const errors=[],results=[];
 page.on('pageerror',e=>errors.push(e.message));
 const check=(ok,why)=>{if (!ok)throw Error(why)};
 for(const [width,height] of [[1440,900],[390,844]]){
  await page.setViewportSize({width,height});
  let count=0,pics=0;
  for(const os of ['windows','linux']){
   await page.getByLabel('Sistema').selectOption(os);
   for(const photo of ['real','girar']){
    await page.getByLabel('Imagen').selectOption(photo);
    for(const v of [100,125,150,175,200]){
     const btn=page.getByRole('button',{name:v+' %',exact:true});
     await btn.click();
     check(await btn.getAttribute('aria-pressed')==='true','Escala');
     const actual=await page.locator('article output').last().innerText();
     check(actual==='RGB correcto en 16 de 16 clics','RGB');
     for(const big of [false,true]){
      await page.getByLabel('Ampliar detalle').setChecked(big);
      const n=await page.locator('img').evaluateAll(async imgs=>{
       await Promise.all(imgs.map(el=>el.decode()));
       return imgs.filter(el=>el.naturalWidth===192&&el.naturalHeight===144&&el.width>0&&el.width<=el.parentElement.clientWidth).length;
      });
      check(n===3,'PNG');
      check(await page.locator('body').evaluate(b=>b.scrollWidth<=window.innerWidth),'Anchura');
      pics+=n;
     }
     count++;
    }
   }
  }
  results.push({width,count,pics});
 }
 return {results,errors}
}
