    if(root.exists(".qa-aplicar")){
        const auto src=root.filePath("01_ORG");
        auto choose=[&](QStringList selection){
            QSignalBlocker block(files);
            files->clearSelection();
            for(int i=files->count()-1;i>=0;--i){
                auto *it=files->item(i);
                if(selection.contains(QFileInfo(it->data(Qt::UserRole).toString()).fileName()))it->setSelected(true);
            }
            require(files->selectedItems().size()==selection.size(),"No se pudo seleccionar la muestra");
        };
        auto capture=[&](QString key){
            snapshot(key);
            auto state=states[key].toObject();
            QJsonArray selected;
            for(auto *it:files->selectedItems())selected.append(QFileInfo(it->data(Qt::UserRole).toString()).fileName());
            state["selection"]=selected;
            state["active"]=tabs->currentIndex();
            state["report"]=exportLog->toPlainText();
            state["input"]=batchInput->text();
            state["target"]=batchOutput->text();
            state["adjust"]=batchAdjust->isChecked();
            states[key]=state;
        };
        auto clickAction=[&](const QString &title){
            for(auto *b:findChildren<QPushButton*>())if(b->text()==title){b->click();return;}
            throw std::runtime_error("No se encontró la acción de la prueba");
        };
        auto drive=[&](QString key, int action){
            steps=QJsonArray();
            if(action==2){
                QAction *found=nullptr;
                for(auto *item:findChildren<QAction*>())if(item->text()=="Aplicar ajustes a selección")found=item;
                require(found && found->shortcut()==QKeySequence("Ctrl+R"),"Falta Ctrl+R");
                found->trigger();
            }else clickAction(action?"Aplicar a carpeta":"Aplicar a selección");
            QElapsedTimer watch;
            watch.start();
            while(batchRow>=0 && watch.elapsed()<100000){
                QCoreApplication::processEvents();
                QThread::msleep(5);
            }
            require(batchRow<0,"Tiempo de lote agotado");
            states[key+"-progress"]=steps;
            capture(key);
        };
        activate(root.absolutePath(),false);
        setDirectory(src,true);
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(3);
        choose({});
        capture("inicio");
        for(int i=0;i<6;++i)settle();
        drive("vacia",0);
        batchInput->setText(QDir::toNativeSeparators(root.filePath("ausente")));
        drive("invalida",1);
        batchInput->setText(QDir::toNativeSeparators(root.filePath("vacia")));
        drive("sinimagenes",1);
        batchInput->setText(QDir::toNativeSeparators(src));
        auto *page=qobject_cast<QScrollArea*>(right->widget(3));
        require(page,"No se encontró el panel de exportación");
        auto *scroll=page->verticalScrollBar();
        scroll->setValue(scroll->maximum());
        capture("derivados");
        choose({"01_Muestra.dng","01_Muestra.png"});
        drive("seleccion",0);
        for(int i=0;i<12;++i)settle();
        capture("seleccionreposo");
        tabs->setCurrentIndex(1);
        choose({"02_Azul.TIF"});
        drive("atajo",2);
        for(int i=0;i<12;++i)settle();
        capture("atajoreposo");
        tabs->setCurrentIndex(1);
        batchAdjust->setChecked(false);
        drive("carpeta",1);
        for(int i=0;i<28 && progress.showingResult();++i)settle();
        tabs->setCurrentIndex(2);
        capture("monitor");
        activate(root.absolutePath(),false);
        tabs->setCurrentIndex(2);
        capture("volver");
        disconnect(changed);
        answer.stop();
        QFile out(dir.filePath("rust.json"));
        require(out.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Informe repetido");
        out.write(QJsonDocument(states).toJson());
        return;
    }
