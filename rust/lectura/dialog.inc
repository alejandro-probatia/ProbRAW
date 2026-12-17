// Temporary test only. Drive the real preferences button under Qt offscreen.
{
    const auto home=qEnvironmentVariable("PROBRAW_HOME");
    const auto fixture=QDir(sample);
    require(!home.isEmpty() && home==fixture.filePath(".probraw")
        && QDir(home).exists(".qa-private") && QApplication::platformName()=="offscreen",
        "Falta la carpeta temporal de ensayo");
    QJsonObject report;
    auto readImages=[&]{
        QJsonArray cache;
        for(auto name:{"Foto.jpg","Foto.png","Foto.tiff"}){
            auto path=fixture.absoluteFilePath(name);
            openImage(path);
            finishImage(true);
            while(rendering)paintFrame(true);
            require(loaded && current==path,"No se pudo cargar la imagen");
            cache.append(editor.preview_cached());
        }
        return cache;
    };
    report["cold"]=readImages();
    report["warm"]=readImages();
    auto entries=[&]{
        QDir root(QDir(home).filePath("ProbRAW/preview-v1/raster-v1"));
        return int(root.entryList({"*-*.npy"},QDir::Files|QDir::NoSymLinks).size());
    };
    report["before"]=entries();
    globalOptions();
    auto *dlg=preferencesDialog;
    auto *pages=dlg->findChild<QTabWidget*>();
    pages->setCurrentIndex(2);
    settle();
    QPushButton *button=nullptr;
    for(auto *b:dlg->findChildren<QPushButton*>())if(b->text()=="Limpiar caché")button=b;
    require(button && button->isVisible(),"Falta el botón de limpieza");
    auto press=[&](QMessageBox::StandardButton choice){
        bool seen=false;
        QTimer timer;
        connect(&timer,&QTimer::timeout,this,[&]{
            if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
                if(box->windowTitle()=="Limpiar caché" && box->button(choice)){
                    seen=true;
                    box->button(choice)->click();
                }else{box->reject();}
            }
        });
        timer.start(50);
        button->click();
        timer.stop();
        require(seen,"Falta confirmación");
    };
    press(QMessageBox::No);
    report["cancelled"]=entries();
    press(QMessageBox::Yes);
    report["after"]=entries();
    report["status"]=statusBar()->currentMessage();
    dlg->hide();
    report["regenerated"]=readImages();
    report["reuse"]=readImages();
    report["final"]=entries();
    QFile outFile(dir.filePath("report.json"));
    require(outFile.open(QIODevice::NewOnly|QIODevice::WriteOnly),"No se pudo escribir el informe");
    outFile.write(QJsonDocument(report).toJson());
    return;
}
