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
 const sample=page.getByRole('combobox',{name:'Caso'})
 for(const os of [0,1,2,3,4,5,6]){
  await system.selectOption({index:os})
  if((os<2)!==await sample.isVisible())throw Error("Casos")
  if(os<2)await sample.selectOption("diagonal")
  await size.selectOption({index:0})
  await view.selectOption({index:0})
  await validate()
 }
 const totals=await page.evaluate(async()=>{
  const el=id=>document.getElementById(id)
  const change=(id,i)=>{
   el(id).selectedIndex=i
   el(id).dispatchEvent(new Event('change'))
  }
  const count=id=>el(id).options.length
  const result=[]
  for(let n=0;n<7;n++){
   change("os",n)
   let checked=0
   for(let j=0;j<count("size");j++){
    change("size",j)
    for(let s=0;s<(n<2?count("sample"):1);s++){
     if(n<2)change("sample",s)
     for(let v=0;v<count("view");v++){
      change("view",v)
      const pair=[el("original"),el("rust")]
      await Promise.all(pair.map(img=>img.decode()))
      const [w,h]=el("size").value.split("x").map(Number)
      if(!pair.every(img=>img.width===w&&img.height===h&&img.naturalWidth===w&&img.naturalHeight===h))throw Error("Dimensiones")
      const diff=el("counts").textContent.split(" · ")[1].split(" de ")[0]
      const value=Number(diff.replaceAll(".",""))
      if(!Number.isInteger(value)||value<0||value>w*h||(n<3&&value!==0))throw Error("Diferencias")
      if(n===6&&el("view").value==="medida"&&value!==28380)throw Error("Primera medición")
      checked++
     }
    }
   }
   result.push(checked)
  }
  return result
 })
 if(pairs!==7||totals.join("/")!=="736/736/43/18/18/18/9")throw Error("Faltan capturas")
 return {totals,images:3156}
}
