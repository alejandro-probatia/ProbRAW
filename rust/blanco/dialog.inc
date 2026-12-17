    if(root.exists(".qa-white")){
        QApplication::setCursorFlashTime(0);
        const bool keyboard=root.exists(".qa-white-keys");
        QFile spec(root.filePath(".qa-white"));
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
        for(const auto &item:plan){
            const auto cmd=item.toArray();
            const auto label=cmd[0].toString(),action=cmd[1].toString();
            const auto arg=cmd.size()>2?cmd[2]:QJsonValue();
            if(label=="manual"){
                QElapsedTimer expiry;
                expiry.start();
                while(!statusBar()->currentMessage().isEmpty() && expiry.elapsed()<9000){
                    QCoreApplication::processEvents();
                    QThread::msleep(10);
                }
            }
            if(action=="file"){
                int n=-1;
                for(int i=0;i<files->count();++i)
                    if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==arg.toString())n=i;
                require(n>=0,"No se encontró la fotografía de prueba");
                files->setCurrentRow(n,QItemSelectionModel::ClearAndSelect);
            }
            if(action=="light"&&arg.toInt()<colors.light->count())colors.light->setCurrentIndex(arg.toInt());
            if(action=="step"){
                if(keyboard){
                    colors.temperature->setFocus(Qt::OtherFocusReason);
                    for(auto kind:{QEvent::KeyPress,QEvent::KeyRelease}){
                        QKeyEvent event(kind,Qt::Key_Up,Qt::NoModifier);
                        QCoreApplication::sendEvent(colors.temperature,&event);
                    }
                }else colors.temperature->stepUp();
            }
            if(action=="tint"){
                if(keyboard)colors.tint->setFocus(Qt::OtherFocusReason);
                colors.tint->setValue(arg.toDouble());
            }
            if(action=="edit"){
                colors.ev->setValue(-65);
                slider("contrast")->setValue(17);
                slider("vibrance")->setValue(25);
                slider("saturation")->setValue(-15);
            }
            if(action=="reset")colors.reset->click();
            if(action=="toggle")colors.sample->click();
            if(action=="pick"){
                if(viewer->tool!=14)colors.sample->click();
                const auto point=arg.toArray();
                QPointF pos(point[0].toDouble(),point[1].toDouble());
                if(label=="gris"||label=="calido"){
                    auto *panel=viewer->viewport();
                    const auto p=viewer->mapFromScene(pos);
                    for(auto kind:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
                        QMouseEvent event(kind,p,panel->mapToGlobal(p),Qt::LeftButton,
                            kind==QEvent::MouseButtonPress?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
                        QCoreApplication::sendEvent(panel,&event);
                    }
                }else viewer->selected(14,pos,pos);
            }
            if(action=="export")applyKey->trigger();
            const QString message=statusBar()->currentMessage();
            wait(action=="file"||action=="export"?2700:action=="toggle"?180:685);
            snapshot(label);
            if(keyboard){
                QFile ms(dir.filePath("rust-"+label+"-ms.txt"));
                require(ms.open(QIODevice::NewOnly|QIODevice::WriteOnly),"No se pudo anotar el tiempo");
                ms.write(progress.last->text().toUtf8());
            }
            auto obj=states[label].toObject();
            QJsonArray options;
            for(int i=0;i<colors.light->count();++i)options.append(colors.light->itemText(i));
            QString patch;
            for(auto *tip:colors.sample->parentWidget()->findChildren<QLabel*>())
                if(tip->text().startsWith("Punto neutro:"))patch=tip->text();
            auto *page=right->widget(1)->findChild<QScrollArea*>();
            require(page&&page->widget(),"Falta el panel color");
            require(page->viewport()->grab().save(dir.filePath("rust-panel-"+label+".png")),"Falta la imagen del panel");
            QJsonObject check{
                {"options",options},{"light",colors.light->currentText()},{"kelvin",colors.temperature->value()},
                {"tint",colors.tint->value()},{"step",colors.temperature->singleStep()},
                {"enabled",colors.sample->isEnabled()},{"checked",colors.sample->isChecked()},
                {"toggle",colors.sample->isCheckable()},{"tool",viewer->tool==14},
                {"label",patch},{"vibrance",slider("vibrance")->value()},{"saturation",slider("saturation")->value()},
                {"exposure",colors.ev->value()},{"contrast",slider("contrast")->value()},
                {"size",QJsonArray{viewer->result().width(),viewer->result().height()}},
                {"zoom",viewer->scaleText->text()},{"status",statusBar()->currentMessage()},
                {"prompts",obj["prompts"]},{"current",QFileInfo(current).fileName()}};
            auto *edit=colors.temperature->findChild<QLineEdit*>();
            check["temperature_edit"]=QJsonArray{edit->hasFocus(),edit->cursorPosition(),edit->selectionStart(),edit->selectionEnd(),edit->isReadOnly()};
            if(action=="toggle"||action=="pick")check["message"]=message;
            if(action=="export")check["report"]=exportLog->toPlainText();
            states[label]=check;
            auto side=root.filePath("01_ORG/01_Muestra.dng.probraw.json");
            require(QFile::copy(side,dir.filePath("rust-"+label+"-edit.json")),"Sin mochila");
        }
        disconnect(changed);answer.stop();
        QFile f(dir.filePath("rust.json"));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        f.write(QJsonDocument(states).toJson());
        return;
    }
