// Compiled only in a disposable copy. Direct Qt events stay in the offscreen window.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".qa-png") &&
            QApplication::platformName()=="offscreen","Solo en prueba PNG aislada");
    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication::setCursorFlashTime(0);
    QFile plan(root.filePath(".qa-png"));
    require(plan.open(QIODevice::ReadOnly),"Falta el recorrido de prueba");
    resize(1440,960);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(2);
    auto wait=[&]{
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(8);
        }while((watch.elapsed()<820 || batchRow>=0 || !pending.isEmpty() || rendering ||
                editor.decoding() || thumbnails.activeThreadCount() || selectionDelay.isActive() ||
                autosave.isActive()) && watch.elapsed()<65000);
        require(watch.elapsed()<65000,"Tarea pendiente en el visor");
    };
    auto choose=[&](QString name){
        for(int i=0;i<files->count();++i)
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name){
                files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
                return;
            }
        throw std::runtime_error("Falta la imagen de prueba");
    };
    auto *saveKey=static_cast<QAction*>(nullptr);
    for(auto *action:findChildren<QAction*>())
        if(action->text()=="Guardar vista previa PNG")saveKey=action;
    require(saveKey && saveKey->shortcut()==QKeySequence("Ctrl+S"),"Falta el atajo de la vista PNG");
    auto pixels=[](const QImage &image){
        const auto data=image.convertToFormat(QImage::Format_RGB888);
        QByteArray rgb;
        for(int y=0;y<data.height();++y)
            rgb.append(reinterpret_cast<const char*>(data.constScanLine(y)),3*data.width());
        return QJsonArray{data.width(),data.height(),QString::fromLatin1(QCryptographicHash::hash(rgb,QCryptographicHash::Sha256).toHex())};
    };
    QJsonObject states;
    int hits=0;
    auto spy=connect(saveKey,&QAction::triggered,this,[&]{++hits;});
    auto snap=[&](const QString &label,QJsonObject state){
        state["status"]=statusBar()->currentMessage();
        state["source"]=QFileInfo(current).fileName();
        state["zoom"]=viewer->scaleText->text();
        if(!viewer->result().isNull()){
            state["scale"]=viewer->scaleFactor();
            const auto drawn=viewer->viewportTransform().mapRect(viewer->sceneRect());
            state["draw"]=QJsonArray{drawn.width(),drawn.height()};
        }
        state["rgb"]=pixels(viewer->result());
        state["srgb"]=pixels(colorimetric);
        state["export"]=pixels(viewer->sourceFrame.isNull()?colorimetric:viewer->previewColor);
        state["view"]=pixels(viewer->viewport()->grab().toImage());
        state["log"]=events->toPlainText();
        state["monitor"]=batch.log->toPlainText();
        require(grab().save(dir.filePath("rust-"+label+".png")),"Falta la captura");
        states[label]=state;
    };
    wait();
    for(const auto item:QJsonDocument::fromJson(plan.readAll()).array()){
        const auto cmd=item.toObject();
        auto label=cmd["label"].toString();
        if(cmd.contains("photo"))choose(cmd["photo"].toString());
        if(cmd.contains("edit")){
            auto edit=cmd["edit"].toObject();
            for(auto &b:colors.sliders.values)
                if(edit.contains(b.key))b.slider->setValue(edit[b.key].toInt());
        }
        if(cmd.contains("button")){
            QToolButton *button=nullptr;
            for(auto *b:findChildren<QToolButton*>())
                if(b->toolTip()==cmd["button"].toString() && b->isVisible())button=b;
            require(button && button->isEnabled(),"Control de zoom no disponible");
            button->click();
        }
        if(!cmd.value("immediate").toBool())wait();
        if(!cmd.contains("via")){snap(label,{});continue;}
        auto target=cmd["path"].toString();
        bool picked=false,timeout=false;
        QJsonArray prompts;
        QJsonObject dialog;
        QElapsedTimer watch;
        watch.start();
        QTimer answer;
        connect(&answer,&QTimer::timeout,this,[&]{
            auto *active=QApplication::activeModalWidget();
            if(!active)return;
            if(watch.elapsed()>7000){
                timeout=true;
                active->close();
                return;
            }
            if(auto *box=qobject_cast<QMessageBox*>(active)){
                prompts.append(QJsonArray{box->windowTitle(),box->text()});
                auto *btn=box->button(cmd["confirm"].toBool()?QMessageBox::Yes:QMessageBox::No);
                if(btn)btn->click();else box->accept();
                return;
            }
            auto *picker=qobject_cast<QFileDialog*>(active);
            if(!picker)return;
            if(picked){
                if(!prompts.isEmpty()&&!cmd["confirm"].toBool())picker->reject();
                return;
            }
            picked=true;
            dialog={{"title",picker->windowTitle()},{"proposed",picker->selectedFiles().value(0)},
                    {"filter",picker->selectedNameFilter()}};
            if(target.isEmpty()){picker->reject();return;}
            if(!QDir::isRelativePath(target)||target.contains("..")){
                timeout=true;picker->reject();return;
            }
            auto *line=picker->findChild<QLineEdit*>("fileNameEdit");
            if(!line){timeout=true;picker->reject();return;}
            line->setText(root.filePath(target));
            QTimer::singleShot(0,picker,[picker]{static_cast<QDialog*>(picker)->accept();});
        });
        auto oldStatus=statusBar()->currentMessage();
        const int before=hits;
        answer.start(9);
        if(cmd["via"].toString()=="menu")saveKey->trigger();
        else {
            QApplication::setActiveWindow(this);
            viewer->setFocus(Qt::ShortcutFocusReason);
            for(auto kind:{QEvent::KeyPress,QEvent::KeyRelease}){
                QKeyEvent key(kind,Qt::Key_S,Qt::ControlModifier,"s");
                QApplication::sendEvent(QApplication::focusWidget()?QApplication::focusWidget():this,&key);
            }
        }
        if(cmd.contains("switch")){
            choose(cmd["switch"].toString());
            wait();
        }else if(cmd["immediate"].toBool()){
            while(!picked && prompts.isEmpty() && watch.elapsed()<7000){
                QCoreApplication::processEvents();
                QThread::msleep(8);
            }
        }
        QCoreApplication::processEvents();
        answer.stop();
        QJsonObject state{{"hits",hits-before},{"dialogs",dialog},{"messages",prompts},
                          {"timeout",timeout},{"old",oldStatus}};
        if(!target.isEmpty()){
            for(auto rel:{target,cmd["png"].toString()}){
                if(rel.isEmpty())continue;
                const auto f=root.filePath(rel);
                if(!QFileInfo(f).isFile())continue;
                const auto name="rust-"+label+(rel==target?"-selected":"-actual")+".bin";
                require(QFile::copy(f,dir.filePath(name)),"Falta el archivo elegido");
                if(cmd["png"].toString()==target)break;
            }
        }
        snap(label,state);
        require(!timeout,"Fallo del diálogo PNG");
    }
    disconnect(spy);
    QFile outFile(dir.filePath("rust.json"));
    require(outFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    outFile.write(QJsonDocument(states).toJson());
    return;
}
