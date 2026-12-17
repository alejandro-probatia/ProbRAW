    if(root.exists(".qa-detail")){
        QApplication::setCursorFlashTime(0);
        QFile spec(root.filePath(".qa-detail"));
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
        auto *scroll=page->verticalScrollBar();
        auto combo=[](QComboBox *box){
            QJsonArray options;
            for(int i=0;i<box->count();++i)options.append(box->itemText(i));
            return QJsonArray{box->currentText(),box->isEnabled(),box->toolTip(),options};
        };
        QString info;
        for(auto *b:page->findChildren<QToolButton*>())if(b->accessibleName()=="Filtros de receta")info=b->toolTip();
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
            if(action=="precision")detail.precision->click();
            if(action=="drag"){
                slider("sharpen")->setSliderDown(true);
                slider("sharpen")->setValue(arg.toInt());
            }
            if(action=="release")slider("sharpen")->setSliderDown(false);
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
            if(action=="clear")detail.reset->click();
            if(action=="undo")undoAction->trigger();
            if(action=="redo")redoAction->trigger();
            if(action=="export")applyKey->trigger();
            wait(action=="wait"?arg.toInt():(action=="file"||action=="export"?2700:680));
            if(action=="expand")scroll->setValue(scroll->maximum());
            if(action=="show")scroll->setValue(arg.toInt());
            snapshot(label);
            auto shot=states[label].toObject();
            QJsonObject values;
            for(auto &b:detail.sliders.values)
                values[b.key]=QJsonArray{b.slider->value(),b.slider->minimum(),b.slider->maximum(),b.slider->isEnabled()};
            // Exclude the alignment bytes at the end of a QImage row.
            const auto buffer=viewer->result().convertToFormat(QImage::Format_RGB888);
            QByteArray pixels;
            pixels.reserve(buffer.width()*buffer.height()*3);
            for(int y=0;y<buffer.height();++y)
                pixels.append(reinterpret_cast<const char*>(buffer.constScanLine(y)),3*buffer.width());
            QJsonObject state{
                {"frame",QString::fromLatin1(QCryptographicHash::hash(pixels,QCryptographicHash::Sha256).toHex())},
                {"ranges",values},{"button",bool(detail.reset)},
                {"precision",QJsonArray{detail.precision->isChecked(),detail.precision->isEnabled(),detail.precision->toolTip(),windowSettings.value("preview/precision_detail_1to1",false).toBool()}},
                {"dragging",slider("sharpen")->isSliderDown()},
                {"recipe",QJsonArray{combo(detail.denoise),combo(detail.sharpen),info}},
                {"scroll",QJsonArray{scroll->value(),scroll->maximum()}},
                {"size",QJsonArray{viewer->result().width(),viewer->result().height()}},
                {"zoom",viewer->scaleText->text()},{"current",QFileInfo(current).fileName()},
                {"prompts",shot["prompts"]}};
            state["message"]=statusBar()->currentMessage();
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
