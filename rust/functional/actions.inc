// Test body inserted into an isolated build of Window::checkLayout, after
// its platform guard. No change to the distributed program or its settings.
{
    const QDir dest(out), demo(sample);
    QJsonObject measured;
    const auto fixture=demo.filePath("session");
    session.root->setText(fixture);
    session.name->setText("Control de función");
    session.create->click();
    require(!sessionRoot.isEmpty(),"No se creó la sesión aislada");
    auto settle=[this] {
        if(!pending.isEmpty()) finishImage(true);
        while(rendering) paintFrame(true);
        timer.stop();
    };
    auto choose=[&](const QString &name) {
        for(int i=0;i<files->count();++i) {
            auto *item=files->item(i);
            auto path=item->data(Qt::UserRole).toString();
            if(QFileInfo(path).fileName()!=name) continue;
            files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
            emit files->itemClicked(item);
            settle();
            require(current==path && loaded,"No se abrió la miniatura");
            return;
        }
        throw std::runtime_error("No se encontró la miniatura");
    };
    auto saveAs=[&](const QString &name,QAbstractButton *button) {
        // Drive the real save button and a Qt (non-system) file dialog. Never
        // invoke any helper that could display a native platform file chooser.
        const auto path=dest.absoluteFilePath(name);
        bool seen=false;
        QTimer dialog;
        dialog.setInterval(70);
        connect(&dialog,&QTimer::timeout,this,[&]{
            auto *f=qobject_cast<QFileDialog*>(QApplication::activeModalWidget());
            if(!f) return;
            seen=true;
            dialog.stop();
            f->setDirectory(dest.absolutePath());
            f->selectFile(name);
            if(auto *field=f->findChild<QLineEdit*>("fileNameEdit")) field->setText(name);
            qInfo()<<"Destino elegido"<<f->selectedFiles();
            QMetaObject::invokeMethod(f,"accept",Qt::QueuedConnection);
        });
        QTimer abort;
        abort.setSingleShot(true);
        connect(&abort,&QTimer::timeout,this,[]{
            if(auto *d=qobject_cast<QDialog*>(QApplication::activeModalWidget())) d->reject();
        });
        abort.start(4000);
        dialog.start();
        button->click();
        abort.stop();
        dialog.stop();
        require(seen && exporting,"La orden de exportación no se inició");
        QElapsedTimer timeout;
        timeout.start();
        while(exporting && timeout.elapsed()<120000) {
            QCoreApplication::processEvents();
            QThread::msleep(5);
        }
        if(exporting || !QFileInfo::exists(path))
            qInfo()<<"Resultado"<<statusBar()->currentMessage()<<exportLog->toPlainText()<<dest.entryList();
        require(!exporting && QFileInfo::exists(path),"No se guardó el archivo de prueba");
    };
    tabs->setCurrentIndex(1);
    choose("01.tiff");
    measured["default_space"]=space->currentText();
    measured["default_exposure"]=editor.settings().exposure;
    auto firstScreen=viewer->result().toImage();
    const auto firstRGB=colorimetric;
    saveAs("default.tiff",save);
    space->setCurrentIndex(0);
    emit space->activated(0);
    settle();
    measured["srgb_selected"]=space->currentText();
    measured["space_changes_display"]=firstScreen!=viewer->result().toImage();
    measured["space_changes_histogram_input"]=firstRGB!=colorimetric;
    saveAs("srgb.tiff",save);
    right->setCurrentIndex(1);
    colors.ev->setValue(-125);
    settle();
    measured["changed_exposure"]=editor.settings().exposure;
    history(false);
    settle();
    measured["undo"]=editor.settings().exposure;
    history(true);
    settle();
    measured["redo"]=editor.settings().exposure;
    saveAs("exposure.tiff",save);
    tabs->setCurrentIndex(2);
    batch.add->click();
    measured["queue_count"]=queue->rowCount();
    measured["can_process_queue"]=batch.process->isEnabled();
    measured["detail_enabled"]=right->findChild<QSlider*>("slider_sharpen")->isEnabled();
    measured["color_enabled"]=right->findChild<QSlider*>("slider_vibrance")->isEnabled();
    measured["can_save_profile"]=!detail.profiles.name->isReadOnly();
    QJsonArray menus,buttons;
    for(auto *mainAction:menuBar()->actions()) {
        if(auto *m=mainAction->menu()) {
            for(auto *action:m->actions()) if(!action->isSeparator())
                menus.append(m->title()+"/"+action->text());
        }
    }
    for(auto *b:centralWidget()->findChildren<QAbstractButton*>()) {
        if(!b->text().isEmpty() && !b->inherits("QTabBar") && !b->inherits("QCheckBox") &&
            !b->inherits("QRadioButton") && b->text()!="i")
            buttons.append(QJsonObject{{"name",b->text()},{"enabled",b->isEnabled()}});
    }
    measured["menus"]=menus;
    measured["buttons"]=buttons;
    session.save->click();
    tabs->setCurrentIndex(1);
    choose("02.tiff");
    measured["second_tiff_exposure"]=editor.settings().exposure;
    measured["second_tiff_space"]=space->currentText();
    measured["first_tiff_sidecar"]=QFileInfo::exists(demo.filePath("session/01_ORG/01.tiff.probraw.json"));
    if(QFileInfo::exists(demo.filePath("session/01_ORG/03.NEF"))) {
        choose("03.NEF");
        measured["first_nef_exposure"]=editor.settings().exposure;
        measured["first_nef_space"]=space->currentText();
        measured["nef_width"]=viewer->result().width();
        measured["nef_height"]=viewer->result().height();
        colors.ev->setValue(65);
        settle();
        measured["edited_nef_exposure"]=editor.settings().exposure;
        choose("04.NEF");
        measured["next_nef_exposure"]=editor.settings().exposure;
        measured["next_nef_balance"]=balance->text();
        measured["next_nef_space"]=space->currentText();
        measured["first_nef_sidecar"]=QFileInfo::exists(demo.filePath("session/01_ORG/03.NEF.probraw.json"));
        measured["next_nef_sidecar"]=QFileInfo::exists(demo.filePath("session/01_ORG/04.NEF.probraw.json"));
        if(qEnvironmentVariableIsSet("QA_EXPORT_NEF")) {
            const auto screenNEF=viewer->result().toImage();
            const auto rgbNEF=colorimetric;
            saveAs("nef-srgb.tiff",save);
            space->setCurrentIndex(2);
            emit space->activated(2);
            settle();
            measured["nef_selected_space"]=space->currentText();
            measured["nef_space_changes_display"]=screenNEF!=viewer->result().toImage();
            measured["nef_space_changes_histogram_input"]=rgbNEF!=colorimetric;
            saveAs("nef-prophoto.tiff",save);
        }
    }
    measured["window_shown"]=isVisible();
    QFile results(dest.filePath("probe.json"));
    require(results.open(QIODevice::NewOnly|QIODevice::WriteOnly),"No se pudo guardar el resultado");
    results.write(QJsonDocument(measured).toJson());
    return;
}
