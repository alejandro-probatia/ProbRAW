async page=>{
const out={cases:[],errors:[]};
page.on('pageerror',e=>out.errors.push(e.message));
page.on('console',m=>{if(m.type()==='error')out.errors.push(m.text())});
const button = name=>page.getByRole("button",{name,exact:true});
const scale=page.getByRole("checkbox",{name:"Escala 1∶1"});
const next=button("Vista siguiente");
for(const [width,height] of [[1440,900],[390,844]]){
 await page.setViewportSize({width,height});
 await page.reload();
 const row={width,height,fit:0,real:0,exact:0};
 const seen=new Set();
 for(const mode of ['real','fit']){
    await scale.setChecked(mode==='real');
    for(let i=0;i<96;i++){
        const result=await page.evaluate(async ({mode,i})=>{
          const imgs=Array.from(document.querySelectorAll('img')).filter(i=>i.alt==="Aplicación Rust"||i.alt==="Referencia Python");
          const labels=Array.from(document.querySelectorAll('select')).map(e=>e.selectedOptions[0].textContent);
          if(imgs.length!==2 || labels.length!==3)throw Error('Falta una imagen o un selector');
          await Promise.all(imgs.map(z=>z.decode()));
          const [w,h]=labels[1].split('x').map(Number);
          for(const img of imgs) {
            if(img.naturalWidth!==w||img.naturalHeight!==h)throw Error(labels+' tamaño interno');
            if(mode==='real' && (img.clientWidth!==w||img.clientHeight!==h))throw Error(labels+' tamaño en pantalla '+img.clientWidth+'x'+img.clientHeight);
            if(mode==='fit' && (img.clientWidth>innerWidth||img.clientWidth<=0))throw Error(labels+' ajuste');
          }
          if(document.documentElement.scrollWidth>innerWidth)throw Error(labels+' desbordamiento '+mode+' '+innerWidth);
          if(!document.body.innerText.includes((i+1)+' / 96'))throw Error(labels+' índice '+i);
          return {key:labels.join('|'),exact:document.body.innerText.includes('Coincidencia exacta de píxeles')};
        },{mode,i});
        seen.add(mode+result.key);row[mode]++;
        if(mode==='real' && result.exact)row.exact++;
        if(mode==='fit'&&i===18)await page.screenshot({path:'vista-'+width+'.png',fullPage:true});
        await next.click();
    }
 }
 if(seen.size!==192||row.exact!==16)throw Error(JSON.stringify(row));
 for(const name of ['Rust','Python','Comparar']){await button(name).click();if(await button(name).getAttribute('aria-pressed')!=='true')throw Error(name)}
 out.cases.push(row);
}
return out;
}