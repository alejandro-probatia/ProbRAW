async page => {
 const errors=[],results=[];
 page.on('pageerror',e=>errors.push(String(e)));
 for(const [width,height] of [[1440,900],[390,844]]){
    await page.setViewportSize({width,height});
    let count=0,pics=0;
    for (const os of ['windows','linux']){
      await page.getByLabel('Sistema').selectOption(os);
      for (let i=0;i<12;i++){
        await page.getByRole('button').nth(i).click();
        for(const real of [true,false]){
          await page.getByLabel('Tamaño real').setChecked(real);
          const ok=await page.evaluate(async (real)=>{
            const imgs=[...document.images];await Promise.all(imgs.map(x=>x.decode()));
            return imgs.length===2 && imgs.every(x=>x.naturalWidth===1440 && x.naturalHeight===900 && (real?x.width===1440:x.width<=x.parentNode.clientWidth)) &&
              document.documentElement.scrollWidth<=innerWidth &&
              document.querySelectorAll('button[aria-pressed=true]').length===1 &&
              !!document.querySelector('[role=status]').innerText;
          },real);
          if(!ok)throw Error([width,os,i,real].join(' '));
          pics+=2;
        }
        count++;
      }
    }
    results.push({width,count,pics});
 }
 return {results,errors};
}
