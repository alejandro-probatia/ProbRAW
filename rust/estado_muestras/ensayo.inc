{
    require(QApplication::platformName()=="offscreen" && testAttribute(Qt::WA_DontShowOnScreen) &&
        QDir(sample).exists(".qa-monitor") && QDir(sample).exists(".prueba-mediciones"),"Solo pruebas privadas");
    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication::setActiveWindow(this);
    const QDir folder(QDir(sample).filePath("01_ORG"));
    const QString file=folder.exists("Carta.dng")?"Carta.dng":"Borde.tiff";
    QJsonObject states;
    auto wait=[&]{
        QElapsedTimer timer;
        timer.start();
        do{
            if(!pending.isEmpty())finishImage(true);
            if(rendering)paintFrame(true);
            if(sampling)finishSamples(true);
            settle();
            require(timer.elapsed()<60000,"Vista pendiente");
        }while(!pending.isEmpty() || rendering || sampling || editor.decoding() ||
            sampleDelay.isActive() || autosave.isActive() || selectionDelay.isActive());
    };
    auto choose=[&](QString name){
        openImage(folder.absoluteFilePath(name));
        wait();
        require(QFileInfo(current).fileName()==name,"Archivo no seleccionado");
        sampleList();
        right->setCurrentIndex(1);
        wait();
    };
    auto shot=[&](QString key){
        const auto data=sampleModel["data"].toObject();
        auto samples=data["samples"].toArray();
        QJsonArray table,details,summary;
        for(int i=0;i<sampleTable->rowCount();++i){
            QJsonArray cells;
            for(int j=0;j<15;++j)cells.append(sampleTable->item(i,j)->text());
            table.append(cells);
            QJsonArray texts;
            for(auto *t:cards->itemAt(i)->widget()->findChildren<QLabel*>())texts.append(t->text());
            details.append(texts);
        }
        for(int i=0;i<groupTable->rowCount();++i){
            QJsonArray cells;
            for(int j=0;j<15;++j)cells.append(groupTable->item(i,j)->text());
            summary.append(cells);
        }
        auto frame=viewer->result().convertToFormat(QImage::Format_RGB888);
        QCryptographicHash hash(QCryptographicHash::Sha256);
        for(int i=0;i<frame.height();++i)hash.addData(QByteArray::fromRawData(reinterpret_cast<const char*>(frame.constScanLine(i)),frame.width()*3));
        QJsonObject rec{{"samples",samples},{"table",table},{"cards",details},{"summary",summary},
            {"view",QFileInfo(current).fileName()},{"markers",viewer->markers.size()},{"selected",viewer->selectedMarker},
            {"caption",sampleLabel->text()},{"plot",samplePlot->toolTip()},{"slider",colors.ev->value()},
            {"undo",undoAction->isEnabled()},{"redo",redoAction->isEnabled()},
            {"rendering",rendering},{"scheduled",sampleDelay.isActive()},{"sampling",sampling},
            {"rgb",QString(hash.result().toHex())}};
        QFile side(folder.absoluteFilePath(file+".probraw.json"));
        if(side.open(QIODevice::ReadOnly)){
            auto saved=QJsonDocument::fromJson(side.readAll()).object();
            rec["disk"]=saved["color_samples"].toObject()["samples"];
            rec["origin"]=saved["source"].toObject()["sha256"];
            rec["ev"]=saved["render_adjustments"].toObject()["brightness_ev"];
        }
        if(key=="original" || key=="painted" || key=="ready" || key=="superseded" || key=="last"){
            // Move horizontally to the readings without changing the selected row.
            sampleTable->scrollToItem(sampleTable->item(0,6),QAbstractItemView::PositionAtCenter);
            require(sampleTable->grab().save(dir.filePath(key+"-table.png")),"Falta tabla");
            require(samplePlot->grab().save(dir.filePath(key+"-plot.png")),"Falta gráfica");
        }
        states[key]=rec;
    };
    choose(file);
    if(dir.exists(".reabrir")){
        shot("cold");
    }else{
        if(!picker->isChecked())picker->click();
        wait();
        require(!editor.is_overview() && viewer->tool==9,"Se requiere el original");
        matrix->setCurrentIndex(2);
        viewer->selected(9,QPointF(20,21),QPointF(20,21));wait();
        editSample("marker",0,"#ff00ff");
        editSample("name",0,"Luz");
        editSample("note",0,"Contraste de control");
        editSample("new",-1,"Grupo B");
        viewer->selected(9,QPointF(260,200),QPointF(260,200));wait();
        require(sampleTable->rowCount()==2,"Falta una toma");
        picker->click();selectSample(0);wait();
        shot("original");
        colors.ev->setValue(-75);
        shot("changed");
        if(rendering)paintFrame(true);
        shot("painted");
        if(!sampling)readSamples(false);
        editor.flush_photo();
        shot("measuring");
        wait();shot("ready");
        history(false);wait();shot("undo");
        history(true);wait();shot("redo");
        colors.ev->setValue(50);
        if(rendering)paintFrame(true);
        if(!sampling)readSamples(false);
        shot("second");
        colors.ev->setValue(-125);
        if(sampling)finishSamples(true);
        shot("superseded");
        wait();shot("last");
        colors.ev->setValue(-50);
        if(rendering)paintFrame(true);
        if(!sampling)readSamples(false);
        editor.flush_photo();
        shot("leaving");
        openImage(folder.absoluteFilePath("Otra.tiff"));
        wait();shot("away");
        choose(file);shot("return");
        colors.ev->setValue(-100);wait();shot("end");
        editor.flush_photo();
    }
    QFile output(dir.filePath("rust.json"));
    require(output.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Salida repetida");
    output.write(QJsonDocument(states).toJson());
    return;
}
