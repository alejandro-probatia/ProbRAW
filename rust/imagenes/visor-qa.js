async page=>{
 await page.reload()
 const line=page.getByRole('slider',{name:'Separación entre versiones'})
 await page.getByRole('button',{name:'Solo Python'}).click()
 if(await line.getAttribute('aria-valuenow')!=='100')throw Error('python')
 await page.getByRole('button',{name:'Solo Rust'}).click()
 if(await line.getAttribute('aria-valuenow')!=='0')throw Error('rust')
 await page.getByRole('button',{name:'Mitad'}).click()
 await line.press('ArrowLeft')
 if(await line.getAttribute('aria-valuenow')!=='49')throw Error('teclado')
 await page.getByRole('button',{name:'Escala 1∶1'}).click()
 const totals=await page.evaluate(async()=>{
  const el=id=>document.getElementById(id)
  const change=(id,i)=>{
   el(id).selectedIndex=i
   el(id).dispatchEvent(new Event('change'))
  }
  const count=id=>el(id).options.length
  const result=[]
  for(let n=0;n<count('os');n++){
   change("os",n)
   let checked=0,different=0
   for(let j=0;j<count("size");j++){
    change("size",j)
    for(let v=0;v<count("view");v++){
     change("view",v)
     const pair=[el("original"),el("rust")]
     await Promise.all(pair.map(img=>img.decode()))
     const caption=el("counts").textContent.split(" · ")
     const [w,h]=caption[0].split(" × ").map(Number)
     if(!pair.every(img=>img.width===w&&img.height===h&&img.naturalWidth===w&&img.naturalHeight===h))throw Error("Dimensiones")
     const delta=Number(caption[1].split(" de ")[0].replaceAll(".",""))
     if(!Number.isInteger(delta)||delta<0||delta>w*h)throw Error("Diferencias")
     if(delta>0)different++
     checked++
    }
   }
   result.push([checked,different])
  }
  return result
 })
 if(JSON.stringify(totals)!==JSON.stringify([[36,0],[36,0],[43,0],[35,0],[35,0],[18,5],[18,5],[43,0],[43,0]]))throw Error(JSON.stringify(totals))
 return {totals,images:614}
}
