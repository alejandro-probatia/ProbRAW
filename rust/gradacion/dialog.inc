    if(root.exists(".qa-grade")){
        QApplication::setCursorFlashTime(0);
        QFile spec(root.filePath(".qa-grade"));
        require(spec.open(QIODevice::ReadOnly),"Falta el recorrido de prueba");
        auto plan=QJsonDocument::fromJson(spec.readAll()).array();
        activate(root.absolutePath(),false);
        setDirectory(root.filePath("01_ORG"),true);
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(1);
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
            for(auto &b:colors.sliders.values)if(b.key==key)return b.slider;
            throw std::runtime_error("Falta un deslizador");
        };
        auto *applyKey=static_cast<QAction*>(nullptr);
        for(auto *action:findChildren<QAction*>())
            if(action->text()=="Aplicar ajustes a selección")applyKey=action;
        require(applyKey,"Falta Ctrl+R");
        auto *page=right->widget(1)->findChild<QScrollArea*>();
        require(page&&page->widget(),"Falta el panel de color");
        auto *scroll=page->verticalScrollBar();
        QToolButton *grade=nullptr;
        QPushButton *clearGrade=nullptr;
        for(auto *b:page->findChildren<QToolButton*>())
            if(b->text()=="Gradacion de color")grade=b;
        for(auto *b:page->findChildren<QPushButton*>())
            if(b->text()=="Restablecer gradacion")clearGrade=b;
        require(grade,"Falta la seccion Gradacion de color");
        for(const auto &item:plan){
            const auto cmd=item.toArray();
            const auto label=cmd[0].toString(),action=cmd[1].toString();
            const auto arg=cmd[2];
            if(action=="file"){
                int n=-1;
                for(int i=0;i<files->count();++i)
                    if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==arg.toString())n=i;
                require(n>=0,"No se encontró la fotografía de prueba");
                files->setCurrentRow(n,QItemSelectionModel::ClearAndSelect);
            }
            if(action=="expand"&&!grade->isChecked())grade->click();
            if(action=="values"){
                for(auto it:arg.toArray()){
                    const auto spec=it.toArray();
                    slider(spec[0].toString())->setValue(spec[1].toInt());
                }
            }
            if(action=="key"){
                auto *s=slider(arg.toString());
                s->setFocus(Qt::OtherFocusReason);
                for(auto kind:{QEvent::KeyPress,QEvent::KeyRelease}){
                    QKeyEvent e(kind,Qt::Key_Right,Qt::NoModifier);
                    QCoreApplication::sendEvent(s,&e);
                }
            }
            if(action=="clear"&&clearGrade)clearGrade->click();
            if(action=="undo")undoAction->trigger();
            if(action=="redo")redoAction->trigger();
            if(action=="tone")colors.tonePanel.resetTone->click();
            if(action=="export")applyKey->trigger();
            wait(action=="wait"?arg.toInt():(action=="file"||action=="export"?2700:680));
            if(action=="expand")scroll->setValue(scroll->maximum());
            if(action=="show")scroll->setValue(arg.toInt());
            snapshot(label);
            auto shot=states[label].toObject();
            QJsonObject values;
            for(auto &b:colors.sliders.values)
                values[b.key]=QJsonArray{b.slider->value(),b.slider->minimum(),b.slider->maximum(),b.slider->isEnabled()};
            // Exclude the alignment bytes at the end of a QImage row.
            const auto buffer=viewer->result().convertToFormat(QImage::Format_RGB888);
            QByteArray pixels;
            pixels.reserve(buffer.width()*buffer.height()*3);
            for(int y=0;y<buffer.height();++y)
                pixels.append(reinterpret_cast<const char*>(buffer.constScanLine(y)),3*buffer.width());
            QJsonObject state{
                {"frame",QString::fromLatin1(QCryptographicHash::hash(pixels,QCryptographicHash::Sha256).toHex())},
                {"ranges",values},{"button",bool(clearGrade)},{"expanded",grade->isChecked()},
                {"scroll",QJsonArray{scroll->value(),scroll->maximum()}},
                {"size",QJsonArray{viewer->result().width(),viewer->result().height()}},
                {"zoom",viewer->scaleText->text()},{"current",QFileInfo(current).fileName()},
                {"prompts",shot["prompts"]}};
            if(action=="undo"||action=="redo")state["message"]=statusBar()->currentMessage();
            if(action=="export")state["report"]=exportLog->toPlainText();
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
