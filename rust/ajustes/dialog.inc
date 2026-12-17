    if(root.exists(".qa-ajustes")){
        QFile spec(root.filePath(".qa-ajustes"));
        require(spec.open(QIODevice::ReadOnly),"Falta la secuencia");
        const auto plan=QJsonDocument::fromJson(spec.readAll()).array();
        activate(root.absolutePath(),false);
        setDirectory(root.filePath("01_ORG"),true);
        tabs->setCurrentIndex(1);
        auto row=[&](const QString &name){
            for(int i=0;i<files->count();++i)
                if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name)return i;
            return -1;
        };
        auto wait=[&](int minimum){
            QElapsedTimer watch;
            watch.start();
            do{
                QCoreApplication::processEvents();
                QThread::msleep(8);
            }while((watch.elapsed()<minimum || batchRow>=0 || !pending.isEmpty() || rendering || !loaded
                || editor.decoding() || thumbnails.activeThreadCount() || autosave.isActive()
                || (minimum>=2600 && progress.showingResult())) && watch.elapsed()<65000);
            require(watch.elapsed()<65000,"Tarea pendiente en el visor");
        };
        auto *applyKey=static_cast<QAction*>(nullptr);
        for(auto *action:findChildren<QAction*>())
            if(action->text()=="Aplicar ajustes a selección")applyKey=action;
        require(applyKey&&applyKey->shortcut()==QKeySequence("Ctrl+R"),"Falta la acción de la selección");
        for(const auto &item:plan){
            const auto cmd=item.toArray();
            const auto label=cmd[0].toString();
            const int tab=cmd[1].toInt(),action=cmd[2].toInt();
            const auto arg=cmd[3].toString();
            auto &panel=tab==1?colors.profiles:tab==2?detail.profiles:decode.profiles;
            right->setCurrentIndex(tab);
            settle();
            auto *page=qobject_cast<QScrollArea*>(right->widget(tab));
            if(page)page->verticalScrollBar()->setValue(page->verticalScrollBar()->maximum());
            if(action==-1){
                const int n=row(arg);
                require(n>=0,"No se encontró el RAW de prueba");
                files->setCurrentRow(n);
            }else if(action==-2){
                require(panel.list->count()>arg.toInt(),"No se pudo elegir el perfil");
                panel.list->setCurrentIndex(arg.toInt());
            }else if(action==-3){
                applyKey->trigger();
            }else if(action==-4){
                tabs->setCurrentIndex(2);
            }else{
                require(action>=0&&action<panel.actions.size(),"Acción desconocida");
                if(action==0)panel.name->setText(arg);
                if(action==2&&!arg.isEmpty())files->item(row(arg))->setSelected(true);
                panel.actions[action]->click();
            }
            wait(action==-1||action==-3?2600:action==0||action==3?280:1250);
            snapshot(label);
            QJsonObject s=states[label].toObject();
            QJsonArray options;
            for(int i=0;i<panel.list->count();++i)
                options.append(QJsonArray{panel.list->itemData(i).toString(),panel.list->itemText(i)});
            s["options"]=options;
            s["selected"]=panel.list->currentData().toString();
            s["title"]=panel.name->text();
            s["summaryProfile"]=panel.status->text();
            s["current"]=QFileInfo(current).fileName();
            s["exposure"]=colors.ev->value();
            for(auto &binding:detail.sliders.values)
                if(binding.key=="radius")s["radius"]=binding.slider->value();
            s["suppress"]=decode.suppress->value();
            s["report"]=exportLog->toPlainText();
            states[label]=s;
            for(const auto &path:{"00_configuraciones/session.json","01_ORG/01_Muestra.dng.probraw.json","01_ORG/01_Otra.dng.probraw.json"})
                require(QFile::copy(root.filePath(path),dir.filePath("rust-"+label+"-"+QFileInfo(path).fileName())),"No se copió la muestra");
        }
        disconnect(changed);answer.stop();
        QFile f(dir.filePath("rust.json"));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        f.write(QJsonDocument(states).toJson());
        return;
    }
