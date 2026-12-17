async page=>{
 const check=(ok,what)=>{if (!ok) throw Error(what)};
 let results=[];
 for (const [width,height] of [[1440,900],[390,844]]) {
 await page.setViewportSize({width,height});
 const box=page.getByRole('searchbox',{name:'Buscar un recorrido'});
 const select=page.getByRole('combobox',{name:'Prueba',exact:true});
 const label=page.getByRole('status');
 const resets=page.getByRole('button',{name:'Restablecer'});
 check((await label.first().innerText())==='34 de 34 grupos','total');
 check((await page.getByRole('banner').innerText()).includes('macOS queda para otra fase'),'alcance');
 await box.fill('restablecido');
 check((await label.first().innerText())==='1 de 34 grupos','Recetas');
 const receta=await page.getByRole('row').filter({hasText:'DNG restablecido'}).innerText();
 check(receta.includes('34 estados')&&receta.includes('18 estados'),'resultado receta');
 await box.fill('recálculo exacto');
 check((await label.first().innerText())==='1 de 34 grupos','Mediciones');
 check((await page.getByRole('row').filter({hasText:'Gamut, muestras'}).innerText()).includes('84 componentes'),'Muestras');
 await box.fill('3 TIFF');
 check((await label.first().innerText())==='1 de 34 grupos','Cola mixta');
 check((await page.getByRole('row').filter({hasText:'Gestionar la cola'}).innerText()).includes('2 errores'),'Cola');
 await box.fill('píxeles contiguos');
 check((await label.first().innerText())==='1 de 34 grupos','Zoom');
 check((await page.getByRole('row').filter({hasText:'Vista, zoom y comparación'}).innerText()).includes('400'),'Muestreo');
 await box.fill('50 TIFF');
 check((await label.first().innerText())==='1 de 34 grupos','Recorte');
 check((await page.getByRole('row').filter({hasText:'Recorte y nivelado'}).innerText()).includes('179'),'Límites');
 await box.fill('gamut');
 check((await label.first().innerText())==='1 de 34 grupos','Gamut');
 const line=await page.getByRole('row').filter({hasText:'Gamut, muestras'}).innerText();
 check(line.includes('258')&&line.includes('F5'),'control');
 await resets.first().click();
 const counts={};
 for(const [name,n] of [['win',1137],['linux',1146],['diff',9],['all',1306]]){
 await select.selectOption(name);
 counts[name]=await label.last().innerText();
 check(counts[name]===n+' de 1306 entradas',name);
 }
 await resets.last().click();
 check((await label.last().innerText())==='1146 de 1306 entradas','reset');
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth);
 results.push({width,counts,overflow});
 }
 return results;
}
