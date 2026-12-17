    QFile plan(root.filePath(".qa-recovery"));
    require(plan.open(QIODevice::ReadOnly),"Falta el recorrido de prueba");
    QApplication::setCursorFlashTime(0);
    const QJsonArray initialSize{width(),height()};
    // Request the same client size on both already shown offscreen windows.
    resize(1440,960);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(2);
    auto wait=[&](bool photo){
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(8);
        }while((watch.elapsed()<750 || batchRow>=0 || !pending.isEmpty() || rendering
                || (photo && !loaded) || editor.decoding() || thumbnails.activeThreadCount()
                || selectionDelay.isActive() || autosave.isActive()) && watch.elapsed()<65000);
        require(watch.elapsed()<65000,"Tarea pendiente en el visor");
    };
    auto adjust=[&](const QString &key,int value){
        for(auto &b:detail.sliders.values)if(b.key==key){b.slider->setValue(value);return;}
        for(auto &b:colors.sliders.values)if(b.key==key){b.slider->setValue(value);return;}
        throw std::runtime_error("Se desconoce el control");
    };
    auto selectFile=[&](QString name){
        for(int i=0;i<files->count();++i)
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name){
                files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
                return;
            }
        throw std::runtime_error("Falta la imagen de prueba");
    };
    auto *applyKey=static_cast<QAction*>(nullptr);
    for(auto *action:findChildren<QAction*>())
        if(action->text()=="Aplicar ajustes a selección")applyKey=action;
    require(applyKey,"Falta Ctrl+R");
    for(auto item:QJsonDocument::fromJson(plan.readAll()).array()){
        const auto cmd=item.toArray();
        const auto label=cmd[0].toString(), action=cmd[1].toString();
        if(action=="file")selectFile(cmd[2].toString());
        else if(action=="edit"){
            const auto v=cmd[2].toObject();
            for(auto it=v.constBegin();it!=v.constEnd();++it)adjust(it.key(),it.value().toInt());
        } else if(action=="save")session.save->click();
        else if(action=="export")applyKey->trigger();
        else require(action=="open","Acción desconocida");
        wait(action!="open");
        snapshot(label);
        auto state=states[label].toObject();
        QJsonObject values;
        for(auto &b:detail.sliders.values)values[b.key]=b.slider->value();
        for(auto &b:colors.sliders.values)values[b.key]=b.slider->value();
        values["exposure"]=exposure->value();
        state["initial_size"]=initialSize;
        state["controls"]=values;
        state["source"]=QFileInfo(selection->toolTip()).fileName();
        if(action=="export")state["report"]=exportLog->toPlainText();
        states[label]=state;
        require(QFile::copy(root.filePath("00_configuraciones/session.json"),dir.filePath("rust-"+label+"-saved.json")),"Falta sesión");
    }
    disconnect(changed);answer.stop();
    QFile f(dir.filePath("rust.json"));
    require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    f.write(QJsonDocument(states).toJson());
    return;
