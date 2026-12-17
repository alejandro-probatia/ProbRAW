{
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen" &&
        QDir(sample).exists(".qa-monitor"),"Fuera de la prueba");
    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication::setActiveWindow(this);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(0);
    settle();
    QAction *action=nullptr;
    for(auto *a:findChildren<QAction*>())
        if(a->text()=="Comparar reportes QA...")action=a;
    require(action!=nullptr,"Falta la acción del menú");
    const QString inputs=QDir(sample).filePath("Comparación");
    QFile config(QDir(sample).filePath("casos.json"));
    require(config.open(QIODevice::ReadOnly),"Casos");
    const auto requests=QJsonDocument::fromJson(config.readAll()).object();
    QJsonObject observations;
    auto *scroll=qobject_cast<QScrollArea*>(right->currentWidget());
    if(!scroll)scroll=right->currentWidget()->findChild<QScrollArea*>();
    auto saveView=[&](const QString &name){
        if(scroll)scroll->verticalScrollBar()->setValue(scroll->verticalScrollBar()->maximum());
        settle();
        require(grab().save(dir.filePath("rust-"+name+".png")),"Captura del informe");
    };
    require(scroll,"Panel de ICC sin desplazamiento");
    for(const QString &name:QStringList{"tres","cancelar","uno","inversa","sin_media","empate","error_json","error_tipo","error_capturas","vacío","métricas","repetir"}){
        require(requests[name].isArray(),"Caso desconocido");
        const auto request=requests[name].toArray();
        QJsonObject info;
        QTimer driver;
        driver.setInterval(100);
        int loops=0;
        connect(&driver,&QTimer::timeout,this,[&]{
            auto *modal=QApplication::activeModalWidget();
            if(++loops>45)qFatal("No responde el diálogo");
            if(!modal)return;
            if(auto *files=qobject_cast<QFileDialog*>(modal)){
                if(info.contains("title"))qFatal("No se pudo seleccionar el informe");
                info["title"]=files->windowTitle();
                info["folder"]=files->directory().absolutePath();
                info["filters"]=QJsonArray::fromStringList(files->nameFilters());
                if(request.isEmpty()){files->reject();return;}
                QStringList names;
                for(auto k:request)names.append("\""+k.toString()+"\"");
                files->setDirectory(inputs);
                auto *entry=files->findChild<QLineEdit*>("fileNameEdit");
                if(!entry)qFatal("Sin selector de ficheros");
                entry->setText(names.join(" "));
                QMetaObject::invokeMethod(files,"accept",Qt::DirectConnection);
            }else if(auto *warning=qobject_cast<QMessageBox*>(modal)){
                info["warning"]=QJsonArray{warning->windowTitle(),warning->text()};
                warning->accept();
            }else if(auto *msg=qobject_cast<QDialog*>(modal)){
                auto *field=msg->findChild<QPlainTextEdit*>();
                info["modal"]=msg->windowTitle();
                info["detail"]=field?field->toPlainText():QString();
                msg->accept();
            }
        });
        driver.start();
        action->trigger();
        driver.stop();
        info["status"]=statusBar()->currentMessage();
        info["output"]=profileOutput->toPlainText();
        info["summary"]=profileSummary->text();
        info["enabled"]=profileOutput->isEnabled();
        info["read_only"]=profileOutput->isReadOnly();
        info["generate"]=findChild<QAbstractButton*>("buildICC")->isEnabled();
        info["current"]=folder->toolTip();
        info["tabs"]=QJsonArray{tabs->currentIndex(),right->currentIndex()};
        if(name=="tres"||name=="sin_media"||name=="repetir"){
            settle();
            info["reached"]=!profileSummary->visibleRegion().isEmpty()&&!profileOutput->visibleRegion().isEmpty();
            if(name=="tres")require(grab().save(dir.filePath("rust-inicio.png")),"Captura sin desplazar");
            saveView(name);
            require(profileSummary->grab().save(dir.filePath("resumen-"+name+".png")),"Captura resumen");
            QApplication::setActiveWindow(this);
            profileOutput->setFocus(Qt::TabFocusReason);
            QApplication::processEvents();
            const auto key=QKeySequence(QKeySequence::SelectAll)[0];
            QKeyEvent press(QEvent::KeyPress,key.key(),key.keyboardModifiers());
            QCoreApplication::sendEvent(profileOutput,&press);
            const auto cursor=profileOutput->textCursor();
            info["focus"]=profileOutput->hasFocus();
            info["selection"]=cursor.hasSelection();
            info["selected"]=profileOutput->hasFocus() && cursor.hasSelection()
                && cursor.selection().toPlainText()==profileOutput->toPlainText();
            profileOutput->moveCursor(QTextCursor::Start);
        }
        observations[name]=info;
    }
    QPushButton *diagnostics=nullptr;
    for(auto *b:findChildren<QPushButton*>())if(b->text()=="Comparar informes QA…")diagnostics=b;
    require(diagnostics && diagnostics->text()=="Comparar informes QA…","No aparece la acción de Diagnóstico");
    QJsonObject expanded;
    QTimer driver;
    int rounds=0;
    connect(&driver,&QTimer::timeout,this,[&]{
        auto *child=QApplication::activeModalWidget();
        if(++rounds>40)qFatal("Diagnóstico no responde");
        if(auto *d=qobject_cast<QFileDialog*>(child)){
            d->setDirectory(inputs);
            d->findChild<QLineEdit*>("fileNameEdit")->setText(QStringLiteral(R"("A.json" "B.json")"));
            QMetaObject::invokeMethod(d,"accept",Qt::DirectConnection);
        }else if(auto *dialog=qobject_cast<QDialog*>(child)){
            expanded["title"]=dialog->windowTitle();
            auto *field=dialog->findChild<QPlainTextEdit*>();
            expanded["text"]=field?field->toPlainText():QString();
            expanded["read_only"]=field && field->isReadOnly();
            auto *summary=dialog->findChild<QLabel*>();
            expanded["summary"]=summary?summary->text():QString();
            require(dialog->grab().save(dir.filePath("rust-ampliado.png")),"Captura ampliada");
            dialog->accept();
        }
    });
    driver.start(130);
    diagnostics->click();
    driver.stop();
    expanded["panel"]=profileOutput->toPlainText();
    observations["diagnostico"]=expanded;
    QFile output(dir.filePath("rust.json"));
    require(output.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Resultados previos");
    output.write(QJsonDocument(observations).toJson());
    return;
}
