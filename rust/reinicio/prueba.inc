    void inspectStartup() {
        const auto out=QDir(qEnvironmentVariable("QA_OUT"));
        const auto step=qEnvironmentVariable("QA_STEP");
        const auto root=QDir::home().filePath("Proyecto ñ");
        const auto settings=QDir(preferencesPath()).absolutePath();
        auto ini=appSettings();
        require(!testing && !settings.isEmpty() && out.isAbsolute() && out.exists() &&
                QFileInfo(ini.fileName()).absoluteFilePath().startsWith(settings+"/"),
                "No se puede aislar la configuración");
        auto wait=[](int ms){
            QElapsedTimer clock;
            clock.start();
            do { QCoreApplication::processEvents(); QThread::msleep(12); } while(clock.elapsed()<ms);
        };
        QJsonObject data;
        auto native=[](QString s){return QDir::toNativeSeparators(s);};
        auto sizes=[](QSplitter *s){
            QJsonArray output;
            for(int n:s->sizes())output.append(n);
            return output;
        };
        setAttribute(Qt::WA_DontShowOnScreen);
        data["geometry"]=QJsonArray{width(),height()};
        data["startTab"]=tabs->currentIndex();
        data["startStatus"]=statusBar()->currentMessage();
        data["startThumb"]=thumbSize->value();
        data["startWitness"]=witness->isChecked();
        data["startOverlay"]=overlay->isChecked();
        data["startSession"]=native(sessionRoot);
        data["startFolder"]=folder->text();
        resize(1440,900);
        show();
        wait(500);
        if(step=="guardar"){
            session.root->setText(native(root));
            session.open->click();
            wait(500);
            thumbSize->setValue(164);
            witness->setChecked(false);
            overlay->setChecked(false);
        }
        auto snapshot=[&](QString label){
            wait(480);
            require(grab().save(out.filePath("rust-"+label+".png")),"No se pudo guardar la captura");
        };
        wait(1250);
        snapshot("sesion");
        data["root"]=session.root->text();
        data["name"]=session.name->text();
        data["active"]=session.active->text();
        data["info"]=session.light->text();
        data["notes"]=session.capture->text();
        data["session"]=native(sessionRoot);
        data["folder"]=folder->text();
        data["status"]=statusBar()->currentMessage();
        data["thumb"]=thumbSize->value();
        data["witness"]=witness->isChecked();
        data["overlay"]=overlay->isChecked();
        data["input"]=batchInput->text();
        data["output"]=batchOutput->text();
        data["queue"]=queue->rowCount();
        data["selected"]=selection->text();
        QJsonArray recent,names;
        for(int i=0;i<session.recent->count();++i)recent.append(session.recent->itemText(i));
        for(int i=0;i<files->count();++i)names.append(files->item(i)->data(Qt::AccessibleTextRole).toString());
        data["workers"]=decode.workers->value();
        data["recent"]=recent;
        data["files"]=names;
        tabs->setCurrentIndex(1);
        wait(500);
        if(step=="guardar"){
            split->setSizes({340,760,312});
            vertical->setSizes({425,248});
        }
        if(step=="enfoque")focus->click();
        snapshot("ajustar");
        data["horizontal"]=sizes(split);
        data["vertical"]=sizes(vertical);
        data["grid"]=QJsonArray{files->iconSize().width(),files->iconSize().height()};
        tabs->setCurrentIndex(2);
        snapshot("cola");
        require(close(),"No se pudo cerrar el escritorio");
        ini.sync();
        QFile f(out.filePath("rust.json"));
        require(f.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Prueba repetida");
        f.write(QJsonDocument(data).toJson());
    }
