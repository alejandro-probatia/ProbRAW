    editor.flush_photo();
    choose("03.NEF");
    measured["reopened_ev"]=editor.settings().exposure;
    if(qEnvironmentVariableIsSet("QA_FLOW")){
        auto waitTask=[&](auto running){
            QElapsedTimer timeout;
            timeout.start();
            while(running()&&timeout.elapsed()<210000){
                QCoreApplication::processEvents();
                QThread::msleep(10);
            }
            require(!running(),"Tiempo agotado en cola o perfil");
            settle();
        };
        choose("04.NEF");
        batch.add->click();
        // Include a corrupt file, check per-row failure and continue processing.
        rust::Vec<rust::String> extra;
        extra.push_back(bytes(demo.filePath("session/01_ORG/05.tiff")));
        showSession(text(editor.edit_queue("add",std::move(extra),{})),false);
        tabs->setCurrentIndex(2);
        batch.process->click();
        waitTask([&]{return batchRow>=0;});
        QJsonArray rows;
        for(int i=0;i<queue->rowCount();++i){
            auto state=queue->item(i,2)->text();
            rows.append(state);
            if(state!="done")qInfo()<<"Row"<<i<<state<<queue->item(i,5)->text();
        }
        measured["states"]=rows;
        tabs->setCurrentIndex(1);
        auto build=[&](const QString &source,const QString &profile){
            choose(source);
            right->setCurrentIndex(0);
            auto *mode=findChild<QRadioButton*>("chartMode");
            auto *submit=findChild<QPushButton*>("buildICC");
            mode->click();
            findChild<QLineEdit*>("profileOutput")->setText(dest.absoluteFilePath(profile));
            for(auto *b:right->findChildren<QPushButton*>()){
                if(b->text()=="Mostrar rejilla en el visor")b->click();
            }
            require(submit->isEnabled()&&viewer->corners.size()==4,"No se pudo marcar la carta");
            submit->click();
            require(buildingICC,"No se inició el perfilado");
            waitTask([&]{return buildingICC;});
            qInfo()<<statusBar()->currentMessage()<<iccInfo->text();
        };
        build("07.DNG","rejected.icc");
        measured["clipping_rejected"]=!QFile::exists(dest.filePath("rejected.icc"))&&statusBar()->currentMessage().contains("saturado");
        build("06.DNG","session.icc");
        measured["chart_generated"]=QFile::exists(dest.filePath("session.icc"));
        measured["chart_applied"]=existing->isChecked() && !iccFiles->currentData().toString().isEmpty();
        if(measured["chart_applied"].toBool())saveAs("session.tiff",save);
    }
