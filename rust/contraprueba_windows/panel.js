async page=>{
  const result=[];
  for(const width of [1440,390]){
    await page.setViewportSize({width,height:860});
    await page.locator('#clear').click();
    await page.locator('#proof summary').click();
    if(!(await page.locator('#proof').getAttribute('open')===null)){
      if(await page.locator('#proof li').count()!==4)throw Error('Resumen de firmas');
      await page.locator('#proof summary').click();
    }
    const groups=await page.locator('article:visible').count();
    if(groups!==34)throw Error('Matriz');
    for(const [kind,n] of [['Diferencia',22],['Ampliar',5],['Entorno',6],['Documentación',1]]){
      await page.locator('select').selectOption({value:kind});
      if(await page.locator('article:visible').count()!==n)throw Error(kind);
    }
    await page.locator('#clear').click();
    await page.locator('#new').click();
    if(await page.locator('article:visible').count()!==8)throw Error('Filtro de pruebas actuales');
    await page.locator('input').fill('Identidades y Proof');
    if(await page.locator('article:visible').count()!==1)throw Error('Prueba de firmas');
    await page.locator('input').fill('cache del visor');
    if(await page.locator('article:visible').count()!==1)throw Error('Acentos');
    await page.locator('article:visible summary').click();
    await page.locator('#clear').click();
    let images=0;
    for(let i=0;i<6;i++){
      await page.locator('[data-i="'+i+'"]').click();
      const f=page.locator('figure:visible img');
      const good=await f.evaluate(async img=>{await img.decode();return img.complete && img.naturalWidth>=700});
      if(!good)throw Error('Imagen '+i);
      images++;
    }
    await page.locator('#enlarge').click();
    if(await page.locator('#gallery.zoom').count()!==1)throw Error('Zoom');
    await page.locator('#enlarge').click();
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    result.push({width,groups,images,overflow,actual:8});
  }
  return result;
}