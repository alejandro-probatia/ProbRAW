    if(root.exists(".qa-visor")){
        auto capture=[&](QString key){
            snapshot(key);
            auto state=states[key].toObject();
            const auto view=QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object();
            const auto recipeDoc=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
            const auto render=view["render"].toObject();
            state["space"]=recipeDoc["output_space"];
            state["exposure"]=recipeDoc["exposure_compensation"];
            state["brightness"]=render["brightness_ev"].toDouble();
            state["radius"]=view["detail"].toObject()["radius"].toInt(10);
            state["geometry"]=render["geometry"];
            state["current"]=QFileInfo(current).fileName();
            state["active"]=tabs->currentIndex();
            state["report"]=exportLog->toPlainText();
            state["path"]=QDir::toNativeSeparators(batchOutput->text());
            states[key]=state;
        };
        auto ready=[&]{
            QElapsedTimer watch;
            watch.start();
            do{
                QCoreApplication::processEvents();
                QThread::msleep(8);
            }while((batchRow>=0 || !pending.isEmpty() || rendering || !loaded || editor.decoding()) && watch.elapsed()<65000);
            require(batchRow<0 && loaded && pending.isEmpty() && !rendering,"Queda una tarea en curso");
        };
        activate(root.absolutePath(),false);
        setDirectory(root.filePath("01_ORG"),true);
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(3);
        int target=-1;
        for(int i=0;i<files->count();++i)
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()=="01_Muestra.dng")target=i;
        require(target>=0,"No se encontró la toma");
        files->setCurrentRow(target);
        ready();
        for(int i=0;i<13;++i)settle();
        capture("abierta");
        QAction *apply=nullptr;
        for(auto *action:findChildren<QAction*>())
            if(action->text()=="Aplicar ajustes a selección")apply=action;
        require(apply&&apply->shortcut()==QKeySequence("Ctrl+R"),"Falta el atajo de selección");
        apply->trigger();
        ready();
        for(int i=0;i<14;++i)settle();
        capture("revelada");
        right->setCurrentIndex(2);
        capture("nitidez");
        tabs->setCurrentIndex(2);
        capture("cola");
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(3);
        files->itemActivated(files->item(target));
        ready();
        for(int i=0;i<13;++i)settle();
        capture("reabrir");
        disconnect(changed);
        answer.stop();
        QFile f(dir.filePath("rust.json"));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        f.write(QJsonDocument(states).toJson());
        return;
    }
