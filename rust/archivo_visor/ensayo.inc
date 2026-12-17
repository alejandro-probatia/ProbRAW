{
    const QDir root(sample);
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen" &&
        root.exists(".qa-monitor") && root.exists(".plan"),"Prueba aislada del visor");
    QApplication::setActiveWindow(this);
    QApplication::setCursorFlashTime(0);
    tabs->setCurrentIndex(1);
    setDirectory(root.filePath("Tomas"),true);
    QJsonObject result;
    QJsonArray dialogs;
    QTimer answer;
    connect(&answer,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            dialogs.append(box->text());
            box->accept();
        }
    });
    answer.start(50);
    auto idle=[&]{
        QElapsedTimer clock;
        clock.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(10);
        }while((clock.elapsed()<460 || !pending.isEmpty() || rendering || editor.decoding() ||
                selectionDelay.isActive() || thumbnails.activeThreadCount() || autosave.isActive())
                && clock.elapsed()<50000);
        require(clock.elapsed()<50000,"Lectura atascada");
    };
    idle();
    require(files->count()==4,"Deben existir las cuatro miniaturas");
    QFile file(root.filePath(".plan"));
    require(file.open(QIODevice::ReadOnly),"Falta el plan");
    const auto commands=QJsonDocument::fromJson(file.readAll()).array();
    auto name=[](QListWidgetItem *item){
        return item?QFileInfo(item->data(Qt::UserRole).toString()).fileName():QString();
    };
    for(auto entry:commands){
        const auto spec=entry.toArray();
        const auto label=spec[0].toString();
        const auto op=spec[1].toString();
        const int n=spec[2].toInt();
        auto select=[&](int row){files->setCurrentRow(row,QItemSelectionModel::ClearAndSelect);};
        if(op=="select")select(n);
        else if(op=="add")files->item(n)->setSelected(true);
        else if(op=="remove")files->item(n)->setSelected(false);
        else if(op=="clear")files->clearSelection();
        else if(op=="cancel"){select(n);files->clearSelection();}
        else if(op=="switch"){select(n);select(2);}
        else if(op=="reading" || op=="stop"){
            select(n);
            selectionDelay.stop();
            openImage(stripPath(files->item(n)),{},true);
            require(readingStrip && !pending.isEmpty(),"No hay lectura en curso");
            if(op=="stop")files->clearSelection();
            else select(2);
        }else if(op=="width"){
            resize(n,900);
        }else if(op=="reset"){
            browseDirectory(root.filePath("Tomas"),true);
        }else require(false,"Acción desconocida");
        idle();
        QJsonArray group;
        for(auto *item:files->selectedItems())group.append(name(item));
        const auto pos=selection->mapTo(toolbar,QPoint());
        const auto rect=selection->contentsRect();
        const auto shown=selection->text();
        const auto tip=selection->toolTip();
        const auto tools=toolbar->findChildren<QToolButton*>();
        QJsonArray boxes;
        for(auto *tool:tools){
            const auto p=tool->mapTo(toolbar,QPoint());
            boxes.append(QJsonArray{p.x(),p.y(),tool->width(),tool->height()});
        }
        QJsonObject state{{"loaded",loaded},{"active",QFileInfo(current).fileName()},
            {"selected",group},{"row",name(files->currentItem())},{"title",windowTitle()},
            {"label",shown},{"tip",tip},{"accessible",selection->accessibleName()},
            {"status",statusBar()->currentMessage()},{"dialog",dialogs},
            {"bar",QJsonArray{toolbar->width(),toolbar->height()}},{"tools",boxes},
            {"rect",QJsonArray{pos.x(),pos.y(),rect.width(),rect.height()}},
            {"textWidth",selection->fontMetrics().horizontalAdvance(shown)},
            {"controls",colors.reset->isEnabled()},{"icc",iccFile->text()},{"hasChoice",editor.selecting()},{"save",save->isEnabled()},
            {"metadata",metadata->isEnabled()},{"queue",queue->rowCount()}};
        if(!viewer->result().isNull())
            require(viewer->result().save(dir.filePath(label+".png")),"Fotografía");
        require(toolbar->grab().save(dir.filePath(label+"-barra.png")),"Barra");
        dialogs=QJsonArray();
        QAction *copy=nullptr;
        for(auto *a:selection->actions())if(a->shortcut()==QKeySequence::Copy)copy=a;
        state["action"]=copy && copy->isEnabled();
        if(copy && copy->isEnabled()){
            selection->setFocus();
            QCoreApplication::processEvents();
            QApplication::clipboard()->setText("sin copia");
            QKeyEvent down(QEvent::KeyPress,Qt::Key_C,Qt::ControlModifier);
            QKeyEvent up(QEvent::KeyRelease,Qt::Key_C,Qt::ControlModifier);
            QApplication::sendEvent(selection,&down);
            QApplication::sendEvent(selection,&up);
            state["copy"]=QApplication::clipboard()->text();
            files->setFocus();
        }
        result[label]=state;
    }
    if(dir.exists("Cartas")){
        browseDirectory(dir.filePath("Cartas"),true);
        idle();
        require(files->count()==2,"Deben existir dos DNG");
        right->setCurrentIndex(2);
        auto *slider=right->findChild<QSlider*>("slider_sharpen");
        require(slider!=nullptr,"Falta el ajuste de nitidez");
        files->setCurrentRow(0,QItemSelectionModel::ClearAndSelect);
        idle();
        files->item(1)->setSelected(true);
        idle();
        files->item(0)->setSelected(false);
        idle();
        require(files->selectedItems().size()==1,"Selección de una única foto");
        QJsonObject raw{{"active",QFileInfo(current).fileName()},
            {"selected",name(files->selectedItems().first())},{"tip",QFileInfo(selection->toolTip()).fileName()},
            {"enabled",slider->isEnabled()},{"start",slider->value()}};
        slider->setValue(73);
        idle();
        raw["value"]=slider->value();
        raw["queue"]=queue->rowCount();
        raw["automatic"]=QDir(dir.filePath("Cartas")).entryList({"*.probraw.json"},QDir::Files).join(",");
        require(grab().save(dir.filePath("edicion.png")),"Captura de edición");
        files->clearSelection();
        idle();
        raw["afterClear"]=slider->isEnabled();
        raw["saveAfterClear"]=save->isEnabled();
        raw["afterClearTitle"]=windowTitle();
        QFile check(dir.filePath("revelado.json"));
        require(check.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Datos de edición");
        check.write(QJsonDocument(raw).toJson());
    }
    answer.stop();
    QFile output(dir.filePath("rust.json"));
    require(output.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba anterior");
    output.write(QJsonDocument(result).toJson());
    return;
}
