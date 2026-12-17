    if(root.exists(".qa-seleccion")){
        QApplication::setCursorFlashTime(0);
        QFile spec(root.filePath(".qa-seleccion"));
        require(spec.open(QIODevice::ReadOnly),"Falta el recorrido de prueba");
        auto plan=QJsonDocument::fromJson(spec.readAll()).array();
        activate(root.absolutePath(),false);
        setDirectory(root.filePath("01_ORG"),true);
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(2);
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
        auto slider=[&](QString key)->QSlider*{
            for(auto &b:detail.sliders.values)if(b.key==key)return b.slider;
            throw std::runtime_error("Falta un deslizador");
        };
        auto *applyKey=static_cast<QAction*>(nullptr);
        for(auto *action:findChildren<QAction*>())
            if(action->text()=="Aplicar ajustes a selección")applyKey=action;
        require(applyKey,"Falta Ctrl+R");
        QScrollArea *page=nullptr;
        for(auto *w:right->widget(2)->findChildren<QScrollArea*>())if(w->isAncestorOf(slider("sharpen")))page=w;
        require(page&&page->widget(),"Falta el panel de nitidez");
        auto button=[this](QString text){
            for(auto *b:toolbar->findChildren<QToolButton*>())
                if(b->text()==text){b->click();return;}
            throw std::runtime_error(bytes("Falta "+text));
        };
        auto readSelection=[&]{
            QJsonArray rows;
            for(auto *it:files->selectedItems())rows.append(QFileInfo(it->data(Qt::UserRole).toString()).fileName());
            QJsonObject values;
            for(auto &b:detail.sliders.values) values[b.key]=b.slider->value();
            return QJsonObject{
                {"current",QFileInfo(selection->toolTip()).fileName()},
                {"selected",rows},
                {"values",values},
                {"dragging",slider("sharpen")->isSliderDown()},
                {"switching",selectionDelay.isActive()},
                {"message",statusBar()->currentMessage()}
            };
        };
        auto row=[&](QString name){
            for(int i=0;i<files->count();++i)
                if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name)return i;
            throw std::runtime_error("No se encontró la fotografía de prueba");
        };
        for(auto item:plan){
            const auto group=item.toArray();
            const auto label=group[0].toString();
            QJsonArray events;
            bool exported=false;
            for(const auto &event:group[1].toArray()){
                const auto cmd=event.toArray();
                const auto action=cmd[0].toString();
                const auto arg=cmd[1];
                if(action=="file"){
                    files->setCurrentRow(row(arg.toString()),QItemSelectionModel::ClearAndSelect);
                }else if(action=="add"){
                    files->item(row(arg.toString()))->setSelected(true);
                }else if(action=="drag"){
                    slider("sharpen")->setSliderDown(true);
                    slider("sharpen")->setValue(arg.toInt());
                }else if(action=="release"){
                    slider("sharpen")->setSliderDown(false);
                }else if(action=="values"){
                    for(auto it:arg.toArray()){
                        const auto spec=it.toArray();
                        slider(spec[0].toString())->setValue(spec[1].toInt());
                    }
                }else if(action=="pause"){
                    QElapsedTimer watch;
                    watch.start();
                    do{QCoreApplication::processEvents();QThread::msleep(1);}while(watch.elapsed()<arg.toInt());
                }else if(action=="zoom"){
                    button(arg.toString());
                }else if(action=="undo"){
                    undoAction->trigger();
                }else if(action=="redo"){
                    redoAction->trigger();
                }else if(action=="export"){
                    exported=true;
                    applyKey->trigger();
                }else throw std::runtime_error("Paso desconocido");
                events.append(readSelection());
            }
            wait(group[2].toInt());
            snapshot(label);
            auto shot=states[label].toObject();
            QJsonObject state=readSelection();
            state["events"]=events;
            for(auto key:{"queue","session","count","prompts"})state[key]=shot[key];
            if(exported)state["report"]=exportLog->toPlainText();
            const auto buffer=viewer->result().convertToFormat(QImage::Format_RGB888);
            QByteArray pixels;
            pixels.reserve(buffer.width()*buffer.height()*3);
            for(int y=0;y<buffer.height();++y)
                pixels.append(reinterpret_cast<const char*>(buffer.constScanLine(y)),3*buffer.width());
            state["frame"]=QString::fromLatin1(QCryptographicHash::hash(pixels,QCryptographicHash::Sha256).toHex());
            state["size"]=QJsonArray{buffer.width(),buffer.height()};
            state["zoom"]=viewer->scaleText->text();
            require(viewer->viewport()->grab().save(dir.filePath("rust-"+label+"-solo.png")),"Sin fotografía");
            states[label]=state;
            QFile ms(dir.filePath("rust-"+label+"-ms.txt"));
            require(ms.open(QIODevice::NewOnly|QIODevice::WriteOnly),"No se pudo anotar el tiempo");
            ms.write(progress.last->text().toUtf8());
            require(page->viewport()->grab().save(dir.filePath("rust-panel-"+label+".png")),"Falta la imagen del panel");
            const auto side=root.filePath("01_ORG/01_Muestra.dng.probraw.json");
            require(QFile::copy(side,dir.filePath("rust-"+label+"-edit.json")),"Sin mochila");
        }
        disconnect(changed);answer.stop();
        QFile f(dir.filePath("rust.json"));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        f.write(QJsonDocument(states).toJson());
        return;
    }
