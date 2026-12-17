{
    require(QApplication::platformName()=="offscreen"&&testAttribute(Qt::WA_DontShowOnScreen)&&
        QDir(sample).exists(".qa-monitor")&&QDir(sample).exists(".prueba-receta"),"Solo ensayos privados");
    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication::setActiveWindow(this);
    const QDir org(QDir(sample).filePath("01_ORG"));
    const QString name=org.exists("Carta.dng")?"Carta.dng":"Borde.tiff";
    const QDir config(QDir(sample).filePath("00_configuraciones"));
    QJsonObject states;
    auto wait=[&]{
        QElapsedTimer timer;
        timer.start();
        do{
            if(!pending.isEmpty())finishImage(true);
            if(rendering)paintFrame(true);
            if(sampling)finishSamples(true);
            settle();
            require(timer.elapsed()<90000,"No termina la vista previa");
        }while(!pending.isEmpty()||rendering||sampling||editor.decoding()||
             sampleDelay.isActive()||selectionDelay.isActive()||autosave.isActive());
    };
    auto shot=[&](const QString &key){
        wait();
        require(QFileInfo(current).fileName()==name,"Cambió el original");
        const auto data=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
        auto frame=viewer->result().convertToFormat(QImage::Format_RGB888);
        require(!frame.isNull(),"Falta vista previa");
        QCryptographicHash pixels(QCryptographicHash::Sha256);
        for(int i=0;i<frame.height();++i)pixels.addData(QByteArray::fromRawData(reinterpret_cast<const char*>(frame.constScanLine(i)),frame.width()*3));
        const auto filename=QFileInfo(recipePath->text()).fileName();
        states[key]=QJsonObject{{"undo",undoAction->isEnabled()},{"redo",redoAction->isEnabled()},
            {"edge",decode.edge->value()},{"method",decode.method->currentData().toString()},
            {"recipe_edge",data["demosaic_edge_quality"]},{"recipe_method",data["demosaic_algorithm"]},
            {"exposure",data["exposure_compensation"]},{"control",exposure->value()},
            {"file",filename},{"title",recipe->text()},{"samples",sampleTable->rowCount()},
            {"rgb",QString(pixels.result().toHex())},{"width",frame.width()},{"height",frame.height()}};
    };
    auto step=[&](QString key,bool redo){
        auto *action=redo?redoAction:undoAction;
        if(action->isEnabled())action->trigger();
        shot(key);
    };
    openImage(org.absoluteFilePath(name));
    wait();
    sampleList();
    if(!picker->isChecked())picker->click();
    wait();
    require(!editor.is_overview()&&viewer->tool==9,"Original pendiente");
    viewer->selected(9,QPointF(20,21),QPointF(20,21));
    wait();
    require(sampleTable->rowCount()==1,"Lectura inicial");
    picker->click();
    right->setCurrentIndex(3);
    shot("original");
    decode.edge->setValue(4);
    shot("edited");
    auto load=[&]{
        recipePath->setText(config.absoluteFilePath("Acción 1.json"));
        recipePath->returnPressed();
    };
    load();
    shot("loaded");
    step("undo_load",false);
    step("redo_load",true);
    resetRecipe();
    shot("reset");
    step("undo_reset",false);
    step("undo_load_again",false);
    step("redo_load_again",true);
    step("redo_reset",true);
    step("undo_reset_again",false);
    bool rejected=false;
    try {openRecipe(config.absoluteFilePath("inexistente.yml"));wait();}
    catch(const std::exception&){rejected=true;}
    require(rejected,"Aceptó receta inexistente");
    shot("failed");
    step("redo_after_error",true);
    auto saved=text(editor.save_control_recipe(bytes(config.filePath("Receta de salida.yml")),bytes(referencePath->text()),profileSetup()));
    require(QFileInfo(saved).fileName()=="Receta de salida_v002.yml","Versión de salida");
    step("back",false);
    decode.edge->setValue(3);
    shot("branch");
    step("undo_branch",false);
    step("redo_branch",true);
    editor.flush_photo();
    if(config.exists("cientifica.yml")){
        referencePath->setText("Carta propia.json");
        profileQuality->setCurrentIndex(profileQuality->findData("h"));
        profileModel->setCurrentIndex(profileModel->findData("-ag"));
        profileExtra->setText("-D 'Serie A' -u -R");
        QTimer answer;
        int attempts=0;
        const QString output=config.filePath("por dialogo.yml");
        connect(&answer,&QTimer::timeout,this,[&]{
            auto *active=QApplication::activeModalWidget();
            if(!active)return;
            if(auto *box=qobject_cast<QMessageBox*>(active)){
                box->reject();
                return;
            }
            auto *dialog=qobject_cast<QFileDialog *>(active);
            if(!dialog){active->close();return;}
            if(++attempts>1){dialog->reject();return;}
            auto *line=dialog->findChild<QLineEdit*>("fileNameEdit");
            if(!line){dialog->reject();return;}
            line->setText(output);
            QTimer::singleShot(0,dialog,[dialog]{static_cast<QDialog*>(dialog)->accept();});
        });
        answer.start(150);
        writeRecipe();
        answer.stop();
        require(QFileInfo::exists(output),"No se escribió la receta con el diálogo");
        shot("dialog");
        if(name.endsWith(".dng")){
            require(editor.saved_photo(),"Mochila previa ausente");
            openRecipe(config.filePath("cientifica.yml"));
            shot("scientific");
            require(!editor.saved_photo(),"La receta científica debe mantenerse separada");
            step("undo_scientific",false);
            require(editor.saved_photo(),"Falta autoguardado tras deshacer");
            step("redo_scientific",true);
            require(!editor.saved_photo(),"Rehacer activó el autoguardado científico");
            step("active",false);
            require(editor.saved_photo(),"No se recuperó la mochila");
        }
        referencePath->setText(builtInReference);
        profileQuality->setCurrentIndex(1);
        profileModel->setCurrentIndex(0);
        profileExtra->setText("-u -R");
        openRecipe(output);
        shot("reopen");
        require(referencePath->text()=="Carta propia.json" &&
                profileQuality->currentData()=="h" && profileModel->currentData()=="-ag" &&
                profileExtra->text()=="-D 'Serie A' -u -R","Falta calibración al volver a abrir");
        auto row=states["reopen"].toObject();
        row["reference"]=referencePath->text();
        row["quality"]=profileQuality->currentData().toString();
        row["model"]=profileModel->currentData().toString();
        row["extra"]=profileExtra->text();
        states["reopen"]=row;
    }
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Salida repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}