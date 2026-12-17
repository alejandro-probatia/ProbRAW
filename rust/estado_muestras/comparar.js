async page => {
  const errors=[],results=[];
  page.on('pageerror',e=>errors.push(String(e)));
  for(const [width,height] of [[1440,900],[390,844]]){
    await page.setViewportSize({width,height});
    let count=0,pics=0;
    for(const os of ['windows','linux'])for(const photo of ['tiff','dng']){
      await page.getByLabel('Sistema').selectOption(os);
      await page.getByLabel('Foto').selectOption(photo);
      for(let i=1;i<=5;i++){
        await page.getByRole('button',{name:String(i)+' ·'}).click();
        const ok=await page.evaluate(async () => {
          const el=[...document.images];await Promise.all(el.map(x=>x.decode()));
          return el.length===4 && el.every(x=>x.naturalWidth===x.width&&x.naturalHeight===x.height&&x.width>0) &&
            document.documentElement.scrollWidth<=innerWidth &&
            document.querySelectorAll('button[aria-pressed=true]').length===1 &&
            !!document.querySelector('[role=status]').innerText;
        });
        if(!ok)throw Error([width,os,photo,i].join(' '));
        count++;pics+=4;
      }
    }
    results.push({width,count,pics});
  }
  return {results,errors};
}
