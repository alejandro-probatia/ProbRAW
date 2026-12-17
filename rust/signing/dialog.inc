// Inserted into a temporary copy of Window::checkLayout. The harness
// supplies settle, choose and saveAs from the original offscreen checks.
    tabs->setCurrentIndex(1);
    choose("01.tiff");
    const auto url=qEnvironmentVariable("QA_TIMESTAMP");
    require(url.startsWith("http://127.0.0.1:") && url.endsWith("/stamp"),"Use la TSA local");
    bool configured=false;
    const bool manual=qEnvironmentVariableIsSet("QA_EXTERNAL");
    globalOptions();
    require(preferencesDialog && !preferencesDialog->isModal(),"El panel debe permitir volver al revelado");
    QTimer verifySettings;
    verifySettings.setInterval(75);
    connect(&verifySettings,&QTimer::timeout,this,[&]{
        auto *dlg=qobject_cast<QDialog*>(preferencesDialog);
        if(!dlg)return;
        auto *panel=dlg->findChild<QTabWidget*>();
        if(!panel || panel->count()!=3 || panel->tabText(1)!="Firma / C2PA"){dlg->reject();return;}
        if(panel->currentIndex()!=1){panel->setCurrentIndex(1);return;}
        verifySettings.stop();
        auto field=[&](const QString &key){return dlg->findChild<QLineEdit*>(key);};
        auto *algorithm=dlg->findChild<QComboBox*>("C2PA_ALG");
        auto *ok=dlg->findChild<QPushButton*>("savePreferences");
        auto *pass=field("certificatePassword");
        auto *proofPass=field("proofPassword");
        if(!ok || !algorithm || !pass || !proofPass || !field("C2PA_TIMESTAMP_URL") || !field("C2PA_KEY") ||
           !field("C2PA_CERT") || !field("C2PA_SIGNER_NAME") || !pass->text().isEmpty() ||
           pass->echoMode()!=QLineEdit::Password || proofPass->echoMode()!=QLineEdit::Password){dlg->reject();return;}
        QJsonArray algorithms;
        for(int i=0;i<algorithm->count();i++)algorithms.append(algorithm->itemText(i));
        measured["algorithms"]=algorithms;
        measured["masked"]=true;
        measured["dialog_width"]=dlg->width();
        measured["dialog_height"]=dlg->height();
        if(!dlg->grab().save(dest.filePath("settings.png"))){dlg->reject();return;}
        field("C2PA_TIMESTAMP_URL")->setText(url);
        field("C2PA_SIGNER_NAME")->setText("Cámara de ensayo");
        if(manual){
            field("C2PA_CERT")->setText(qEnvironmentVariable("QA_CERT"));
            field("C2PA_KEY")->setText(qEnvironmentVariable("QA_KEY"));
            pass->setText(qEnvironmentVariable("QA_PASSWORD"));
        }
        ok->click();
        measured["stays_open"]=dlg->isVisible();
        dlg->findChild<QPushButton*>("hidePreferences")->click();
        configured=true;
    });
    verifySettings.start();
    QElapsedTimer configureTime;
    configureTime.start();
    while(!configured && configureTime.elapsed()<8000){QCoreApplication::processEvents();QThread::msleep(10);}
    verifySettings.stop();
    const auto prefs=desktopPreferences();
    require(configured && prefs["C2PA_TIMESTAMP_URL"].toString()==url,"No se guardó la configuración de ensayo");
    require(prefs["C2PA_SIGNER_NAME"].toString()=="Cámara de ensayo","No se guardó el firmante");
    if(manual)require(prefs["C2PA_CERT"].toString()==qEnvironmentVariable("QA_CERT"),"No se guardó la cadena");
    measured["prefs_saved"]=true;
    settle();
    saveAs("single.tiff",save);
    choose("02.dng");
    space->setCurrentIndex(0);emit space->activated(0);settle();
    saveAs("raw.tiff",save);
    colors.ev->setValue(-25);
    settle();
    editor.flush_photo();
    batch.add->click();
    tabs->setCurrentIndex(2);
    batchOutput->setText(dest.absoluteFilePath("batch"));
    batch.process->click();
    QElapsedTimer batchTime;batchTime.start();
    while(batchRow>=0 && batchTime.elapsed()<110000){QCoreApplication::processEvents();QThread::msleep(10);}
    require(batchRow<0 && queue->rowCount()==1,"Cola de ensayo incompleta");
    measured["row"]=queue->item(0,2)->text();
    if(queue->item(0,2)->text()!="done")qInfo()<<"Fallo de cola"<<queue->item(0,5)->text();
    tabs->setCurrentIndex(1);
    auto recordMetadata=[&](const QString &name){
        QJsonObject sample;
        sample["payload"]=metadataPayload;
        sample["all"]=metadataAll->toPlainText();
        require(!metadataPayload.isEmpty() && !metadataAll->toPlainText().isEmpty(),"Informe vacío");
        require(metadataTabs->count()==5 && metadataAll->isReadOnly(),"Vista de metadatos incompleta");
        const QStringList keys={"summary","exif","gps","c2pa"};
        QJsonArray labels;
        for(int t=0;t<metadataTabs->count();++t)labels.append(metadataTabs->tabText(t));
        sample["labels"]=labels;
        for(int t=0;t<keys.size();++t){
            metadataTabs->setCurrentIndex(t);
            auto *tree=trees[t];
            QJsonArray groups;
            require(tree->topLevelItemCount()>0,"Pestaña sin datos ni aviso");
            for(int g=0;g<tree->topLevelItemCount();++g){
                auto *group=tree->topLevelItem(g);
                if(group->text(0)=="Sin datos" && group->childCount()==0)continue;
                QJsonArray rows;
                for(int r=0;r<group->childCount();++r){
                    auto *row=group->child(r);
                    rows.append(QJsonObject{{"label",row->text(0)},{"value",row->text(1)}});
                }
                groups.append(QJsonObject{{"title",group->text(0)},{"items",rows}});
            }
            sample[keys[t]]=groups;
        }
        showAll->click();
        require(metadataTabs->currentIndex()==4,"El botón JSON completo no abre la pestaña Todo");
        QFile capture(dest.filePath(name+".view.json"));
        require(capture.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Resultado de inspección no disponible");
        capture.write(QJsonDocument(sample).toJson());
    };
    left->setCurrentWidget(metadataPage);
    finishInspection(true);
    recordMetadata("quick");
    openImage(dest.absoluteFilePath("single.tiff"));
    settle();
    require(current==dest.absoluteFilePath("single.tiff") && metadataPayload.isEmpty(),"Se muestran datos de la foto anterior");
    metadata->click();
    finishInspection(true);
    tick();
    finishInspection(true);
    recordMetadata("signed");
    QFile example(demo.absoluteFilePath("example.json"));
    require(example.open(QIODevice::ReadOnly),"Falta el ejemplo con GPS");
    fillMetadata(QString::fromUtf8(example.readAll()));
    recordMetadata("gps");
    measured["inspected"]=true;
    measured["window_shown"]=isVisible();
    QFile results(dest.filePath("probe.json"));
    require(results.open(QIODevice::NewOnly|QIODevice::WriteOnly),"No se pudo guardar el resultado");
    results.write(QJsonDocument(measured).toJson());
    return;
}
