async page => {
  const results = {cases: [], errors: []};
  page.on("pageerror", e => results.errors.push(e.message));
  page.on("console", m => { if(m.type()==="error")results.errors.push(m.text()); });
  await page.reload();
  const button = name => page.getByRole("button", {name,exact:true});
  const widths = page.getByRole("combobox",{name:"Anchura del panel"});
  for (const [width,height] of [[1440,900],[390,844]]) {
    await page.setViewportSize({width,height});
    const row = {width,height,changes:0,fit:0,real:0};
    for (const os of ["Windows","Ubuntu"]) {
      await button(os).click();
      for (const value of [370,280,320,360,371,380,420,465,470,520,640,680,930,370]) {
        await widths.selectOption(String(value));
        row.changes++;
        for(const [key,mode] of [["real","Tamaño real"],["fit","Ajustar"]]) {
          await button(mode).click();
          const checks = await page.getByRole("img").evaluateAll(async (images, options) => {
            await Promise.all(images.map(i=>i.decode()));
            const {value,key,os}=options;
            if(document.documentElement.scrollWidth>innerWidth)throw Error("Ancho excedido "+innerWidth);
            if(images.length!==3)throw Error("Falta una captura");
            for (const i of images) {
              if(i.naturalWidth!==value || !i.alt.includes(os) || i.naturalHeight!==(os==="Windows"?692:702))throw Error(i.alt);
              if(key==="real" && i.clientWidth!==value)throw Error("Escala de imagen");
              if(key==="fit" && i.clientWidth>i.parentElement.clientWidth)throw Error("Ajuste de imagen");
            }
            return images.length;
          },{value,key,os});
          row[key]+=checks;
        }
      }
    }
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:"panel-"+width+".png", fullPage:true});
    results.cases.push(row);
  }
  return results;
}
