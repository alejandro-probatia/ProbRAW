    if(root.exists(".qa-folders")){
        const bool reverse=root.exists(".qa-inversa");
        auto capture=[&](QString key){
            snapshot(key);
            QFile elapsed(dir.filePath("rust-"+key+"-ms.txt"));
            require(elapsed.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Falta el tiempo del visor");
            elapsed.write(progress.last->text().toUtf8());
            auto state=states[key].toObject();
            QJsonArray rows,group;
            for(int i=0;i<files->count();++i)
                rows.append(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName());
            for(auto *it:files->selectedItems())
                group.append(QFileInfo(it->data(Qt::UserRole).toString()).fileName());
            state["folder"]=folder->text();
            state["active"]=tabs->currentIndex();
            state["input"]=batchInput->text();
            state["target"]=batchOutput->text();
            state["report"]=exportLog->toPlainText();
            state["files"]=rows;
            state["group"]=group;
            state["row"]=files->currentRow();
            state["selected"]=selection->text();
            state["current"]=QDir::toNativeSeparators(current);
            states[key]=state;
        };
        auto idle=[&]{
            QElapsedTimer watch;
            watch.start();
            QElapsedTimer rest;
            rest.start();
            do{
                settle();
                if(batchRow>=0 || !pending.isEmpty() || rendering || editor.decoding())rest.restart();
            }while(rest.elapsed()<2400 && watch.elapsed()<65000);
            require(batchRow<0 && pending.isEmpty() && !rendering && !editor.decoding(),"Queda una tarea en curso");
        };
        auto click=[&](const QString &title){
            for(auto *b:findChildren<QPushButton*>())if(b->text()==title){b->click();return;}
            throw std::runtime_error("No se encontró el botón de navegación");
        };
        auto enter=[&](QString target){
            const auto idx=fs->index(root.absoluteFilePath(target));
            require(idx.isValid(),"Ruta de ensayo inaccesible");
            tree->setCurrentIndex(idx);
            tree->clicked(idx);
            for(int i=0;i<6;++i)settle();
        };
        QAction *apply=nullptr;
        for(auto *action:findChildren<QAction*>())
            if(action->text()=="Aplicar ajustes a selección")apply=action;
        require(apply&&apply->shortcut()==QKeySequence("Ctrl+R"),"Falta el atajo de selección");
        activate(root.absolutePath(),false);
        setDirectory(root.filePath("01_ORG"),true);
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(3);
        for(int i=0;i<6;++i)settle();
        files->setCurrentRow(0);
        idle();
        capture("abierta");
        click("Actualizar");
        for(int i=0;i<6;++i)settle();
        capture("unidades");
        click("Recargar");
        for(int i=0;i<6;++i)settle();
        capture("recarga");
        enter("vacia");
        capture("vacia");
        apply->trigger();
        idle();
        capture("sinseleccion");
        enter("01_ORG/otras");
        capture("subcarpeta");
        if(reverse){
            const auto original=root.filePath("01_ORG/otras/04.png");
            const auto moved=root.filePath("01_ORG/otras/04.temporal");
            require(files->count()==1&&QFile::rename(original,moved),"No se pudo mover el archivo de ensayo");
            files->setCurrentRow(0);
            idle();
            capture("retirada");
            require(QFile::rename(moved,original),"No se pudo reponer el archivo de ensayo");
            click("Recargar");
            for(int i=0;i<7;++i)settle();
            capture("repuesta");
        }
        enter(".");
        idle();
        capture("raiz");
        enter("01_ORG");
        idle();
        capture("retorno");
        files->setCurrentRow(0);
        idle();
        capture("reabierta");
        enter("01_ORG");
        capture("misma");
        files->setCurrentRow(reverse?2:0);
        idle();
        files->setCurrentRow(reverse?0:2,QItemSelectionModel::Select);
        idle();
        capture("grupo");
        apply->trigger();
        idle();
        capture("revelada");
        tabs->setCurrentIndex(2);
        capture("cola");
        disconnect(changed);
        answer.stop();
        QFile f(dir.filePath("rust.json"));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        f.write(QJsonDocument(states).toJson());
        return;
    }
