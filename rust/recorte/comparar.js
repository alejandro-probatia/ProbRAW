async page=>{
 const results=[],errors=[];
 page.on('pageerror',ex=>errors.push(String(ex)));
 for(const [width,height] of [[1440,900],[390,844]]){
   await page.setViewportSize({width,height});
   let count=0,pics=0;
   for(const os of ['windows','linux'])for(const scene of ['interior100','frontera175'])for(const action of ['salida','giro','repetida']){
     for(const [id,value] of [['os',os],['case',scene],['action',action]])await page.locator('#'+id).selectOption(value);
     for(const large of [false,true]){
       await page.locator('#large').setChecked(large);
       const data=await page.evaluate(()=>{
        const sig=[...document.querySelectorAll('canvas')].map(c=>[c.width,c.height,c.toDataURL()]);
        return {same:sig.length===3&&sig[0][2]===sig[2][2],prev:sig[1][2]===sig[2][2],size:sig[2].slice(0,2),status:document.querySelector('#result').innerText,overflow:document.documentElement.scrollWidth-innerWidth};
       });
       const size=scene==='frontera175'?[179,133]:[152,65];
       if(action!=='salida')size.reverse();
       if(!data.same||data.prev!==(action==='salida'&&scene==='interior100')||data.overflow||String(size)!==String(data.size)||!data.status.startsWith('Rust actual · 0 píxeles distintos'))throw Error(JSON.stringify(data));
       pics+=3;
     }
     count++;
   }
   results.push({width,count,pics});
 }
 return {results,errors};
}
