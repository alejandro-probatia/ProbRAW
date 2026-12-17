{
    require(QApplication::platformName()=="offscreen" && testAttribute(Qt::WA_DontShowOnScreen) &&
        QDir(sample).exists(".qa-monitor") && QDir(sample).exists(".lab"),"Solo pruebas privadas");
    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication::setActiveWindow(this);
    const QDir folder(QDir(sample).filePath("01_ORG"));
    const QString filename=folder.exists("Color.NEF")?"Color.NEF":"Borde.tiff";
    const bool raw=filename.endsWith(".NEF");
    QJsonObject states;
    auto wait=[&]{
        QElapsedTimer clock;
        clock.start();
        do{
            if(!pending.isEmpty())finishImage(true);
            if(rendering)paintFrame(true);
            if(sampling)finishSamples(true);
            settle();
            require(clock.elapsed()<90000,"Lecturas sin terminar");
        }while(!pending.isEmpty() || rendering || sampling || editor.decoding() ||
               sampleDelay.isActive() || autosave.isActive() || selectionDelay.isActive());
    };
    auto choose=[&](QString name){
        openImage(folder.absoluteFilePath(name));
        wait();
        require(QFileInfo(current).fileName()==name,"Archivo inesperado");
        sampleList();
        if(!picker->isChecked())picker->click();
        wait();
        require(!editor.is_overview() && viewer->tool==9,"Se requiere el original");
    };
    auto capture=[&](QString key){
        wait();
        QJsonArray table, markers, cardsText;
        auto rows=sampleModel["data"].toObject()["samples"].toArray();
        require(sampleTable->rowCount()==rows.size() && viewer->markers.size()==rows.size(),"Registros inconsistentes");
        for(int i=0;i<rows.size();++i){
            QJsonArray row;
            for(int j=0;j<15;++j)row.append(sampleTable->item(i,j)->text());
            table.append(row);
            markers.append(viewer->markers.at(i).toObject()["marker_color"]);
            QString style;
            for(auto *button:cards->itemAt(i)->widget()->findChildren<QToolButton*>())
                if(button->text()==QString::number(i+1))style=button->styleSheet();
            auto entry=rows.at(i).toObject();
            require(style.contains("background:"+entry["marker_color"].toString()+";") &&
                style.contains("color:"+entry["marker_text_color"].toString()+";"),"Indicador de ficha incorrecto");
            cardsText.append(entry["marker_color"]);
        }
        states[key]=QJsonObject{{"table",table},{"markers",markers},{"cards",cardsText},{"rows",rows},
            {"caption",sampleLabel->text()},{"reference",groupRef->currentText()},
            {"notice",sampleTable->horizontalHeaderItem(12)->toolTip()},
            {"shortcut",QKeySequence(QKeySequence::Refresh).toString(QKeySequence::NativeText)},
            {"queue",queue->rowCount()},{"view",QFileInfo(current).fileName()}};
    };
    auto measure=[&](int m, QPointF point){
        matrix->setCurrentIndex(m);
        int count=sampleTable->rowCount();
        viewer->selected(9,point,point);
        require(sampling,"Toma no iniciada");
        wait();
        require(sampleTable->rowCount()==count+1,"Falta una lectura");
    };
    auto setMarker=[&](int i, QString value, bool card){
        selectSample(i);
        sampleView->setCurrentIndex(card?1:0);
        settle();
        bool visited=false;
        QTimer answer;
        connect(&answer,&QTimer::timeout,this,[&]{
            auto *dialog=qobject_cast<QColorDialog*>(QApplication::activeModalWidget());
            if(!dialog)return;
            visited=true;
            if(value.isEmpty())dialog->reject();
            else {dialog->setCurrentColor(QColor(value));dialog->accept();}
        });
        answer.start(50);
        if(card){
            QToolButton *action=nullptr;
            for(auto *button:cards->itemAt(i)->widget()->findChildren<QToolButton*>())
                if(button->text()=="Color")action=button;
            require(action,"Falta Color en la ficha");
            action->click();
        }else{
            QPushButton *action=nullptr;
            for(auto *button:analysisTabs->widget(3)->findChildren<QPushButton*>())
                if(button->text()=="Color marcador")action=button;
            require(action,"Falta Color marcador");
            action->click();
        }
        answer.stop();
        require(visited,"Se esperaba el selector de color");
        wait();
        sampleView->setCurrentIndex(0);
    };
    choose(filename);
    if(dir.exists(".reabrir")){
        capture("cold");
    }else{
        auto origin=raw?QPointF(4144,2760):QPointF(0,0);
        measure(4,origin);
        measure(4,origin);
        editSample("new",-1,"Patrón");
        measure(2,raw?QPointF(2144,1760):QPointF(160,130));
        capture("original");
        setMarker(0,"#ff00ff",false);
        capture("table");
        setMarker(2,"#ffff80",true);
        capture("cards");
        setMarker(0,QString(),true);
        capture("cancel");
        if(!raw){
            history(false);
            capture("undo");
            history(true);
            capture("redo");
        }
        groupRef->setCurrentIndex(1);
        capture("reference");
        QApplication::setActiveWindow(this);
        sampleTable->setFocus(Qt::OtherFocusReason);
        settle();
        require(sampleTable->hasFocus(),"Falta foco en la tabla");
        int fired=0;
        QObject connections;
        for(auto *act:sampleTable->actions())
            if(act->shortcut()==QKeySequence(QKeySequence::Refresh))
                connect(act,&QAction::triggered,&connections,[&]{++fired;});
        for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
            QKeyEvent event(type,Qt::Key_F5,Qt::NoModifier);
            QApplication::sendEvent(sampleTable,&event);
        }
        capture("shortcut");
        auto hotkey=states["shortcut"].toObject();
        hotkey["fired"]=fired;
        states["shortcut"]=hotkey;
        measure(0,raw?QPointF(6144,3560):QPointF(600,420));
        capture("append");
        gamutB->setCurrentIndex(3);
        capture("gamut");
        if(!raw){
            exposure->setValue(-1.0);
            capture("exposure");
        }
        sampleTable->item(0,3)->setText("Control de color");
        capture("note");
        editor.flush_photo();
        choose("Otra.tiff");
        capture("other");
        choose(filename);
        capture("reopen");
    }
    editor.flush_photo();
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}
