{
    // Test harness only. A real Qt file chooser is answered inside the isolated process.
    const QDir root(sample);
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen" &&
            root.exists(".qa-monitor") && root.exists(".plan"),"Requiere una sesión de prueba aislada");
    QApplication::setActiveWindow(this);
    QApplication::setCursorFlashTime(0);
    QFile file(root.filePath(".plan"));
    require(file.open(QIODevice::ReadOnly),"Falta el plan");
    const auto plan=QJsonDocument::fromJson(file.readAll()).array();
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(2);
    auto *slider=right->findChild<QSlider*>("slider_sharpen");
    QAction *action=nullptr;
    for(auto *a:findChildren<QAction*>())
        if(a->shortcut()==QKeySequence("Ctrl+Alt+S"))action=a;
    require(slider && action,"Falta el acceso a la nitidez o a Exportar TIFF");
    const auto actions=menuBar()->actions().first()->menu()->actions();
    auto inFile=[&](const QString &key){
        return std::any_of(actions.cbegin(),actions.cend(),[&](QAction *a){
            return a->shortcut()==QKeySequence(key) && a->isVisible();
        });
    };
    QJsonObject result;
    QJsonArray prompts,errors;
    QTimer answer;
    QString label,mode,toOpen;
    auto png=std::find_if(actions.cbegin(),actions.cend(),[](QAction *a){
        return a->shortcut()==QKeySequence("Ctrl+S");
    });
    require(png!=actions.cend(),"Falta Guardar vista previa");
    auto press=[&](int row){
        require(row>=0 && row<files->count(),"Fila fuera de la tira");
        files->setCurrentRow(row,QItemSelectionModel::ClearAndSelect);
    };
    auto local=[&](const QString &path){
        return path.isEmpty()?QString():root.relativeFilePath(QDir::fromNativeSeparators(path));
    };
    auto active=[&]{return local(current);};
    auto selected=[&]{
        const auto *p=files->currentItem();
        return p && p->isSelected()?local(p->data(Qt::UserRole).toString()):QString();
    };
    auto state=[&]{
        return QJsonObject{{"shown",active()},{"ev",exposure->value()},{"recipeEv",editor.settings().exposure},
            {"space",space->currentText()},{"curve",curve->currentIndex()},{"gamma",gamma->value()},
            {"canUndo",editor.can_undo(false)},{"canRedo",editor.can_undo(true)},{"selected",selected()},{"choice",editor.selecting()},
            {"pending",local(pending)},{"loaded",loaded},{"adjustable",slider->isEnabled()},
            {"reference",referencePath->text()},{"quality",profileQuality->currentData().toString()},
            {"tip",local(selection->toolTip())},{"sharpen",slider->value()},
            {"save",save->isEnabled()},{"exporting",exporting},{"delay",selectionDelay.isActive()},
            {"fileOpen",inFile("Ctrl+Alt+O")},{"fileExport",inFile("Ctrl+Alt+S")},
            {"enabled",action->isEnabled()},{"menu",menuBar()->isEnabled()},
            {"status",statusBar()->currentMessage()}};
    };
    connect(&answer,&QTimer::timeout,this,[&]{
        auto *modal=QApplication::activeModalWidget();
        if(auto *box=qobject_cast<QMessageBox*>(modal)){
            errors.append(box->text());
            box->reject();
        }else if(auto *chooser=qobject_cast<QFileDialog*>(modal)){
            if(prompts.size()>1){chooser->reject();return;}
            auto now=state();
            now["suggestion"]=QFileInfo(chooser->selectedFiles().value(0)).fileName();
            now["title"]=chooser->windowTitle();
            prompts.append(now);
            if(mode=="reject"){chooser->reject();return;}
            if(mode=="inside")press(2);
            if(mode=="leave")files->clearSelection();
            if(mode=="open")chooser->selectFile(root.filePath(toOpen));
            else if(mode=="png")chooser->selectFile(dir.filePath("Entregas/"+label+".png"));
            else chooser->selectFile(dir.filePath("Entregas/"+label+".tiff"));
            static_cast<QDialog*>(chooser)->accept();
        }
    });
    answer.start(18);
    auto idle=[&]{
        QElapsedTimer clock;
        clock.start();
        int still=0;
        do{
            QCoreApplication::processEvents();
            QThread::msleep(8);
            if(!pending.isEmpty() || rendering || editor.decoding() || exporting || batchRow>=0 || selectionDelay.isActive() ||
               thumbnails.activeThreadCount() || autosave.isActive() || detailDelay.isActive())still=0;
            else ++still;
        }while((clock.elapsed()<470 || still<15) && clock.elapsed()<50000);
        require(clock.elapsed()<50000,"La operación no terminó");
    };
    const auto record=[&]{
        QFile output(dir.filePath("rust.json"));
        require(output.open(QIODevice::WriteOnly|QIODevice::Truncate),"Informe de ensayo");
        const auto data=QJsonDocument(result).toJson();
        require(output.write(data)==data.size() && output.flush(),"Informe incompleto");
    };
    if(!plan.isEmpty() && plan.at(0).toObject()["session"].toBool()){
        session.create->click();
        require(!sessionRoot.isEmpty() && root.exists("probraw_session/00_configuraciones/session.json"),
            "No se creó la sesión de control");
        tabs->setCurrentIndex(1);
    }
    batchOutput->setText(dir.filePath("Entregas"));
    idle();
    for(auto step:plan){
        auto cmd=step.toObject();
        label=cmd["name"].toString();
        mode=cmd["mode"].toString();
        prompts={}; errors={};
        auto go=[&](QString key){
            if(cmd.contains(key))browseDirectory(root.filePath(cmd[key].toString()),true);
        };
        toOpen=cmd["open"].toString();
        go("folder");
        if(cmd.contains("direct")){
            openImage(root.filePath(cmd["direct"].toString()),root.filePath(cmd["recipe"].toString()));
            idle();
        }
        if(cmd.contains("load")){press(cmd["load"].toInt());idle();}
        auto begin=state();
        if(cmd.contains("pick")){
            const auto row=cmd["pick"].toInt();
            press(row);
            if(cmd["decode"].toBool())
                require(files->isEnabled(),"Tira inaccesible");
        }
        if(cmd.contains("import")){
            openRecipe(root.filePath(cmd["import"].toString()));
            idle();
        }
        if(cmd.contains("space")){
            const auto idx=space->findText(cmd["space"].toString());
            require(idx>=0,"No se encontró el perfil");
            space->setCurrentIndex(idx);
            // Only activated() represents a user's choice in QComboBox.
            space->activated(idx);
            idle();
        }
        if(cmd.contains("edit"))slider->setValue(cmd["edit"].toInt());
        if(cmd.contains("ev"))exposure->setValue(cmd["ev"].toDouble());
        if(cmd.contains("curve"))curve->setCurrentIndex(cmd["curve"].toInt());
        if(cmd["undo"].toBool())undoAction->trigger();
        if(cmd["redo"].toBool())redoAction->trigger();
        if(cmd.contains("curve") || cmd.contains("ev") || cmd.contains("edit") || cmd.contains("undo") || cmd.contains("redo"))idle();
        if(cmd.contains("replace")){
            const auto labelOk=QRegularExpression("^[a-z_]+$").match(label).hasMatch();
            require(labelOk,"Nombre de ensayo inválido");
            const auto older=root.filePath(cmd["replace"].toString());
            const auto other=root.filePath(cmd["by"].toString());
            require(older.startsWith(root.absolutePath()+"/Tmp/") && !older.contains("..")
                && other.startsWith(root.absolutePath()+"/Tmp/") && !other.contains("..")
                && QFile::rename(older,older+".backup") && QFile::copy(other,older),"Cambio del original de control");
        }
        if(cmd["chart"].toBool()){
            referencePath->setText(root.filePath("Carta local.json"));
            profileQuality->setCurrentIndex(profileQuality->findData("h"));
            require(profileQuality->currentData().toString()=="h","Falta la calidad de control");
        }
        if(cmd["decode"].toBool()){
            selectionDelay.stop();
            openImage(stripPath(files->currentItem()),{},true);
        }
        if(cmd["key"].toBool()){
            // A previous offscreen dialog has no OS window manager to restore focus.
            QApplication::setActiveWindow(this);
            files->setFocus(Qt::OtherFocusReason);
            require(isActiveWindow() && files->hasFocus(),"Falta el foco en la tira de prueba");
        }
        auto when=state();
        if(mode=="png")(*png)->trigger();
        if(mode=="batch"){
            require(!sessionRoot.isEmpty() && loaded,"Falta una sesión o la foto");
            tabs->setCurrentIndex(2);
            batchAdjust->setChecked(cmd["apply"].toBool());
            batchOutput->setText(dir.filePath("Lote/Entregas"));
            batch.add->click();
            require(queue->rowCount()==1,"La cola no contiene una foto");
            batch.process->click();
        }
        if(cmd["export"].toBool() || mode=="open"){
            if(cmd["button"].toBool())save->click();
            else if(cmd["key"].toBool()){
                const auto mods=Qt::ControlModifier|Qt::AltModifier;
                const auto key=mode=="open"?Qt::Key_O:Qt::Key_S;
                QKeyEvent down(QEvent::KeyPress,key,mods);
                QKeyEvent up(QEvent::KeyRelease,key,mods);
                QApplication::sendEvent(files,&down);
                QApplication::sendEvent(files,&up);
            }else action->trigger();
        }
        auto after=state();
        if(mode=="clear")files->clearSelection();
        if(mode=="stop-read"){
            selectionDelay.stop();
            openImage(stripPath(files->currentItem()),{},true);
            require(readingStrip && !pending.isEmpty(),"No empezó la lectura");
            files->clearSelection();
        }
        if(mode=="new-read"){
            selectionDelay.stop();
            openImage(stripPath(files->currentItem()),{},true);
            require(readingStrip && !pending.isEmpty(),"No empezó la lectura");
            press(2);
        }
        if(mode=="add")files->item(2)->setSelected(true);
        if(mode=="repeat")action->trigger();
        if(cmd.contains("then"))press(cmd["then"].toInt());
        if(cmd.contains("back"))press(cmd["back"].toInt());
        go("move");
        if(cmd.contains("other"))press(cmd["other"].toInt());
        if(cmd.contains("again"))slider->setValue(cmd["again"].toInt());
        idle();
        auto end=state();
        if(cmd.contains("replace")){
            const auto older=root.filePath(cmd["replace"].toString());
            require(QFile::rename(older,older+"."+label+".changed") && QFile::rename(older+".backup",older),
                "No se pudo restaurar la copia de prueba");
        }
        if(mode=="batch"){
            end["rows"]=queue->rowCount();
            end["apply"]=batchAdjust->isChecked();
        }
        end["count"]=files->count();
        end["lazy"]=lazyStrip;
        end["tiles"]=stripTiles.size();
        if(cmd["shot"].toBool())
            require(grab().save(dir.filePath(label+".png")),"No se pudo registrar la pantalla de control");
        if(cmd["pixels"].toBool() && !viewer->result().isNull())
            require(viewer->result().save(dir.filePath(label+"-visor.png")),"No se pudo registrar la vista");
        if(!viewer->result().isNull() && cmd["pixels"].toBool() && !colorimetric.isNull())
            require(colorimetric.save(dir.filePath(label+"-srgb.png")),"No se pudo registrar la vista sRGB");
        result[label]=QJsonObject{{"begin",begin},{"when",when},{"after",after},
            {"end",end},{"prompt",prompts},{"errors",errors}};
        record();
    }
    answer.stop();
    return;
}
