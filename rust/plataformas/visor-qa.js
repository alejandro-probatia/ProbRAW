async page=>{
 await page.reload()
 const system=page.getByRole('combobox',{name:'Sistema'})
 const view=page.getByRole('combobox',{name:'Vista'})
 const size=page.getByRole('combobox',{name:'Tamaño solicitado'})
 const line=page.getByRole('slider',{name:'Separación entre versiones'})
 await page.getByRole('button',{name:'Solo Python'}).click()
 if(await line.getAttribute('aria-valuenow')!=='100')throw Error('python')
 await page.getByRole('button',{name:'Solo Rust'}).click()
 if(await line.getAttribute('aria-valuenow')!=='0')throw Error('rust')
 await page.getByRole('button',{name:'Mitad'}).click()
 await line.press('ArrowLeft')
 if(await line.getAttribute('aria-valuenow')!=='49')throw Error('key')
 await page.getByRole('button',{name:'Escala 1∶1'}).click()
 let pairs=0
 const validate=async()=>{
  const sizes=await page.getByRole('img').evaluateAll(async imgs=>Promise.all(imgs.map(async img=>{await img.decode();return [img.width,img.naturalWidth,img.height,img.naturalHeight]})))
  if(sizes.length!==2||sizes.some(i=>i[0]!==i[1]||i[2]!==i[3]||!i[1])||sizes[0].join('/')!==sizes[1].join('/'))throw Error('scale')
  pairs++
 }
 for(let os=0;os<4;os++){
  await system.selectOption({index:os})
  const sizes=await size.locator("option").count()
  for(let j=0;j<sizes;j++){
   await size.selectOption({index:j})
   const views=await view.locator("option").count()
   for(let i=0;i<views;i++){
    await view.selectOption({index:i})
    await validate()
   }
  }
 }
 if(pairs!==118)throw Error("Faltan capturas")
 return {pairs,images:pairs*2}
}
